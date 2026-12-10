"""E405 4ª rodada (Tarefa C) — verificação factual operacional.

    afirmação -> fontes documentais -> aquisição/reuso do documento (SHA,
    origem, recibo) -> localização de trechos (com contexto) -> verificação
    DOCUMENTAL (contrato existente: documento com SHA conferido contém o
    trecho; valor/unidade/data/local sustentados) -> verificação SEMÂNTICA
    separada (o trecho sustenta, contradiz ou não sustenta o que a afirmação
    diz) -> estado final -> seleção de afirmações e roteiro.

Uma URL não é evidência; um trecho que apenas existe no documento também não.
Uma afirmação só é ``VERIFICADA_DOCUMENTALMENTE`` quando as duas verificações
passam. Contradição entre fontes, suporte parcial e indisponibilidade
documental são estados explícitos. Nada aqui inventa documento, citação, hash
ou evidência: o documento é obtido da rede (obtentor autorizado) ou de um
arquivo local declarado como tal (``DOCUMENTO_LOCAL_IDENTIFICADO``), sempre com
validação externa pendente nesse caso.

Verificação semântica disponível nesta rodada: ``ANCORAS_DETERMINISTICAS`` —
identidade literal do texto da afirmação no trecho, ou todas as âncoras
declaradas da afirmação (termos/valores no idioma da fonte) presentes no
trecho, sem negação nem valor conflitante na mesma unidade. É conservadora:
não reconhece paráfrase. Um verificador semântico por modelo de linguagem não
foi implementado; quando faltar âncora o estado é ``NAO_AVALIADA`` e a
afirmação NÃO é verificada.
"""
from __future__ import annotations

import hashlib
import html
import json
import re
import time
import unicodedata
from pathlib import Path
from urllib.parse import urlsplit

from src.v4 import contratos_editoriais_e405 as CE

SCHEMA = 'coringa.e405.verificacao_factual.v1'
SCHEMA_DOC = 'coringa.e405.documento_factual.v1'
METODO_SEMANTICO = 'ANCORAS_DETERMINISTICAS'
# 'no' is omitted on purpose: in Portuguese it is a contraction (em + o)
NEGACOES = ('not', 'never', 'nao', 'nunca', 'nenhum', 'nenhuma', 'sem', 'without')


def _norm(s):
    s = unicodedata.normalize('NFKD', str(s or ''))
    s = ''.join(c for c in s if not unicodedata.combining(c)).casefold()
    return re.sub(r'\s+', ' ', re.sub(r'[^\w%.,/-]+', ' ', s)).strip()


def _sha(b):
    return hashlib.sha256(b).hexdigest()


def texto_de_documento(raw: bytes, tipo: str) -> str:
    t = raw.decode('utf8', errors='replace')
    if 'html' in (tipo or '') or re.search(r'<\s*(html|body|p|div)\b', t[:2000], re.I):
        t = re.sub(r'(?is)<(script|style|nav|footer|header).*?</\1>', ' ', t)
        t = re.sub(r'(?i)<\s*(br|/p|/div|/li|/h[1-6])\s*/?>', '\n', t)
        t = html.unescape(re.sub(r'<[^>]+>', ' ', t))
    return re.sub(r'[ \t]+', ' ', t)


