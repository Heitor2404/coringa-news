"""Comando -> assunto -> documentos e passagens citáveis (sem chave, US$ 0)."""
from __future__ import annotations

import hashlib
import json
import re
import unicodedata
from urllib.parse import quote, urlencode, urlsplit

_VERBO = r'(?:quero|queria|gostaria de|fa[çc]a|fazer|gere|gerar|crie|criar|produza|produzir|monte|preciso(?: de)?|me (?:d[êe]|fa[çc]a))'
_COMANDO = re.compile(r'^\s*(?:(?:eu|por favor,?)\s+)*(?:' + _VERBO + r'\s+)*(?:(?:um|uma|o|mais um)\s+)?(?:novo\s+)?(?:v[íi]deo|document[áa]rio|short|reel|epis[óo]dio)s?'
                      r'(?:\s+(?:curto|documental|novo|completo))*\s+(?:sobre|a respeito d[eoa]s?|explicando|contando|mostrando|falando d[eoa]s?|d[eoa]s?)\s+', re.I)
_SECOES_FORA = re.compile(r'^=+\s*(see also|references|notes|further reading|external links|bibliography|sources|citations|ver também|referências|notas|ligações externas|bibliografia|leitura)\b', re.I)
VAZIAS = set('the and for with from that this what why how are was were has have into over about que com para dos das uma por como mais foi sao nos nas the porque qual quais'.split())
REDES = ('youtube.com', 'youtu.be', 'facebook.com', 'instagram.com', 'tiktok.com', 'reddit.com', 'x.com', 'twitter.com', 'pinterest.', 'quora.com',
         'wikipedia.org', 'wikimedia.org', 'doi.org', 'amazon.')


def dobrar(s):
    s = unicodedata.normalize('NFKD', str(s or '')).casefold()
    return ''.join(c for c in s if not unicodedata.combining(c))


def termos(s):
    return [w for w in re.findall(r'[a-z0-9]{3,}', dobrar(s)) if w not in VAZIAS]


def interpretar(comando):
    """'Quero um vídeo sobre o Holocausto' -> 'Holocausto'. Um tema puro passa igual."""
    t = ' '.join(str(comando or '').split()).strip(' "\'.!')
    m = _COMANDO.match(t)
    t = t[m.end():] if m else t
    t = re.sub(r'^(?:o|a|os|as)\s+', '', t, flags=re.I).strip(' "\'.!')
    if not termos(t) or len(t) > 160:
        raise ValueError('E411-COMANDO-SEM-ASSUNTO')
    return t[0].upper() + t[1:]


_ANGULO = re.compile(r'^(?:(?:como|por ?que|porque|quando|onde|quem|o que|qual|quais|de que forma)\b\s*(?:é que\s+)?(?:(?:é|foi|foram|s[ãa]o|funciona(?:m|va|vam)?|surgi(?:u|ram)|nasceu|aconteceu|acontece|ocorre(?:u)?)\b\s*)?|'
                     r'a (?:hist[óo]ria|origem|verdade|import[âa]ncia|queda|ci[êe]ncia|vida) d[eoa]s?\s+|os? (?:mist[ée]rio|segredo|fim|funcionamento)s? d[eoa]s?\s+)', re.I)


def nucleos(assunto):
    """Do pedido ao que se procura no acervo documental, do mais fiel ao mais amplo.
    'Como funciona o marca-passo' -> [pedido, 'marca-passo']. O ângulo pedido continua
    indo inteiro para o redator."""
    out = [assunto]
    t = re.sub(r'^(?:o|a|os|as|um|uma)\s+', '', _ANGULO.sub('', assunto.strip(' ?!')).strip(), flags=re.I)
    if termos(t) and t.lower() != assunto.lower():
        out.append(t)
    ws = t.split()
    if len(ws) >= 2 and _ANGULO.match(assunto) and termos(' '.join(ws[:-1])):
        out.append(' '.join(ws[:-1]))      # 'os vaga-lumes brilham' -> 'vaga-lumes'
    return list(dict.fromkeys(out))


