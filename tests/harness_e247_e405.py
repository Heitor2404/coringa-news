"""Harness that runs the REAL E247 executor (scripts.qa_revisao_documental_e247)
in the canonical E405 mode with simulators ONLY at the external boundaries:

  * search providers (Commons metadata)         -> fixture catalog
  * HTTP media transport                         -> fixture bytes (real JPEG/MP4)
  * Gemini vision                                -> deterministic observer of the
                                                    decoded pixels it receives
  * accounting ledgers (vision book, CAS store)  -> in-memory, same contract

Every editorial decision (director loop, planner, inspector, decisions,
checkpoints, persistence, restoration) is the production code.

Usable in-process (``executar(cfg)``) and as a subprocess
(``python tests/harness_e247_e405.py cfg.json``) so a test can KILL the
executor hard (os._exit) in the middle of a review, without ``finally``.
"""
from __future__ import annotations

import copy
import io
import json
import os
import re
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))


def jpeg(cor, size=(1200, 900), semente=''):
    """Distinct real image per item (structure seeded by the id) with a
    dominant colour; identical fixtures would be (correctly) rejected by the
    planner as semantic repetition."""
    import hashlib
    import random
    from PIL import Image, ImageDraw
    rnd = random.Random(hashlib.sha256(semente.encode()).digest())
    im = Image.new('RGB', size, cor)
    d = ImageDraw.Draw(im)
    for _ in range(14):
        x, y = rnd.randrange(size[0] - 200), rnd.randrange(size[1] - 200)
        w, h = rnd.randrange(60, 200), rnd.randrange(60, 200)
        tom = tuple(max(0, min(255, c + rnd.randrange(-60, 60))) for c in cor)
        (d.ellipse if rnd.random() < .5 else d.rectangle)([x, y, x + w, y + h], fill=(255 - tom[0] // 3, 255 - tom[1] // 3, 255 - tom[2] // 3) if rnd.random() < .3 else tom)
    b = io.BytesIO()
    im.save(b, format='JPEG', quality=92)
    return b.getvalue()


def png_grande(cor, semente, size=(3900, 3700)):
    """Real > 40 MB original (noise around a dominant colour; PNG does not
    compress it) to exercise the segmented persistence (P08 contract)."""
    import hashlib
    import numpy as np
    from PIL import Image
    rng = np.random.default_rng(int.from_bytes(hashlib.sha256(semente.encode()).digest()[:8], 'big'))
    base = np.array(cor, dtype=np.int16)
    arr = np.clip(base + rng.integers(-35, 36, size=(size[1], size[0], 3)), 0, 255).astype(np.uint8)
    b = io.BytesIO()
    Image.fromarray(arr).save(b, format='PNG', compress_level=0)
    return b.getvalue()


def _cor_dominante(img_bytes):
    from PIL import Image
    im = Image.open(io.BytesIO(img_bytes)).convert('RGB').resize((8, 8))
    px = [im.getpixel((x, y)) for y in range(8) for x in range(8)]
    r, g, b = (sum(p[i] for p in px) / len(px) for i in range(3))
    return 'verde' if g > r + 40 and g > b + 40 else 'outra'


def _tok(s):
    return set(re.findall(r'[a-z0-9]{3,}', str(s).casefold()))


def preparar(cfg):
    """Apply the boundary simulators. Returns counters dict."""
    from src.v4 import acervo_v4 as A
    from src import acervo, gemini
    from scripts import orcamento_documental_e405 as Budget
    from src.v4 import reserva_aquisicao as R
    import src.caixa as caixa
    from src.v4 import orcamento_visao as OV
    from src.v4 import fontes_catalogos_e405 as FC

    cont = {'downloads': [], 'visao': [], 'buscas': []}
    itens = cfg['catalogo']  # list of {pagina, titulo, desc, url, cor}
    por_pagina = {it['pagina']: it for it in itens}

    def raw(it):
        return {'titulo': it['titulo'], 'desc': it['desc'], 'url_original': it['url'], 'url': it['url'], 'pagina': it['pagina'],
                'source_id': it['source_id'], 'licenca': 'CC BY 4.0', 'credito': 'Fixture author (CC BY 4.0)', 'w': it.get('size', (1200, 900))[0], 'h': it.get('size', (1200, 900))[1],
                'variantes': []}

    def busca(q):
        cont['buscas'].append(q)
        qt = _tok(q)
        return [raw(it) for it in itens if len(qt & _tok(it['titulo'] + ' ' + it['desc'])) >= 2]

    def sources(kind, *, pretriagem=False, preferir_vertical=False, expandir=False, representacao=False, discovery_pool=False):
        return [('commons', busca)] if kind == 'foto' else []
    A.fontes_documentais = sources

    def infos(titulos, fonte, **kw):
        out = []
        for t in titulos:
            it = next((x for x in itens if x['pagina'].endswith(t.replace(' ', '_')) or x['pagina'].endswith(t)), None)
            if it:
                out.append({**raw(it)})
        return out
    acervo._commons_infos = infos
    FC.discover = lambda queries, t: {'publicar': False, 'fontes': [], 'consultas': list(queries)}
    FC.acquisition_leads = lambda rep: []

    bytes_por_url = {it['url']: (png_grande(tuple(it['cor']), it['source_id']) if it.get('grande') else jpeg(tuple(it['cor']), size=tuple(it.get('size', (1200, 900))), semente=it['source_id']))
                     for it in itens}

    class Transport:
        def __init__(self, **kw):
            self.http = 0; self.bytes = 0; self.max_http = kw['max_http']; self.max_bytes = kw['max_bytes']
            self.deadline = None; self.clock = lambda: 0
        def get(self, url, hosts, lim):
            if url not in bytes_por_url:
                raise RuntimeError('URL_FORA_DO_CATALOGO ' + url)
            cont['downloads'].append(url); self.http += 1
            b = bytes_por_url[url]; self.bytes += len(b); return b
        def resumo(self):
            return {'http': self.http, 'bytes': self.bytes}

    class Store:
        def __init__(self):
            self.state = R.initial('fixture-scope', 600_000_000, 0, history_complete=True)
            self.state['politica'] = 'CONTABILIZACAO_SEM_COTA'
            self.rev = 0
        def read(self):
            return copy.deepcopy(self.state), self.rev
        def cas(self, revision, state):
            assert revision == self.rev
            self.state = copy.deepcopy(state); self.rev += 1
    store = Store()
    Budget.Transporte = Transport
    Budget.Store.connect = lambda *a: store

    OV.saldo = lambda livro: {'max_operacoes_por_chamada': 1, 'politica': 'CONTABILIZACAO_SEM_COTA', 'saldo_logico': 10 ** 6,
                              'saldo_operacoes': 10 ** 6, 'reservas_nao_liquidadas': []}
    OV.reservar = lambda *a, **k: {'id': 'reserva-fixture'}
    OV.liquidar = lambda *a, **k: None
    caixa.faturamento = lambda provedor: 'cota'

    matar_em = cfg.get('matar_na_chamada_visao')

    def visao(prompt, images, **kw):
        cont['visao'].append(len(images))
        if (matar_em and len(cont['visao']) == matar_em) or (cfg.get('matar_apos_rejeicao') and cont.get('rejeicoes')):
            # hard kill IN THE MIDDLE of a review: no finally, no flush
            Path(cfg['saida_contadores']).write_text(json.dumps(cont))
            os._exit(137)
        verde = _cor_dominante(images[0]) == 'verde'
        if verde:
            return {'veredito': 'pertinente', 'natureza_visual': 'registro_compativel',
                    'inspecao': 'Controlled observation: the requested component fills the decoded test frame.',
                    'evidencia_direta': {'classe': 'direta', 'detalhe': 'The inspected component fills this test frame clearly.',
                                         'bbox': [0.1, 0.1, 0.9, 0.9]}}
        cont['rejeicoes'] = cont.get('rejeicoes', 0) + 1
        return {'veredito': 'insuficiente', 'natureza_visual': 'registro_compativel',
                'inspecao': 'Controlled observation: the decoded frame does not show the requested component.'}
    gemini.json_visao = visao
    return cont


def ambiente(cfg):
    env = {'CORINGA_ACQUISITION_SCOPE': 'fixture-scope', 'CORINGA_ACQUISITION_ATTEMPT': cfg.get('tentativa', 'fixture-attempt'),
           'GH_TOKEN': 'synthetic-test-only', 'CORINGA_E405_CANONICAL': '1', 'CORINGA_SEM_COTA_DOCUMENTAL': '1',
           'CORINGA_AUTORIZACAO_VISAO': 'livro-fixture'}
    if cfg.get('cofre_dir'):
        env['CORINGA_E405_OBJETOS_AQUISICAO'] = 'dir:' + cfg['cofre_dir']
    preservar = ('CORINGA_E405_OBJETOS_RAIZ',) if cfg.get('preservar_objetos') else ()
    for k in ('CORINGA_PACOTE_PRIVADO', 'CORINGA_CHECKPOINTS_DESCOBERTOS', 'CORINGA_LIMITE_VISAO_DOCUMENTAL', 'CORINGA_E405_OBJETOS_RAIZ'):
        if k not in preservar:
            os.environ.pop(k, None)
    os.environ.update(env)
    return env


def executar(cfg):
    """Run E247.main() in-process with the boundary simulators."""
    cont = preparar(cfg)
    ambiente(cfg)
    from scripts import qa_revisao_documental_e247 as E247
    sys.argv = ['qa', cfg['spec'], cfg['saida'], cfg['caso'], '--progressiva', '--multicenas', '--integral']
    E247.main()
    if cfg.get('saida_contadores'):
        Path(cfg['saida_contadores']).write_text(json.dumps(cont))
    return cont


def como_e247(cfg, argv):
    """Stand-in for ``python -m scripts.qa_revisao_documental_e247 <argv>`` when the
    REAL route (executar_real) launches the executor: same argv, same env from
    the route (vault / root of the objects), boundary simulators applied."""
    cont = preparar(cfg)
    ambiente({**cfg, 'preservar_objetos': True})
    from scripts import qa_revisao_documental_e247 as E247
    sys.argv = ['qa', *argv]
    try:
        E247.main()
    finally:
        if cfg.get('saida_contadores'):
            Path(cfg['saida_contadores']).write_text(json.dumps(cont))


if __name__ == '__main__':
    os.chdir(REPO)
    if sys.argv[1] == '--como-e247':
        como_e247(json.loads(Path(sys.argv[2]).read_text()), sys.argv[3:])
    else:
        executar(json.loads(Path(sys.argv[1]).read_text()))