# ───────────────────────── document acquisition / reuse ─────────────────────────
class AcervoDocumental:
    """Documents acquired once per URL, SHA-bound, reused across claims, pautas
    and runs (index persisted with the stage). ``obter(url) -> (bytes,
    content_type, recibo)`` is the authorized network interface; ``locais`` maps a
    URL to a local file that is IDENTIFIED as a local document (never presented
    as fetched from the URL)."""

    def __init__(self, raiz, *, obter=None, locais=None, repo=None):
        self.raiz = Path(raiz)
        self.dir = self.raiz / 'documentos-factuais'
        self.dir.mkdir(parents=True, exist_ok=True)
        self.p_idx = self.dir / 'indice.json'
        self.idx = json.loads(self.p_idx.read_text(encoding='utf8')) if self.p_idx.is_file() else {'schema': SCHEMA_DOC, 'publicar': False, 'documentos': {}}
        self.obter, self.locais = obter, dict(locais or {})
        self.repo = Path(repo) if repo else Path(__file__).resolve().parents[2]
        self.cont = {'obtidos_rede': 0, 'locais': 0, 'reutilizados': 0, 'indisponiveis': 0}

    def _salvar(self):
        tmp = self.p_idx.with_suffix('.tmp')
        tmp.write_text(json.dumps(self.idx, ensure_ascii=False, indent=2), encoding='utf8'); tmp.replace(self.p_idx)

    def documento(self, url):
        e = self.idx['documentos'].get(url)
        if e and e.get('estado') == 'OBTIDO':
            p = self.raiz / e['arquivo']
            if p.is_file() and _sha(p.read_bytes()) == e['sha256'] and (self.raiz / e['texto']).is_file() and _sha((self.raiz / e['texto']).read_bytes()) == e['texto_sha256']:
                self.cont['reutilizados'] += 1
                return e
        if url in self.locais:
            src = Path(self.locais[url])
            src = src if src.is_absolute() else self.repo / src
            if not src.is_file():
                return self._indisponivel(url, 'DOCUMENTO_LOCAL_AUSENTE')
            raw, tipo = src.read_bytes(), ('text/html' if src.suffix in ('.html', '.htm') else 'text/plain')
            origem, recibo = 'DOCUMENTO_LOCAL_IDENTIFICADO', {'arquivo_local': str(src.relative_to(self.repo)) if src.is_relative_to(self.repo) else src.name,
                                                               'validacao_externa': 'PENDENTE', 'url_declarada': url}
            self.cont['locais'] += 1
        elif self.obter is not None:
            try:
                raw, tipo, recibo = self.obter(url)
            except Exception as ex:  # unavailability is explicit, never "verified"
                return self._indisponivel(url, 'FALHA_OBTENCAO:' + type(ex).__name__ + ':' + str(ex)[:120])
            origem = 'REDE'
            self.cont['obtidos_rede'] += 1
        else:
            return self._indisponivel(url, 'SEM_ACESSO_A_REDE_NESTA_EXECUCAO')
        h = _sha(raw)
        ext = '.html' if 'html' in tipo else '.txt'
        arq = self.dir / (h + ext)
        if not arq.is_file():
            arq.write_bytes(raw)
        txt = self.dir / (h + '.texto.txt')
        txt.write_text(texto_de_documento(raw, tipo), encoding='utf8')
        e = {'url': url, 'estado': 'OBTIDO', 'sha256': h, 'arquivo': arq.relative_to(self.raiz).as_posix(), 'texto': txt.relative_to(self.raiz).as_posix(),
             'texto_sha256': _sha(txt.read_bytes()), 'origem': origem, 'tipo': tipo, 'bytes': len(raw), 'recibo': recibo, 'publicar': False}
        self.idx['documentos'][url] = e
        self._salvar()
        return e

    def _indisponivel(self, url, motivo):
        self.cont['indisponiveis'] += 1
        e = {'url': url, 'estado': 'INDISPONIVEL', 'motivo': motivo, 'publicar': False}
        self.idx['documentos'][url] = e  # retried in a later run (not a permanent negative)
        self._salvar()
        return e

    def texto(self, e):
        return (self.raiz / e['texto']).read_text(encoding='utf8')


def obtentor_http(*, max_bytes=5_000_000, timeout=20):
    """Authorized network fetcher (stdlib). Same host only (no cross-host
    redirect), size bounded, receipt recorded. Not exercised offline."""
    import urllib.request

    class _SemRedirecionar(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, req, fp, code, msg, headers, newurl):
            if urlsplit(newurl).hostname != urlsplit(req.full_url).hostname:
                raise OSError('REDIRECIONAMENTO_PARA_OUTRO_HOST')
            return super().redirect_request(req, fp, code, msg, headers, newurl)

    opener = urllib.request.build_opener(_SemRedirecionar)

    def obter(url):
        # E407: one retry after a transient network failure (run 48489051704:
        # a single read timeout on usgs.gov left two central facts unverified)
        try:
            return _obter(url)
        except (TimeoutError, ConnectionError, OSError) as e:
            if isinstance(e, ValueError) or 'REDIRECIONAMENTO' in str(e) or getattr(e, 'code', None):
                raise
            time.sleep(3)
            return _obter(url)

    def _obter(url):
        if urlsplit(url).scheme != 'https':
            raise ValueError('URL_NAO_HTTPS')
        with opener.open(urllib.request.Request(url, headers={'User-Agent': 'coringa-explica-verificacao/1'}), timeout=timeout) as r:
            raw = r.read(max_bytes + 1)
            if len(raw) > max_bytes:
                raise ValueError('DOCUMENTO_GRANDE_DEMAIS')
            return raw, r.headers.get('Content-Type', 'text/html'), {'status': r.status, 'url_final': r.geturl(), 'obtido_em': int(time.time())}
    return obter