def slug(s):
    return re.sub(r'[^a-z0-9]+', '_', dobrar(s)).strip('_')[:48]


class Wikipedia:
    """API pública. `get(url, hosts, limite)` é o Transporte do motor (injetado)."""

    def __init__(self, get):
        self.get = get

    def api(self, lang, **p):
        h = f'{lang}.wikipedia.org'
        return json.loads(self.get(f'https://{h}/w/api.php?' + urlencode({'format': 'json', 'formatversion': 2, 'redirects': 1, **p}), {h}, 4_000_000))

    def buscar(self, lang, q, n=4):
        return [x['title'] for x in self.api(lang, action='query', list='search', srsearch=q, srlimit=n, srnamespace=0)['query']['search']]

    def artigo(self, lang, titulo):
        d = self.api(lang, action='query', titles=titulo, prop='extracts|langlinks|coordinates|pageprops|info', explaintext=1, inprop='url',
                     lllimit=500, lllang='en' if lang == 'pt' else 'pt')
        p = d['query']['pages'][0]
        if p.get('missing') or not p.get('extract'):
            return None
        c = (p.get('coordinates') or [{}])[0]
        return {'lang': lang, 'titulo': p['title'], 'url': p.get('fullurl') or f"https://{lang}.wikipedia.org/wiki/{quote(p['title'].replace(' ', '_'))}",
                'texto': p['extract'], 'outro_idioma': next((x['title'] for x in p.get('langlinks') or []), None),
                'desambiguacao': 'disambiguation' in (p.get('pageprops') or {}),
                'lonlat': [c['lon'], c['lat']] if 'lon' in c else None}

    def coordenada(self, titulo):
        """Coordenada declarada no artigo do lugar (fonte citável); None = desconhecida."""
        d = self.api('en', action='query', titles=titulo, prop='coordinates|info', inprop='url')
        p = d['query']['pages'][0]
        c = (p.get('coordinates') or [{}])[0]
        return {'titulo': p['title'], 'lonlat': [c['lon'], c['lat']], 'fonte': p.get('fullurl')} if 'lon' in c else None


def vocabulario(artigos, n=70):
    """Palavras que caracterizam o assunto: mais frequentes no artigo principal."""
    c = {}
    for a in artigos:
        for w in termos(a['texto'][:60_000]):
            if len(w) >= 5 and not w.isdigit():
                c[w] = c.get(w, 0) + 1
    return {w for w, _ in sorted(c.items(), key=lambda x: (-x[1], x[0]))[:n]}


def mesmo_assunto(texto, vocab, minimo=.2):
    """Homônimo (série de TV, software, empresa) compartilha o nome, não o vocabulário."""
    return not vocab or len(vocab & set(termos(texto))) / len(vocab) >= minimo


_OBRA_PT = r'filme|longa-metragem|s[ée]rie|telenovela|[áa]lbum|can[çc][ãa]o|single|romance|livro|jogo|banda|epis[óo]dio|personagem|mang[áa]|anime|m[úu]sica'
_OBRA_EN = r'film|television series|tv series|sitcom|album|song|single|novel|book|video game|band|episode|character|manga|anime|musical'
_E_OBRA = re.compile(r"\b(?:é|foi|s[ãa]o|is|was|are)\s+(?:um|uma|o|a|the|an?)\s+(?:[\w'’-]+\s+){0,7}?(?:" + _OBRA_PT + '|' + _OBRA_EN + r')\b', re.I)


def obra_homonima(a, pedido):
    """Filme, álbum ou jogo com o nome do assunto não é o assunto, a menos que o pedido diga
    (run 49577902503: 'trem-bala japonês' virou o filme 'Bullet Train')."""
    if re.search(r'\b(?:' + _OBRA_PT + '|' + _OBRA_EN + r')s?\b', pedido, re.I):
        return False
    return bool(re.search(r'\((?:[^)]*\b)?(?:' + _OBRA_PT + '|' + _OBRA_EN + r')\b[^)]*\)$', a['titulo'], re.I) or _E_OBRA.search(re.sub(r'\([^)]*\)', '', a['texto'][:400])[:260]))


