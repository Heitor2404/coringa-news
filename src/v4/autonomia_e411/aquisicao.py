"""Referência -> bytes verificados, com rota alternativa automática.

Reaproveita as rotas e recibos canônicos (`fontes_documentais`, `sample`) e
acrescenta o que a E410 só listava: páginas oficiais NASA SVS, títulos Commons
achados por buscadores gerais e páginas independentes que DECLARAM licença
aberta. Licença não filtra descoberta: sem declaração, a referência é guardada
como REFERENCIA_SOMENTE, com o motivo, e nunca é baixada.
"""
from __future__ import annotations

import hashlib
import os
import re
import subprocess
import tempfile
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import unquote, urlsplit

import numpy as np

from src.v4.aquisicao_documental import AquisiçãoErro, Transporte

from .pesquisa import termos

PLANO_S = 3.8
MIN_PLANO_S = 1.4
OCUPACAO_MIN = .45
TETO_ARQUIVO = 320_000_000      # E451: 130 MB recusava os 1080p da NASA (Apollo 11: 8 de 8 por LIMITE_CONTENT_LENGTH)
MAX_JANELAS = 4
# mídia que deforma o tema: só entra se a própria consulta pedir
VETADOS = {'denial', 'denier', 'hoax', 'karikatur', 'caricature', 'cartoon', 'cosplay', 'parody', 'meme', 'toy', 'lego', 'gameplay', 'trailer', 'podcast'}
_CC = re.compile(r'^https?://creativecommons\.org/(?:licenses/(by|by-sa)/([234]\.0)|publicdomain/(zero|mark)/1\.0)(?:/|$)', re.I)


class TransporteLimitado(Transporte):
    """Teto por arquivo: um original enorme cede a vez à variante declarada menor."""
    def get_file(self, url, hosts, lim, dest, **kw):
        return super().get_file(url, hosts, min(lim, TETO_ARQUIVO), dest, **kw)


def licenca_aberta(u):
    """URL de licença Creative Commons sem NC/ND -> rótulo canônico; senão None."""
    m = _CC.match(str(u or ''))
    if not m:
        return None
    return f'CC {m[1].upper()} {m[2]}' if m[1] else ('CC0' if m[3].lower() == 'zero' else 'Public domain')


def licenca_arquivo(u):
    u = str(u or '')
    return bool(licenca_aberta(u)) or 'licenses/publicdomain' in u


def familia(c):
    """Série do mesmo autor/cena ('... (cropped)', numeração): variações não são planos novos."""
    t = re.sub(r'\.(jpe?g|png|webp|webm|ogv|mp4|tiff?)$', '', str(c.get('titulo') or c.get('pagina') or '').lower())
    t = re.sub(r'\b(cropped|crop|edit|edited|version|retouched|restored)\b', '', t)
    return re.sub(r'[^a-zà-ÿ]+', ' ', t).strip()[:34]


def rotear(lead):
    """Pista da descoberta universal -> (rota, dados). Toda pista tem destino explícito."""
    u = urlsplit(lead['page'])
    if u.hostname == 'commons.wikimedia.org' and u.path.startswith('/wiki/File:'):
        t = unquote(u.path.removeprefix('/wiki/')).replace('_', ' ')
        if re.search(r'\.(webm|ogv|mp4)$', t, re.I):
            return 'commons_video', t
        if re.search(r'\.(jpe?g|png|webp)$', t, re.I):
            return 'commons_foto', t
        return 'REFERENCIA_SOMENTE', 'FORMATO_SEM_ROTA'
    if u.hostname == 'svs.gsfc.nasa.gov' and re.fullmatch(r'/\d{1,6}/?', u.path):
        return 'nasa_svs', f"https://svs.gsfc.nasa.gov{u.path.rstrip('/')}/"
    from src.v4.fontes_svs_e410 import nova
    if nova(lead['page']):
        return 'nasa_svs', lead['page'].rstrip('/') + '/'
    lic = licenca_aberta(lead.get('license_hint'))
    if lic and lead.get('media_hint') and lead['provider'] == 'public_page' and lead['kind'] in ('image', 'video'):
        a, b = u.hostname.split('.')[-2:], urlsplit(lead['media_hint']).hostname.split('.')[-2:]
        # a licença declarada pela página só alcança mídia servida pelo próprio site
        return ('web_licenciada', lic) if a == b else ('REFERENCIA_SOMENTE', 'MIDIA_DE_TERCEIRO_EM_PAGINA_LICENCIADA')
    return 'REFERENCIA_SOMENTE', 'DIREITOS_NAO_DECLARADOS' if not lead.get('license_hint') else 'LICENCA_RESTRITA_OU_NAO_HOMOLOGADA'