# ───────────────────────── passages ─────────────────────────
def sentencas(texto):
    partes = re.split(r'(?<=[.!?])\s+|\n{1,}', texto)
    return [p.strip() for p in partes if len(p.strip()) >= 12]


def _ancoras(a):
    return [x for x in (a.get('ancoras') or []) if isinstance(x, str) and x.strip()]


def localizar_trechos(a, texto, *, k=3):
    """Candidate passages for one claim, with context. Literal claim text first,
    then anchor coverage. Location only; support is judged separately."""
    ss = sentencas(texto)
    alvo, anc = _norm(a.get('texto')), [_norm(x) for x in _ancoras(a)]
    unidades = {u for u, _ in _valores(' '.join(_ancoras(a)))}
    out = []
    for i, s in enumerate(ss):
        ns = _norm(s)
        lit = bool(alvo) and len(alvo) >= 12 and alvo in ns
        cob = sum(1 for x in anc if x and x in ns)
        # a passage stating a value in the SAME unit as a claimed value is relevant
        # even when it states a different number (that is how contradictions surface)
        mesma_unidade = bool(unidades & {u for u, _ in _valores(s)})
        if lit or cob or mesma_unidade:
            ctx = ' '.join(ss[max(0, i - 1):i + 2])
            out.append({'trecho': s, 'contexto': ctx, 'literal': lit, 'ancoras_no_trecho': cob, 'valor_mesma_unidade': mesma_unidade, 'indice_sentenca': i})
    out.sort(key=lambda x: (not x['literal'], not x['valor_mesma_unidade'], -x['ancoras_no_trecho'], x['indice_sentenca']))
    return out[:k]


_NUM_UNID = re.compile(r'(\d+(?:[.,]\d+)?)\s*(%|[a-z]{1,12})')


_FAIXA = re.compile(r'(\d+(?:[.,]\d+)?)\s*(?:to|a|ate|-|/)\s*(\d+(?:[.,]\d+)?)\s*(%|[a-z]{1,12})')


def _valores(s):
    """(unit, number) pairs; a range '14 to 17 meters' yields both ends."""
    t = _norm(s)
    out = {(u, n.replace(',', '.')) for n, u in _NUM_UNID.findall(t)}
    for a, b, u in _FAIXA.findall(t):
        out |= {(u, a.replace(',', '.')), (u, b.replace(',', '.'))}
    return out


# Explicit scope must not be strengthened merely because all keywords match.
_ESCOPO = {
    'UNIVERSAL': {'todo', 'toda', 'todos', 'todas', 'sempre', 'all', 'every', 'always', 'each', 'cada'},
    'PARCIAL': {'algum', 'alguma', 'alguns', 'algumas', 'certas', 'certos', 'some', 'certain', 'several'},
    'EXCLUSIVO': {'somente', 'apenas', 'so', 'exclusivamente', 'only', 'solely', 'exclusively'},
}

def _escopo(texto):
    tokens = set(re.findall(r'\w+', _norm(texto)))
    return {k for k, v in _ESCOPO.items() if tokens & v}

def _conflito_escopo(afirmacao, trecho):
    a, b = _escopo(afirmacao), _escopo(trecho)
    # Absence of a qualifier is not proof of a universal or exclusive claim.
    if ('UNIVERSAL' in a and ('UNIVERSAL' not in b or 'PARCIAL' in b)) or ('EXCLUSIVO' in a and 'EXCLUSIVO' not in b):
        return True
    if 'PARCIAL' in b and 'PARCIAL' not in a:
        return True
    return False