_LUGAR = re.compile(r"\b(?:é|foi|is|was)\s+(?:um|uma|o|a|an?|the)\s+(?:[\w'’-]+\s+){0,3}?(?:munic[íi]pio|cidade|freguesia|comuna|bairro|vila|aldeia|sobrenome|municipality|town|village|commune|surname)\b", re.I)


def resolver(assunto, wiki):
    """Pedido -> documento. Título exato de qualquer núcleo do pedido; depois a busca."""
    erro, ns = None, nucleos(assunto)
    ordem = ns[1:] + ns[:1]
    for q in ordem:
        a = _exato(q, wiki)
        if a:
            return {**_resolver(q, wiki, a), 'assunto': assunto, 'nucleo': q}
    for q in ordem:
        try:
            return {**_resolver(q, wiki, None, pergunta=len(ns) > 1), 'assunto': assunto, 'nucleo': q}
        except ValueError as e:
            erro = e
    raise erro


def _exato(q, wiki):
    """Título exato/redirecionamento da própria enciclopédia: 'Aurora boreal' leva a 'Aurora polar';
    a busca por semelhança levou a 'Catedral da Aurora Boreal' (run 49561009086)."""
    for lang in ('pt', 'en'):
        a = None
        for _ in (0, 1):     # falha de rede não pode trocar o assunto em silêncio (run 49588010101, Coca-Cola)
            try:
                a = wiki.artigo(lang, q[0].upper() + q[1:])
                break
            except Exception:
                continue
        if a and not a['desambiguacao']:
            return a
    return None


def _resolver(assunto, wiki, exato=None, pergunta=False):
    """Artigo principal em pt e en + até dois relacionados. Nunca troca de assunto: o
    escolhido é o que mais cobre as palavras do pedido no título e na abertura."""
    alvo = {w[:5] for w in termos(assunto)}
    arts = {exato['lang']: exato} if exato else {}
    for lang in () if arts else ('pt', 'en'):
        try:
            ts = wiki.buscar(lang, assunto)
        except Exception:
            ts = []
        notas = []
        for k, t in enumerate(ts):
            a = wiki.artigo(lang, t)
            if not a or a['desambiguacao'] or obra_homonima(a, assunto) or (pergunta and _LUGAR.search(a['texto'][:200])):
                continue
            tit, ini = {w[:5] for w in termos(a['titulo'])}, {w[:5] for w in termos(a['texto'][:900])}
            cob = len(alvo & (tit | ini)) / max(1, len(alvo))
            no_tit = len(alvo & tit) / max(1, len(alvo))
            if cob < .6 and no_tit < .5:
                continue
            # cobre o pedido inteiro > está no título > título enxuto > ordem da busca
            notas.append((cob + .35 * no_tit - .08 * len(tit - alvo) - .03 * k, a))
        if notas:
            arts[lang] = max(notas, key=lambda x: x[0])[1]
    if 'pt' in arts and arts['pt']['outro_idioma'] and (arts.get('en') or {}).get('titulo') != arts['pt']['outro_idioma']:
        a = wiki.artigo('en', arts['pt']['outro_idioma'])
        if a:
            arts['en'] = a
    elif 'en' in arts and 'pt' not in arts and arts['en']['outro_idioma']:
        a = wiki.artigo('pt', arts['en']['outro_idioma'])
        if a:
            arts['pt'] = a
    if not arts:
        raise ValueError('E411-ASSUNTO-SEM-DOCUMENTO')
    principal = arts.get('en') or arts['pt']
    rel = []
    try:
        # 'morelike' compara o CONTEÚDO; busca por título trazia homônimos
        # (run 49550875519: 'Cannibal Holocaust' e 'James E. Webb')
        for t in wiki.buscar(principal['lang'], 'morelike:' + principal['titulo'], 6):
            if len(rel) < 2 and t != principal['titulo'] and not re.match(r'(list|lista|index|outline|timeline) ', t, re.I):
                a = wiki.artigo(principal['lang'], t)
                if a and not a['desambiguacao'] and not obra_homonima(a, assunto) and mesmo_assunto(a['texto'], vocabulario([principal])):
                    rel.append(a)
    except Exception:
        pass
    return {'assunto': assunto, 'assunto_en': re.sub(r'\s*\(.*?\)', '', principal['titulo']), 'principais': list(arts.values()), 'relacionados': rel,
            'artigos_interesse': [f"{a['lang']}:{a['titulo']}" for a in arts.values()]}