def rotas_canonicas(tipo):
    from src.v4 import acervo_v4 as A
    # loc/met entregam metadados sem rota canônica de bytes; figshare exige recibo científico
    return [(n, f) for n, f in A.fontes_documentais(tipo, preferir_vertical=True, expandir=True, discovery_pool=False) if n not in ('loc', 'met', 'commons_video_retrato')]


def _canonico(raw, fonte, tipo):
    from src.v4 import acervo_v4 as A
    return A._candidato_documental(raw, fonte, tipo)


def sample_canonico(c, out, t, need):
    from scripts import qa_pesquisa_documental_e246 as Q
    # 864 px é o menor lado que ainda preenche 1:1 vertical com ampliação <= 1,25x
    meta, _, f = Q.sample(c, out, t, progressivo=True, necessidade=need, min_video_px=864 if c['tipo'] == 'video' else 360,
                        max_video_bytes=TETO_ARQUIVO)
    return meta, f


def analisar(f):
    from src.v4.pretriagem_local_e409 import analisar as an
    return an(f)


def _quadro(f, t):
    from PIL import Image
    with tempfile.TemporaryDirectory() as d:
        o = f'{d}/q.jpg'
        subprocess.run(['ffmpeg', '-v', 'error', '-y', *(['-ss', f'{t:.2f}'] if t is not None else []), '-i', str(f), '-frames:v', '1', '-vf', 'scale=480:-2', o], timeout=90)
        if not Path(o).is_file():
            return None
        with Image.open(o) as im:
            return im.convert('RGB').copy()


def assinatura(im):
    return np.asarray(im.convert('L').resize((24, 24), 3), np.float32)


def repetida(a, b):
    """Mesmo plano visual: diferença média mínima ou estrutura quase idêntica."""
    if float(np.abs(a - b).mean()) < 5:
        return True
    x, y = a - a.mean(), b - b.mean()
    d = float(np.sqrt((x * x).sum() * (y * y).sum()))
    return d > 0 and float((x * y).sum()) / d > .965


def janelas_de(an):
    """Trechos distintos de um original: um por tomada primeiro, depois a mesma tomada afastada."""
    if an['tipo'] == 'foto':
        return [{'inicio_s': None, 'cap': PLANO_S, 'movimento': False}]
    dur = an.get('duracao_s') or 0
    seg = [(j['inicio_s'], j['fim_s'], True) for j in an.get('janelas_continuas') or []]
    if not seg and dur >= 3 and not an.get('n_cortes'):
        seg = [(0., dur, False)]
    volta1, volta2 = [], []
    for a, b, mov in seg:
        a, b = a + .25, min(b, dur) - .25
        if b - a >= MIN_PLANO_S:
            volta1.append({'inicio_s': round(a, 2), 'cap': round(min(PLANO_S, b - a), 3), 'movimento': mov})
        k = a + PLANO_S * 2
        while k + PLANO_S <= b and len(volta2) < 24:
            volta2.append({'inicio_s': round(k, 2), 'cap': PLANO_S, 'movimento': mov})
            k += max(PLANO_S * 2, (b - a) / 6)
    return volta1[:10] + volta2