def avaliar_semantica(a, trecho, contexto=''):
    """Does the passage SUPPORT what the claim says? Deterministic, conservative."""
    nt = _norm(trecho)
    alvo = _norm(a.get('texto'))
    if _conflito_escopo(a.get('texto'), trecho):
        return {'estado': 'PARCIAL', 'metodo': METODO_SEMANTICO, 'motivo': 'ESCOPO_NAO_SUSTENTADO', 'ancoras_presentes': [], 'ancoras_ausentes': [], 'conflitos': []}
    if alvo and len(alvo) >= 12 and re.search(r'(?<!\\w)' + re.escape(alvo) + r'(?!\\w)', nt):
        return {'estado': 'SUSTENTA', 'metodo': 'IDENTIDADE_LITERAL', 'ancoras_presentes': [], 'ancoras_ausentes': [], 'conflitos': []}
    anc = _ancoras(a)
    if not anc:
        return {'estado': 'NAO_AVALIADA', 'metodo': METODO_SEMANTICO, 'motivo': 'AFIRMACAO_SEM_ANCORAS_DECLARADAS', 'ancoras_presentes': [], 'ancoras_ausentes': [], 'conflitos': []}
    pres, aus, conf = [], [], []
    for x in anc:
        nx = _norm(x)
        if nx and nx in nt:
            pres.append(x)
            # negation right before the anchor phrase contradicts it
            pos = nt.find(nx)
            antes = nt[:pos].split()[-3:]
            if any(w in NEGACOES for w in antes):
                conf.append({'ancora': x, 'motivo': 'NEGACAO_NO_TRECHO'})
        else:
            aus.append(x)
    # a declared value: same unit with a different number in the passage contradicts it
    for u, n in _valores(' '.join(anc)):
        outros = {v for uu, v in _valores(trecho) if uu == u}
        if outros and n not in outros:
            conf.append({'valor_afirmado': n, 'unidade': u, 'valores_no_trecho': sorted(outros), 'motivo': 'VALOR_DIVERGENTE'})
    if conf:
        estado = 'CONTRADIZ'
    elif not aus:
        estado = 'SUSTENTA'
    elif pres:
        estado = 'PARCIAL'
    else:
        estado = 'NAO_SUSTENTA'
    return {'estado': estado, 'metodo': METODO_SEMANTICO, 'ancoras_presentes': pres, 'ancoras_ausentes': aus, 'conflitos': conf}


# ───────────────────────── claims ─────────────────────────
def _host(u):
    return (urlsplit(u or '').hostname or '').lower().removeprefix('www.')


def _frases_texto(t):
    return [x for x in re.split(r'(?<=[.!?])\s+', (t or '').strip()) if x]


def _avaliar_fonte_curada(fonte, acervo):
    """One curated source: every anchor must appear in a NETWORK document.
    Returns (evidence list, failures, document row)."""
    url = fonte.get('url')
    ancoras = fonte.get('ancoras') or []
    if not url or not ancoras or any(not isinstance(x, str) or len(x.strip()) < 12 for x in ancoras):
        return [], ['FONTE_OU_ANCORA_INVALIDA'], None
    d = acervo.documento(url)
    row = {'url': url, 'estado': d.get('estado'), 'origem': d.get('origem'), 'sha256': d.get('sha256')}
    if d.get('estado') != 'OBTIDO' or d.get('origem') != 'REDE':
        return [], ['DOCUMENTO_REAL_INDISPONIVEL:' + url], row
    texto = acervo.texto(d)
    ev, faltas = [], []
    for ancora in ancoras:
        padrao = r'\s+'.join(re.escape(x) for x in ancora.split())
        m = re.search(r'(?<!\w)' + padrao + r'(?!\w)', texto, re.I)
        if not m:
            faltas.append('ANCORA_CURADA_NAO_ENCONTRADA:' + url + ':' + ancora)
            continue
        ev.append({'documento': d['texto'], 'sha256': d['texto_sha256'], 'trecho': m.group(),
                   'contexto': texto[max(0, m.start() - 240):m.end() + 240],
                   'url': url, 'origem': d['origem'], 'documento_original_sha256': d['sha256']})
    return (ev if not faltas else []), faltas, row


def _fonte_satisfeita(fonte, acervo, docs):
    """A curated source, or one of its explicitly declared INDEPENDENT
    alternatives (different host, own anchors), must be fully confirmed."""
    ev, faltas, row = _avaliar_fonte_curada(fonte, acervo)
    if row:
        docs.append(row)
    if ev:
        return ev, [], fonte.get('url')
    motivos = list(faltas)
    for alt in fonte.get('alternativas') or []:
        if not isinstance(alt, dict) or _host(alt.get('url')) in ('', _host(fonte.get('url'))):
            motivos.append('ALTERNATIVA_NAO_INDEPENDENTE:' + str((alt or {}).get('url') if isinstance(alt, dict) else alt))
            continue
        ev2, f2, row2 = _avaliar_fonte_curada(alt, acervo)
        if row2:
            docs.append({**row2, 'alternativa_de': fonte.get('url')})
        if ev2:
            return ev2, [], alt.get('url')
        motivos += f2
    return [], motivos, None


