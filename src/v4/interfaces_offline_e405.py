"""OFFLINE implementations of the director's EXTERNAL interfaces only.

What is simulated here, explicitly: search providers (a local catalog with a
token search, scripted empty results / references without files / transient
failures / provider limits), the vision reviewer (it answers what a file
SHOWS from a per-file annotation; it does not decide), and native producers
(validated files already versioned in the repository; validation of an
unvalidated native is actually executed with FFmpeg/PIL). The director, the
global planner, persistence and invalidation are never simulated.
"""
from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

from src.v4.diretor_editorial_e405 import FalhaProvedor, _tok

REPO = Path(__file__).resolve().parents[2]


class ProvedorCatalogo:
    def __init__(self, nome, modalidades, itens, *, especialidades=(), roteiro_falhas=None, sem_arquivo=False):
        self.nome, self.modalidades, self.itens = nome, tuple(modalidades), list(itens)
        self.especialidades = tuple(especialidades)
        self.roteiro = {k: list(v) for k, v in (roteiro_falhas or {}).items()}  # query tokens -> [categoria, ...]
        self.sem_arquivo = sem_arquivo
        self.chamadas, self.downloads = [], []

    def buscar(self, consulta):
        self.chamadas.append(consulta)
        k = ' '.join(sorted(_tok(consulta)))
        for chave, seq in self.roteiro.items():
            if (chave == '*' or chave == k) and seq:
                raise FalhaProvedor(seq.pop(0), self.nome)
        q = _tok(consulta)
        out = []
        for it in self.itens:
            if len(q & _tok(it['titulo'] + ' ' + it.get('descricao', ''))) >= max(1, len(q) // 3):
                ref = {k2: v for k2, v in it.items() if k2 not in ('arquivo', 'verdade')}
                ref['arquivo_disponivel'] = not self.sem_arquivo and bool(it.get('arquivo'))
                ref['extensao'] = Path(it.get('arquivo') or '.bin').suffix
                out.append(ref)
        return out

    def adquirir(self, ref, dst):
        it = next(i for i in self.itens if i['id'] == ref['id'])
        src = Path(it['arquivo'])
        if not src.is_absolute():
            src = REPO / src
        if not src.is_file():
            raise FalhaProvedor('REFERENCIA_SEM_ARQUIVO', ref['id'])
        self.downloads.append(ref['id'])
        shutil.copyfile(src, dst)
        return dst


class RevisorAnotado:
    """Vision stand-in: answers from annotations keyed by the file's SHA-256 and
    window. It reports what the pixels show; the director decides."""
    def __init__(self, anotacoes):
        self.anot = anotacoes  # sha256 -> {'referentes','acoes': {start: [...]}, 'qualidade','origem','funcionamento'}
        self.chamadas = 0

    def revisar(self, need, arquivo, janela):
        from src.v4.diretor_editorial_e405 import _sha
        self.chamadas += 1
        a = self.anot.get(_sha(arquivo)) or {}
        refs = a.get('referentes') or []
        pedido = _tok(' '.join(need.get('termos') or [need['mostrar']]))
        vistos = _tok(' '.join(refs))
        acoes = a.get('acoes', {})
        acoes = acoes.get(str(janela[0]) if janela else 'foto', acoes.get('*', [])) if isinstance(acoes, dict) else acoes
        return {'mostra_referente': bool(pedido) and len(pedido & vistos) / len(pedido) >= 0.5, 'referentes': refs,
                'acoes_observadas': acoes, 'qualidade': a.get('qualidade', .6), 'origem': a.get('origem', 'registro'),
                'mostra_funcionamento_interno': a.get('funcionamento')}


class NativosLocais:
    """Native complements: existing validated deliveries + candidates that must
    pass a REAL technical validation before being credited."""
    def __init__(self, catalogo):
        self.cat = catalogo
        self.produzidos = []

    def capacidade(self, need):
        t = _tok(' '.join(need.get('termos') or [need['mostrar']]))
        score = lambda c: len(t & _tok(' '.join(c.get('referentes') or []))) / max(1, len(t))
        return sorted((c for c in self.cat if score(c) >= 0.5), key=score, reverse=True)

    def produzir(self, need, c):
        self.produzidos.append(c['id'])
        arq = REPO / c['arquivo'] if not Path(c['arquivo']).is_absolute() else Path(c['arquivo'])
        if not arq.is_file():
            return {'estado': 'REPROVADO', 'motivo': 'ARQUIVO_AUSENTE'}
        if c['tipo'] == 'video':
            q = json.loads(subprocess.check_output(['ffprobe', '-v', 'error', '-select_streams', 'v:0', '-show_entries', 'stream=width,height:format=duration', '-of', 'json', str(arq)]))
            dur = float(q['format']['duration'])
            # black-frame check on the decoded clip (real validation, not a flag)
            r = subprocess.run(['ffmpeg', '-v', 'info', '-i', str(arq), '-vf', 'blackdetect=d=0.5:pic_th=0.98', '-an', '-f', 'null', '-'], capture_output=True, text=True)
            if 'black_start' in r.stderr or dur < 1.4:
                return {'estado': 'REPROVADO', 'motivo': 'COMPLEMENTO_COM_QUADROS_PRETOS_OU_CURTO'}
            return {'estado': 'VALIDADO', 'tipo': 'video', 'arquivo': str(arq), 'duracao_s': round(min(dur, 3.8), 3),
                    'largura': q['streams'][0]['width'], 'altura': q['streams'][0]['height'], 'licenca': c['licenca'], 'pagina': c['pagina'],
                    'autor': c.get('autor'), 'atribuicao': c.get('atribuicao'), 'referentes': c.get('referentes'), 'qualidade': c.get('qualidade', .8)}
        from PIL import Image
        with Image.open(arq) as im:
            im.verify()
        return {'estado': 'VALIDADO', 'tipo': 'foto', 'arquivo': str(arq), 'licenca': c['licenca'], 'pagina': c['pagina'], 'autor': c.get('autor'),
                'atribuicao': c.get('atribuicao'), 'referentes': c.get('referentes'), 'qualidade': c.get('qualidade', .8)}


def carregar_caso(path):
    """Build the offline interfaces of one case fixture (no expected solution inside)."""
    path = Path(path)
    c = json.loads(path.read_text(encoding='utf8'))
    provs = [ProvedorCatalogo(p['nome'], p['modalidades'], p['itens'], especialidades=p.get('especialidades', ()),
                              roteiro_falhas=p.get('falhas'), sem_arquivo=p.get('sem_arquivo', False)) for p in c['provedores']]
    from src.v4.diretor_editorial_e405 import _sha
    anot = {}
    for p in c['provedores']:
        for it in p['itens']:
            if it.get('arquivo') and (REPO / it['arquivo']).is_file():
                anot[_sha(REPO / it['arquivo'])] = it.get('verdade') or {}
    for e in c.get('acervo', []):
        if (REPO / e['arquivo']).is_file():
            anot[_sha(REPO / e['arquivo'])] = e.get('verdade') or {}
    acervo = [{**{k: v for k, v in e.items() if k != 'verdade'}, 'arquivo': str(REPO / e['arquivo']), 'sha256': _sha(REPO / e['arquivo'])}
              for e in c.get('acervo', []) if (REPO / e['arquivo']).is_file()]
    for p in c['pautas']:
        p.setdefault('raiz_documentos', str(REPO))
    return c, {'provedores': provs, 'revisor': RevisorAnotado(anot), 'nativos': NativosLocais(c.get('nativos', [])), 'acervo': acervo}