class Aquisidor:
    def __init__(self, raiz, assunto_en, *, visao=None, rotas=rotas_canonicas, sample=sample_canonico, canonico=_canonico, analise=analisar,
                 transporte=None, paralelos=3, teto_bytes=1_200_000_000, quadro=_quadro):
        self.raiz = Path(raiz)
        self.midia = self.raiz / 'originais'
        self.midia.mkdir(parents=True, exist_ok=True)
        self.assunto = set(termos(assunto_en))
        self.assunto_en = assunto_en
        self.visao, self.rotas, self.sample, self.canonico, self.analise, self.quadro = visao, rotas, sample, canonico, analise, quadro
        self.vagas = {}
        self.novo_t = transporte or (lambda: TransporteLimitado(max_http=60, max_bytes=760_000_000, max_wait=20, max_elapsed=600))
        self.paralelos, self.teto = paralelos, teto_bytes
        self.buscas, self.falhas_fonte, self.suspensas = {}, {}, set()
        self.pool, self.tentados, self.ativos = {}, {}, []
        self.referencias = []
        self.erros_busca, self.espera_s = {}, 6
        self.bytes = 0
        self.lock = threading.Lock()
        self.cont = {'consultas': 0, 'consultas_evitadas': 0, 'consultas_falhas': 0, 'downloads': 0, 'downloads_falhos': 0, 'downloads_evitados': 0, 'janelas_repetidas': 0}

    # ── descoberta ──
    def _uma(self, tarefa):
        nome, fn, tipo, q = tarefa
        # uma consulta por vez em cada serviço (commons e commons_video são o mesmo);
        # recusa transitória espera e repete, com pausa crescente
        with self.lock:
            vaga = self.vagas.setdefault(nome.split('_')[0], threading.Semaphore(1))
        with vaga:
            for tentativa in (0, 1, 2):
                try:
                    return nome, tipo, q, fn(q) or [], None
                except Exception as e:
                    erro = type(e).__name__ + ':' + str(e)[:90]
                    if tentativa == 2 or not re.search(r'429|50[234]|too-busy|[Tt]imeout|Connection|HTTPError', erro):
                        break
                    time.sleep(self.espera_s * (tentativa + 1))
        return nome, tipo, q, [], erro

    def buscar(self, consultas, tipos):
        tarefas = []
        for q in consultas:
            q = ' '.join(q.split())
            for tipo in tipos:
                for nome, fn in self.rotas(tipo):
                    k = (nome, tipo, ' '.join(sorted(set(termos(q)))))
                    if k in self.buscas:
                        self.cont['consultas_evitadas'] += 1
                        continue
                    if nome in self.suspensas:
                        continue
                    self.buscas[k] = 0
                    tarefas.append((nome, fn, tipo, q))
        novos = 0
        if not tarefas:
            return 0
        with ThreadPoolExecutor(6) as ex:
            for nome, tipo, q, raws, erro in ex.map(self._uma, tarefas):
                self.cont['consultas'] += 1
                if erro:
                    self.cont['consultas_falhas'] += 1
                    self.erros_busca[f'{nome}:{erro[:60]}'] = self.erros_busca.get(f'{nome}:{erro[:60]}', 0) + 1
                    del self.buscas[(nome, tipo, ' '.join(sorted(set(termos(q)))))]  # falha não é 'zero resultado'
                    n = self.falhas_fonte[nome] = self.falhas_fonte.get(nome, 0) + 1
                    if n >= 4:
                        self.suspensas.add(nome)
                    continue
                self.falhas_fonte[nome] = 0
                for raw in raws:
                    try:
                        c = self.canonico(raw, nome, tipo)
                    except Exception:
                        c = None
                    if c:
                        novos += self.somar(c, q)
        return novos

    def somar(self, c, q):
        k = c.get('pagina') or c.get('url')
        if not k:
            return 0
        if k in self.pool:
            self.pool[k]['consultas'].add(q)
            return 0
        self.pool[k] = {'c': c, 'consultas': {q}, 'termos': set(termos(' '.join(str(c.get(x) or '') for x in ('titulo', 'descricao', 'source_title', 'categories')))),
                        'titulo': {t[:5] for t in termos(str(c.get('titulo') or '') + ' ' + str(c.get('source_title') or ''))}, 'familia': familia(c)}
        return 1

    def receber_pistas(self, leads, commons_infos=None):
        """Portfólio universal (qualquer domínio) -> candidatos adquiríveis ou referência explicada."""
        from src.v4 import acervo_v4 as A
        tit = {'commons_video': [], 'commons_foto': []}
        usados = {}
        for x in leads:
            rota, d = rotear(x)
            usados[rota if rota != 'REFERENCIA_SOMENTE' else 'REFERENCIA:' + d] = usados.get(rota if rota != 'REFERENCIA_SOMENTE' else 'REFERENCIA:' + d, 0) + 1
            if rota in tit:
                tit[rota].append(d)
            elif rota == 'nasa_svs':
                self.somar({'fonte': 'nasa_svs', 'tipo': 'video', 'titulo': x['title'], 'descricao': x['description'][:400], 'url': d, 'pagina': d, 'source_id': d,
                            'credito': '', 'licenca': '', 'direitos': 'REVISAR_PAGINA_INDIVIDUAL'}, self.assunto_en)
            elif rota == 'web_licenciada':
                h = urlsplit(x['page']).hostname
                self.somar({'fonte': 'web_licenciada', 'tipo': 'foto' if x['kind'] == 'image' else 'video', 'titulo': x['title'] + ' ' + Path(urlsplit(x['media_hint']).path).stem.replace('-', ' ').replace('_', ' '),
                            'descricao': x['description'][:400], 'url': x['media_hint'], 'pagina': x['page'] + '#' + hashlib.sha256(x['media_hint'].encode()).hexdigest()[:10],
                            'source_id': x['media_hint'], 'credito': h, 'licenca': d, 'licenca_url': x['license_hint'], 'direitos': 'DECLARACAO_DA_PAGINA_PENDENTE_AUDITORIA'}, self.assunto_en)
            else:
                self.referencias.append({'pagina': x['page'], 'tipo': x['kind'], 'titulo': x['title'][:120], 'motivo': d})
        resolver = commons_infos or (lambda k, ts: (A.referencias_video_commons({'necessidade': 'registro', 'evidencia_visual': 'movimento', 'referencias_video_commons': ts}) if k == 'commons_video'
                                                    else A.referencias_fotos_commons({'necessidade': 'registro', 'referencias_fotos_commons': ts})))
        for k, ts in tit.items():
            ts = list(dict.fromkeys(t for t in ts if '|' not in t and len(t) <= 180))[:48]
            for i in range(0, len(ts), 8):
                try:
                    for c in resolver(k, ts[i:i + 8]):
                        self.somar(c, self.assunto_en)
                except Exception:
                    self.cont['consultas_falhas'] += 1
        return usados

    def reabrir_fontes(self):
        """Suspensão vale uma rodada: a fonte ganha uma nova chance depois da pausa."""
        for n in self.suspensas:
            self.falhas_fonte[n] = 3
        self.suspensas.clear()

    @staticmethod
    def vetado(p, consultas):
        v = VETADOS & (p['termos'] if len(p['termos']) < 40 else {t for t in termos(p['c'].get('titulo'))})
        return bool(v - {t for q in consultas for t in termos(q)}) and any(x[:5] in p['titulo'] for x in v)

    @staticmethod
    def no_titulo(p, consultas):
        """O próprio título fala do que se busca (descrição longa casa com quase tudo)."""
        return bool(p['titulo'] & {t[:5] for q in consultas for t in termos(q)})

    # ── relevância por metadados (prioridade; nunca aprovação) ──
    def afinidade(self, tks, consultas):
        """Fração da melhor consulta coberta, exigindo um termo do assunto ou da consulta inteira."""
        m = 0.
        for q in consultas:
            w = set(termos(q))
            if not w:
                continue
            x = w & tks
            if len(x) == len(w) or (len(x) >= 2 and (x & self.assunto or self.assunto & tks)):
                m = max(m, len(x) / len(w))
        return m

    def especifico(self, tks, consultas):
        """O arquivo casa com algo da consulta além do nome do assunto (ou a consulta é o próprio assunto + tudo)."""
        for q in consultas:
            w = set(termos(q))
            x = w & tks
            if x - self.assunto and len(x) / max(1, len(w)) >= .5 and (x & self.assunto or self.assunto & tks or x == w):
                return True
        return False

    def fila(self, consultas, movimento):
        out = []
        for k, p in self.pool.items():
            if k in self.tentados:
                continue
            c = p['c']
            if movimento and c['tipo'] != 'video':
                continue
            if c.get('natureza_preliminar') == 'REPRESENTACAO_DECLARADA' or self.vetado(p, consultas):
                continue
            if c['fonte'] == 'archive_video' and c.get('licenca_url') and not licenca_arquivo(c['licenca_url']):
                continue  # licença restrita já declarada: não gasta download
            a = self.afinidade(p['termos'], consultas)
            if a < .5:
                continue
            w, h = c.get('largura_declarada'), c.get('altura_declarada')
            nit = 0 if not (w and h) else 1 if min(w, h) >= 1080 else .5 if min(w, h) >= 700 else -1
            out.append((a + .25 * self.no_titulo(p, consultas) + .3 * self.especifico(p['termos'], consultas) + .12 * nit + (.1 if movimento or c['tipo'] == 'video' else 0) - .25 * (c.get('grau_maximo') == 'contexto'), k))
        return [k for _, k in sorted(out, key=lambda x: (-x[0], x[1]))]

    # ── bytes ──
    def _web(self, c, t):
        from src.v4.paginas_publicas_e410 import public_address
        h = urlsplit(c['url']).hostname
        public_address(h)
        tmp = self.midia / ('.web-' + hashlib.sha256(c['url'].encode()).hexdigest()[:16])
        tmp.unlink(missing_ok=True)
        r = t.get_file(c['url'], {h}, 50_000_000 if c['tipo'] == 'foto' else TETO_ARQUIVO, tmp)
        ext = Path(urlsplit(c['url']).path).suffix.lower()
        if c['tipo'] == 'foto':
            from PIL import Image
            try:
                with Image.open(tmp) as im:
                    ext, (w, hh) = {'JPEG': '.jpg', 'PNG': '.png', 'WEBP': '.webp'}[im.format], im.size
                if min(w, hh) < 600:
                    raise ValueError('PIXELS')
            except Exception:
                tmp.unlink(missing_ok=True)
                raise
        dst = self.midia / (r['sha256'] + ext)
        os.replace(tmp, dst)
        return {'sha256': r['sha256'], 'bytes': r['bytes'], 'url_adquirida': c['url'], 'status': 'BYTES_VERIFIED_SEMANTICS_PENDING'}, dst

    def _baixar(self, k, need):
        c = self.pool[k]['c']
        t = self.novo_t()
        try:
            meta, f = self._web(c, t) if c['fonte'] == 'web_licenciada' else self.sample(c, self.midia, t, need)
            an = self.analise(f)
            if an.get('erro'):
                raise ValueError(an['erro'])
            return k, meta, Path(f), an, None
        except Exception as e:
            return k, None, None, None, type(e).__name__ + ':' + str(e)[:160]

    def adquirir(self, chaves, need):
        """Baixa em paralelo; cada falha fica registrada e a fila segue para a próxima fonte."""
        lote = []
        for k in chaves:
            if k in self.tentados:
                self.cont['downloads_evitados'] += 1
            elif self.bytes < self.teto:
                self.tentados[k] = {'estado': 'EM_CURSO', 'need': need['id']}
                lote.append(k)
        novos = []
        if not lote:
            return novos
        with ThreadPoolExecutor(self.paralelos) as ex:
            res = list(ex.map(lambda k: self._baixar(k, need), lote))
        for k, meta, f, an, erro in res:
            c = self.pool[k]['c']
            if erro:
                self.cont['downloads_falhos'] += 1
                self.tentados[k] = {'estado': 'FALHA_AQUISICAO', 'motivo': erro, 'fonte': c['fonte'], 'need': need['id']}
                continue
            self.cont['downloads'] += 1
            self.bytes += meta['bytes']
            # The downstream compositor cannot repair a missing receipt after
            # the worker has discarded alternatives. Same canonical gate here,
            # before the asset contributes even provisional allocation capacity.
            from .admissao import admit
            _, rights_block = admit(c, meta)
            if rights_block:
                self.cont['direitos_bloqueados'] = self.cont.get('direitos_bloqueados', 0) + 1
                self.tentados[k] = {'estado': 'INCOMPATIVEL', 'motivo': rights_block, 'fonte': c['fonte'], 'need': need['id']}
                self.referencias.append({'pagina': c.get('pagina'), 'titulo': c.get('titulo'), 'fonte': c['fonte'],
                                         'estado': 'REFERENCIA_SOMENTE', 'motivo': rights_block, 'need': need['id']})
                continue
            v = an.get('vertical') or {}
            if (v.get('ocupacao') or 0) < OCUPACAO_MIN:
                self.tentados[k] = {'estado': 'INCOMPATIVEL', 'motivo': f"OCUPACAO_VERTICAL {v.get('ocupacao')}", 'fonte': c['fonte'], 'need': need['id']}
                continue
            js, rep = [], 0
            for j in janelas_de(an):
                if len(js) >= MAX_JANELAS:
                    break
                im = self.quadro(f, None if j['inicio_s'] is None else j['inicio_s'] + j['cap'] / 2)
                if im is None:
                    continue
                s = assinatura(im)
                if s.std() < 4:
                    continue
                if any(repetida(s, o['_sig']) for a in self.ativos for o in a['janelas']) or any(repetida(s, o['_sig']) for o in js):
                    rep += 1
                    continue
                js.append({**j, '_sig': s, '_vet': self.visao.imagem(im) if self.visao else None})
            self.cont['janelas_repetidas'] += rep
            if not js:
                self.tentados[k] = {'estado': 'INCOMPATIVEL', 'motivo': 'SEM_JANELA_DISTINTA', 'fonte': c['fonte'], 'need': need['id']}
                continue
            at = {'chave': k, 'candidato': {**c, 'aquisicao': meta, 'local_source': str(f)}, 'analise': an, 'janelas': js, 'termos': self.pool[k]['termos'], 'pista': self.pool[k], 'need': need['id']}
            self.ativos.append(at)
            self.tentados[k] = {'estado': 'ADQUIRIDO', 'fonte': c['fonte'], 'need': need['id'], 'janelas': len(js)}
            novos.append(at)
        return novos

    def resumo(self):
        por = {}
        for t in self.tentados.values():
            x = por.setdefault(t.get('fonte') or '?', {'adquiridos': 0, 'falhas': 0, 'incompativeis': 0})
            x[{'ADQUIRIDO': 'adquiridos', 'FALHA_AQUISICAO': 'falhas', 'INCOMPATIVEL': 'incompativeis'}.get(t['estado'], 'falhas')] += 1
        motivos = {}
        for t in self.tentados.values():
            if t.get('motivo'):
                m = f"{t.get('fonte')}:{t['motivo'][:70]}"
                motivos[m] = motivos.get(m, 0) + 1
        return {'motivos': dict(sorted(motivos.items(), key=lambda x: -x[1])[:8]), 'erros_busca': dict(sorted(self.erros_busca.items(), key=lambda x: -x[1])[:6]), **self.cont, 'candidatos': len(self.pool), 'originais': len(self.ativos), 'janelas': sum(len(a['janelas']) for a in self.ativos), 'bytes': self.bytes,
                'por_fonte': por, 'fontes_suspensas': sorted(self.suspensas), 'referencias_sem_uso_autorizado': len(self.referencias)}