def verificar_curadoria_rede(a, acervo):
    """Revalidate explicit editorial source review, not an automatic entailment.
    All reviewed source anchors must be present in current network documents.
    Local test documents never satisfy this route. Changed claim text requires
    new editorial review; no fallback to the weaker keyword-only verifier.

    §737 B1: a curated source may declare which sentences of the claim it
    sustains (``frases``: 1-based) and independent ``alternativas``. When a
    source is unavailable, the sentences whose declared sources are all
    confirmed are verified individually (``unidades_verificadas``); the fact
    as a whole stays unverified. Sources without ``frases`` sustain every
    sentence (previous joint contract, unchanged).
    """
    cur = a.get('curadoria_documental') or {}
    base = {k:v for k,v in a.items() if k not in ('evidencia_documental','contradicoes','estado_verificacao','verificacao_semantica','verificacao_documental','unidades_verificadas')}
    ev, docs, faltas = [], [], []
    frases = _frases_texto(a.get('texto'))
    por_frase = {i: [] for i in range(1, len(frases) + 1)}
    falhas_frase = {i: [] for i in range(1, len(frases) + 1)}
    if cur.get('estado') != 'REVISADA' or cur.get('texto_revisado') != a.get('texto') or not cur.get('fontes'):
        faltas.append('CURADORIA_AUSENTE_OU_TEXTO_ALTERADO')
    else:
        for fonte in cur['fontes']:
            alvo = fonte.get('frases')
            if alvo is not None and (not isinstance(alvo, list) or not alvo or any(type(i) is not int or i not in por_frase for i in alvo)):
                faltas.append('FRASES_DECLARADAS_INVALIDAS:' + str(fonte.get('url')))
                continue
            e, f, usada = _fonte_satisfeita(fonte, acervo, docs)
            faltas += f
            ev += e
            for i in (alvo or list(por_frase)):
                if e:
                    por_frase[i] += e
                else:
                    falhas_frase[i] += f or ['FONTE_NAO_CONFIRMADA']
    v = CE.verificar_afirmacao({**base,'evidencia_documental':ev,'contradicoes':[]},raiz=acervo.raiz) if not faltas and ev else {}
    ok = v.get('estado_verificacao') == CE.VERIFICADA
    unidades = []
    if not ok and not any(m.startswith(('CURADORIA_', 'FRASES_DECLARADAS')) for m in faltas):
        declarou = any(f.get('frases') is not None for f in cur.get('fontes') or [])
        for i, t in enumerate(frases, 1):
            if not declarou or falhas_frase[i] or not por_frase[i]:
                continue
            vi = CE.verificar_afirmacao({**base, 'texto': t, 'evidencia_documental': por_frase[i][:1], 'contradicoes': []}, raiz=acervo.raiz)
            if vi.get('estado_verificacao') == CE.VERIFICADA:
                unidades.append({'unidade': f"{a.get('id')}:{i}", 'texto': t, 'evidencia_documental': por_frase[i][:1]})
    estado = CE.VERIFICADA if ok else ('VERIFICADA_PARCIALMENTE_POR_FRASE' if unidades else 'EVIDENCIA_INSUFICIENTE')
    return {**base,'schema':CE.SCHEMA_AFIRMACAO,'estado_verificacao':estado,
            'publicar':False,'evidencia_documental':ev if ok else [],'contradicoes':[],
            'unidades_verificadas':[u['unidade'] for u in unidades] if not ok else [],
            'evidencia_por_unidade':{u['unidade']:u['evidencia_documental'] for u in unidades} if not ok else {},
            'verificacao_documental':{'estado':v.get('estado_verificacao','PENDENTE'),'motivos':faltas+v.get('motivos',[]),'documentos':docs},
            'verificacao_semantica':{'estado':'SUSTENTA' if ok else ('PARCIAL_POR_FRASE' if unidades else 'NAO_AVALIADA'),'metodo':'CURADORIA_EDITORIAL_EXPLICITA_VINCULADA_A_FONTES'},
            'validacao_externa':'REALIZADA' if ok or unidades else 'PENDENTE'}


def unidades_sustentadas(verificacao):
    """Sentence units usable in speech: every sentence of a fully verified
    fact, plus the individually verified sentences of a partial one."""
    out = {}
    for a in verificacao.get('afirmacoes') or []:
        if CE.sustentavel(a):
            for i, t in enumerate(_frases_texto(a.get('texto')), 1):
                out[f"{a['id']}:{i}"] = (a['id'], t)
        else:
            frases = _frases_texto(a.get('texto'))
            for u in a.get('unidades_verificadas') or []:
                fid, i = u.rsplit(':', 1)
                if fid == a.get('id') and i.isdigit() and 1 <= int(i) <= len(frases):
                    out[u] = (fid, frases[int(i) - 1])
    return out