def frases(texto):
    out = []
    for par in texto.split('\n'):
        if par.startswith('=') and _SECOES_FORA.match(par):
            break
        if par.startswith('=') or len(par) < 40:
            continue
        for s in re.split(r'(?<=[.!?])\s+(?=[A-ZÀ-Ý0-9"“])', par):
            s = ' '.join(s.split())
            if 45 <= len(s) <= 520:
                out.append(s)
    return out


def documentos_web(leads, assunto_en, paginas, limite=4, vocab=()):
    """Texto de páginas independentes já descobertas (robots respeitado)."""
    from bs4 import BeautifulSoup
    alvo, out, hosts, erros = set(termos(assunto_en)), [], set(), []
    for x in leads:
        h = urlsplit(x['page']).hostname or ''
        if len(out) >= limite or len(hosts) >= limite * 4:
            break
        if x['kind'] != 'web' or h in hosts or any(r in h for r in REDES) or not alvo & set(termos(x['title'] + ' ' + x['description'])):
            continue
        hosts.add(h)
        try:
            if not paginas.allowed(x['page']):
                raise ValueError('ROBOTS')
            st, loc, raw = paginas.request(x['page'])
            if st in (301, 302, 303, 307, 308) and loc and urlsplit(loc).hostname in (h, 'www.' + h, h.removeprefix('www.')) and paginas.allowed(loc):
                x = {**x, 'page': loc}
                st, loc, raw = paginas.request(loc)
            if st != 200:
                raise ValueError(f'HTTP {st}')
            s = BeautifulSoup(raw, 'html.parser')
            for t in s(['script', 'style', 'nav', 'footer', 'header', 'aside', 'form']):
                t.decompose()
            txt = '\n'.join(' '.join(p.get_text(' ', strip=True).split()) for p in s.find_all('p'))
            if len(alvo & set(termos(txt))) >= max(1, len(alvo) // 2) and len(frases(txt)) >= 4 and mesmo_assunto(txt, set(vocab)):
                out.append({'lang': (s.html.get('lang') or '?')[:2] if s.html else '?', 'titulo': x['title'] or h, 'url': x['page'], 'texto': txt, 'lonlat': None})
        except Exception as e:
            erros.append({'host': h, 'motivo': str(e)[:80]})
    return out, erros


def passagens(res, externos=(), limite_chars=46_000):
    """Passagens numeradas com URL e SHA do documento; toda frase do roteiro cita uma."""
    pr = res['principais']
    ordem = [(a, .5 if a['lang'] == 'en' else .22) for a in sorted(pr, key=lambda a: a['lang'] != 'en')] + \
            [(a, .12) for a in externos] + [(a, .1) for a in res['relacionados']]
    out, total = [], 0
    for a, cota in ordem:
        usado, sha = 0, hashlib.sha256(a['texto'].encode()).hexdigest()
        for s in frases(a['texto']):
            if usado + len(s) > limite_chars * cota or total + len(s) > limite_chars:
                break
            out.append({'id': f'p{len(out) + 1}', 'texto': s, 'url': a['url'], 'titulo': a['titulo'], 'lang': a['lang'], 'doc_sha256': sha})
            usado += len(s)
            total += len(s)
    return out