def verificar(a, acervo: AcervoDocumental):
    """One claim through documentary acquisition + documentary and semantic checks."""
    urls = list(dict.fromkeys([u for u in (a.get('fontes_documentais') or []) if isinstance(u, str)] or ([a['fonte']] if a.get('fonte') else [])))
    docs, apoio, contra, parciais = [], [], [], []
    for u in urls:
        e = acervo.documento(u)
        linha = {'url': u, 'estado': e['estado'], **({'sha256': e['sha256'], 'origem': e['origem'], 'documento': e['texto']} if e['estado'] == 'OBTIDO' else {'motivo': e.get('motivo')})}
        if e['estado'] == 'OBTIDO':
            texto = acervo.texto(e)
            trechos = localizar_trechos(a, texto)
            linha['trechos'] = []
            for t in trechos:
                sem = avaliar_semantica(a, t['trecho'], t['contexto'])
                linha['trechos'].append({**t, 'semantica': sem})
                ev = {'documento': e['texto'], 'sha256': e['texto_sha256'], 'trecho': t['trecho'], 'contexto': t['contexto'], 'url': u,
                      'origem': e['origem'], 'documento_original_sha256': e['sha256']}
                if sem['estado'] == 'SUSTENTA':
                    apoio.append(ev)
                elif sem['estado'] == 'CONTRADIZ':
                    contra.append({**ev, 'conflitos': sem['conflitos']})
                elif sem['estado'] == 'PARCIAL':
                    parciais.append({**ev, 'ancoras_ausentes': sem['ancoras_ausentes']})
            if not trechos:
                linha['motivo'] = 'NENHUM_TRECHO_LOCALIZADO'
        docs.append(linha)
    obtidos = [d for d in docs if d['estado'] == 'OBTIDO']
    # documentary check = the EXISTING contract, fed only with supporting passages
    base = {k: v for k, v in a.items() if k not in ('evidencia_documental', 'contradicoes', 'estado_verificacao', 'verificacao_semantica', 'verificacao_documental')}
    doc = CE.verificar_afirmacao({**base, 'evidencia_documental': apoio[:1], 'contradicoes': [{'fonte': c['url'], 'trecho': c['trecho'], 'resolvida': False} for c in contra]},
                                 raiz=acervo.raiz) if apoio or contra else None
    if contra:
        estado = 'CONTRADITADA'
        sem_final = 'CONTRADIZ'
    elif apoio and doc and doc['estado_verificacao'] == CE.VERIFICADA:
        estado, sem_final = CE.VERIFICADA, 'SUSTENTA'
    elif not obtidos:
        estado, sem_final = 'DOCUMENTO_INDISPONIVEL', 'NAO_AVALIADA'
    elif parciais:
        estado, sem_final = 'EVIDENCIA_INSUFICIENTE', 'PARCIAL'
    elif apoio:
        estado, sem_final = 'EVIDENCIA_NAO_CONFERE', 'SUSTENTA'   # passage supports but value/date/location contract failed
    else:
        estado, sem_final = 'EVIDENCIA_NAO_CONFERE' if any(d.get('trechos') for d in obtidos) else 'EVIDENCIA_INSUFICIENTE', \
            'NAO_AVALIADA' if not _ancoras(a) else 'NAO_SUSTENTA'
    return {**base, 'schema': CE.SCHEMA_AFIRMACAO, 'estado_verificacao': estado, 'publicar': False,
            'evidencia_documental': apoio[:1] if estado == CE.VERIFICADA else [],
            'contradicoes': [{'fonte': c['url'], 'trecho': c['trecho'], 'conflitos': c['conflitos'], 'resolvida': False} for c in contra],
            'verificacao_documental': {'estado': (doc or {}).get('estado_verificacao', 'SEM_TRECHO_DE_APOIO'), 'motivos': (doc or {}).get('motivos', []),
                                       'documentos': docs},
            'verificacao_semantica': {'estado': sem_final, 'metodo': METODO_SEMANTICO, 'parciais': parciais[:2]},
            'validacao_externa': 'PENDENTE' if obtidos and all(d.get('origem') == 'DOCUMENTO_LOCAL_IDENTIFICADO' for d in obtidos) else ('REALIZADA' if obtidos else 'IMPOSSIVEL_SEM_DOCUMENTO')}


def pesquisar(afirmacoes, acervo: AcervoDocumental):
    """Research every claim; documents are fetched once and reused."""
    out = []
    for a in afirmacoes:
        if 'curadoria_documental' in a:
            v = verificar_curadoria_rede(a, acervo)
            v['variantes_verificadas'] = []
            if CE.sustentavel(v):
                from src.v4.rota_canonica_e405 import variante_fiel
                cur = a['curadoria_documental']
                for alt in cur.get('variantes') or []:
                    texto = alt.get('texto_revisado')
                    if alt.get('estado') != 'REVISADA' or not isinstance(texto, str) or not variante_fiel(a['texto'], texto)[0]:
                        continue
                    vv = verificar_curadoria_rede({**a, 'texto': texto, 'curadoria_documental': {**cur, 'texto_revisado': texto, 'variantes': []}}, acervo)
                    if CE.sustentavel(vv):
                        v['variantes_verificadas'].append(vv)
            out.append(v)
            continue
        if a.get('evidencia_documental') and not a.get('fontes_documentais'):
            # curated evidence (earlier fixtures): same documentary contract, plus
            # the separate semantic check over the curated passage
            # The brief links this claim to this passage (a recorded human
            # curation = the semantic judgment). The automatic check still runs:
            # it cannot overrule a curated paraphrase, but a detected
            # contradiction (negation / divergent value) downgrades the claim.
            v = CE.verificar_afirmacao(a, raiz=acervo.repo)
            sem = [avaliar_semantica(a, e.get('trecho', '')) for e in a['evidencia_documental']]
            contra = [s for s in sem if s['estado'] == 'CONTRADIZ']
            escopo = any(s.get('motivo') == 'ESCOPO_NAO_SUSTENTADO' for s in sem)
            estado = 'CONTRADITADA' if contra else 'EVIDENCIA_INSUFICIENTE' if escopo else v['estado_verificacao']
            out.append({**v, 'estado_verificacao': estado,
                        'verificacao_documental': {'estado': v['estado_verificacao'], 'motivos': v.get('motivos', []), 'documentos': 'CURADOS'},
                        'verificacao_semantica': {'estado': 'CONTRADIZ' if contra else 'PARCIAL' if escopo else ('SUSTENTA' if v['estado_verificacao'] == CE.VERIFICADA else 'NAO_AVALIADA'),
                                                  'metodo': 'VINCULO_CURADO_DO_TRECHO', 'verificacao_automatica': [s['estado'] for s in sem]}})
            continue
        out.append(verificar(a, acervo))
    return out


def resumo(verificadas):
    est = {}
    for a in verificadas:
        est[a['estado_verificacao']] = est.get(a['estado_verificacao'], 0) + 1
    return {'schema': SCHEMA, 'publicar': False, 'publicacao_permitida': False, 'estados': est,
            'todas_verificadas': bool(verificadas) and all(CE.sustentavel(a) for a in verificadas),
            'metodo_semantico': METODO_SEMANTICO, 'afirmacoes': verificadas}


# ───────────────────────── script construction in the real route (E254) ─────────────────────────
def fala_verificada(case, report, verificacao):
    """Fail closed if the planned speech is not the reviewed fact or an exact
    sequence of its declared sentences. Needs must identify the same facts."""
    facts = {a['id']: a for a in verificacao.get('afirmacoes', []) if CE.sustentavel(a)}
    needs = {n['id']: n.get('fatos', []) for n in report.get('triagem', [])}
    units = unidades_sustentadas(verificacao)
    parciais = {fid for fid, _ in units.values() if fid not in facts}
    errors = []
    spoken = set()
    for k, ch in enumerate(case.get('chapters', [])):
        ids = list(dict.fromkeys(f for n in ch.get('needs', []) for f in needs.get(n, [])))
        claims = ch.get('claims') or []
        ok = bool(ids) and all(f in facts or (claims and f in parciais) for f in ids) and all(needs.get(n) for n in ch.get('needs', []))
        if claims:
            seen = []
            for cl in claims:
                unit = cl.get('unit')
                fid, s = units.get(unit, (None, None))
                cn = cl.get('needs') or []
                # E406: a claim may voice support sentences of the SAME fact over
                # its picture; every voiced sentence must still be verified and
                # the text must be exactly those sentences in source order.
                grupo = cl.get('units') or [unit]
                vals = [units.get(x, (None, None)) for x in grupo]
                ordem = [int(x.rsplit(':', 1)[1]) for x in grupo if ':' in x]
                texto = ' '.join(t or '' for _, t in vals)
                ok = (ok and bool(cn) and fid is not None and unit in grupo and all(f == fid for f, _ in vals) and ordem == sorted(ordem)
                      and texto == cl.get('text') and all(needs.get(n) == [fid] for n in cn) and (len(grupo) == 1 or s in texto))
                if any(x in spoken for x in grupo):
                    ok = False
                spoken.update(grupo)
                seen.extend(cn)
            ok = ok and seen == ch.get('needs') and ch.get('speech') == ' '.join(cl.get('text', '') for cl in claims)
        else:
            ok = ok and ch.get('speech') == ' '.join(facts[f].get('texto', '') for f in ids if f in facts)
        if not ok:
            errors.append({'indice': k, 'titulo': ch.get('title'), 'motivo': 'FALA_NAO_VINCULADA_A_FATO_VERIFICADO'})
    return errors


def restringir_relatorio(report, verificacao):
    """The E254 script may only voice VERIFIED facts. Chapters whose facts are not
    all verified are removed (speech is never rewritten here, so nothing is
    invented); their needs leave the triage/coverage so the existing bridge and
    gates replan with what remains. The subject (tema) is preserved; an empty or
    too short result is blocked by the existing capacity/preflight gates."""
    est = {a.get('id'): a.get('estado_verificacao') for a in verificacao.get('afirmacoes') or []}
    case = json.loads(json.dumps(report['case']))
    need_fatos = {n['id']: n['fatos'] for n in report['triagem']}
    mantidos, removidos = [], []
    for k, ch in enumerate(case['chapters']):
        fatos = sorted({f for i in ch['needs'] for f in need_fatos.get(i, [])})
        ok = bool(fatos) and all(est.get(f) == CE.VERIFICADA for f in fatos)
        (mantidos if ok else removidos).append({'indice': k, 'titulo': ch.get('title'), 'fatos': fatos,
                                                 'estados': {f: est.get(f, 'SEM_VERIFICACAO') for f in fatos}})
    keep = {m['indice'] for m in mantidos}
    ids = {i for k, ch in enumerate(case['chapters']) if k in keep for i in ch['needs']}
    case['chapters'] = [ch for k, ch in enumerate(case['chapters']) if k in keep]
    rep = {**report, 'case': case, 'triagem': [n for n in report['triagem'] if n['id'] in ids],
           'cobertura': [r for r in report['cobertura'] if r['necessidade_id'] in ids]}
    if report.get('asset_first') is not None:
        # The portfolio may include registered or dynamically reviewed needs
        # beyond the fixed draft. Preserve only those tied to verified facts,
        # or (§737) bound to an individually verified sentence of the fact.
        unid = unidades_sustentadas(verificacao)
        opt_unit = {o['id']: o.get('unit') for o in report['asset_first'].get('options') or []}
        ids = {n['id'] for n in report['triagem'] if n.get('fatos') and (all(est.get(f)==CE.VERIFICADA for f in n['fatos'])
               or (opt_unit.get(n['id']) in unid and n['fatos'] == [unid[opt_unit[n['id']]][0]]))}
        rep.update(triagem=[n for n in report['triagem'] if n['id'] in ids],
                   cobertura=[r for r in report['cobertura'] if r['necessidade_id'] in ids],
                   asset_first={**report['asset_first'],'options':[o for o in report['asset_first']['options'] if o['id'] in ids]})
    # E406: sentences that may NOT be voiced (support sentences included).
    sust = unidades_sustentadas(verificacao)
    nao_verificadas = []
    for f in case.get('fatos') or []:
        for i, _ in enumerate(_frases_texto(f.get('descricao')), 1):
            u_ = f"{f['id']}:{i}"
            if est.get(f['id']) != CE.VERIFICADA and u_ not in sust:
                nao_verificadas.append(u_)
    if isinstance(case.get('editorial_asset_first'), dict):
        case['editorial_asset_first']['unidades_sem_verificacao'] = nao_verificadas
        rep['case'] = case
    diag = {'schema': SCHEMA, 'publicar': False, 'tema_preservado': case.get('tema'), 'capitulos_mantidos': mantidos, 'capitulos_removidos': removidos,
            'gancho_preservado': 0 in keep, 'texto_reescrito': False,
            'unidades_parciais_verificadas': sorted(u for u, (f, _) in unidades_sustentadas(verificacao).items() if est.get(f) != CE.VERIFICADA),
            'roteiro_vazio': not case['chapters'] and not (report.get('asset_first') is not None and rep['asset_first']['options'])}
    return rep, case, diag
