"""E407 — universal discovery routes on the ChatGPT contract (descoberta_universal_e407).

One topic portfolio per documentary (not per sentence), across free public
indexes, WITHOUT filtering by commercial licence: discovery, reference and
authorized use are separate (every lead is ``rights='UNVERIFIED'``,
``route='DISCOVERY_ONLY'``, ``coverage_credit=False``). Usable media still
enters the film only through the canonical acquisition routes with their own
individual receipts. Leads serve three consumers:
- the canonical director (subject vocabulary / pool hints, never evidence);
- the art direction (references to create ORIGINAL representations, never copies);
- metrics (how much exists per kind/domain/licence class).

Providers (free, no paid key): Openverse (all licences), Wikimedia Commons
(video/animation/vector/3D file types), NASA Images, Internet Archive (any
licence), Sketchfab (3D models, public search). Brave/YouTube adapters of the
contract activate only when their keys exist (BRAVE_API_KEY / YOUTUBE_API_KEY);
none is configured, so they are reported as NOT_CONFIGURED - no paid service.
Exact API hosts only; no scraping, no media bytes downloaded here.
"""
from __future__ import annotations

import json
import os
from urllib.parse import urlencode, urlsplit

from src.v4 import descoberta_universal_e407 as U

HOSTS = {'openverse': 'api.openverse.org', 'commons': 'commons.wikimedia.org', 'nasa': 'images-api.nasa.gov',
         'archive': 'archive.org', 'sketchfab': 'api.sketchfab.com'}
MAX_JSON = 3_000_000


def _json(t, host, path, params):
    raw = t.get('https://' + host + path + '?' + urlencode(params, doseq=True), {host}, MAX_JSON)
    return json.loads(raw)


def openverse(t, kind, q):
    if kind != 'image':
        return []
    d = _json(t, HOSTS['openverse'], '/v1/images/', {'q': q[:200], 'page_size': 20, 'mature': 'false'})   # all licences
    out = []
    for r in d.get('results') or []:
        lic = ' '.join(str(r.get(k) or '') for k in ('license', 'license_version')).strip()
        x = U.lead(r.get('foreign_landing_url') or r.get('url'), 'image', r.get('title'), ' '.join(g.get('name', '') for g in r.get('tags') or [] if isinstance(g, dict)),
                   preview=r.get('thumbnail'), media=r.get('url'), provider='openverse', license_hint=('CC ' + lic.upper()) if lic else None)
        if x:
            out.append(x)
    return out


COMMONS_TIPOS = {'video': 'filetype:video', 'animation': 'filemime:image/gif', 'vector': 'filemime:image/svg+xml', 'model3d': 'filemime:application/sla',
                 'image': 'filetype:bitmap'}


def commons(t, kind, q):
    if kind not in COMMONS_TIPOS:
        return []
    d = _json(t, HOSTS['commons'], '/w/api.php', {'action': 'query', 'format': 'json', 'generator': 'search', 'gsrnamespace': 6, 'gsrlimit': 20,
                                                    'gsrsearch': q[:200] + ' ' + COMMONS_TIPOS[kind], 'prop': 'imageinfo', 'iiprop': 'url|size|extmetadata',
                                                    'iiurlwidth': 320})
    out = []
    for p in ((d.get('query') or {}).get('pages') or {}).values():
        ii = (p.get('imageinfo') or [{}])[0]
        meta = ii.get('extmetadata') or {}
        lic = (meta.get('LicenseShortName') or {}).get('value')
        desc = (meta.get('ImageDescription') or {}).get('value') or ''
        x = U.lead(ii.get('descriptionurl'), kind, str(p.get('title') or '').removeprefix('File:'), desc, preview=ii.get('thumburl'),
                   media=ii.get('url'), provider='commons', license_hint=lic)
        if x:
            out.append(x)
            if isinstance(ii.get('width'), int) and isinstance(ii.get('height'), int):
                DIMENSOES[x['id']] = (ii['width'], ii['height'])
    return out


# E409 (Claude): source dimensions observed in catalogue metadata (side table:
# a lead's identity is validated byte-for-byte and must not change). Unknown
# dimensions stay unknown, never "incapable".
DIMENSOES: dict = {}
# 9:16 cover window from a landscape source with upscale <= 1.25 needs a
# source height >= 1920/1.25; a 4:5 window needs >= 1350/1.25.
ALTURA_VERTICAL = 1536
ALTURA_4X5 = 1080


def capacidade_vertical(kind, w, h):
    """'capaz' | 'parcial' | 'incapaz' | 'desconhecida' (metadata only).
    capaz: native portrait/square, or landscape tall enough for a sharp 9:16
    window; parcial: only a 4:5 window (still >= 45% of the screen) if the
    reviewed region is narrow; incapaz: letterbox only (Tibet, run 49417096678)."""
    if kind not in ('image', 'video', 'animation') or not isinstance(w, int) or not isinstance(h, int) or w <= 0 or h <= 0:
        return 'desconhecida'
    if h >= w:
        # portrait/square fills 9:16 or 1:1; sharp only up to 1.25x upscale
        return 'capaz' if w >= 864 else 'parcial' if w >= 480 else 'incapaz'
    if h >= ALTURA_VERTICAL:
        return 'capaz'
    if h >= ALTURA_4X5:
        return 'parcial'
    return 'incapaz'


def resumo_vertical(leads, limite=12):
    from collections import Counter
    c = Counter()
    melhores = []
    for x in leads:
        wh = DIMENSOES.get(x['id'])
        k = capacidade_vertical(x['kind'], *(wh or (None, None)))
        c[k] += 1
        if k in ('capaz', 'parcial') and len(melhores) < limite:
            melhores.append({'titulo': x['title'][:90], 'pagina': x['page'], 'tipo': x['kind'], 'dimensoes': list(wh),
                             'licenca': x.get('license_hint'), 'capacidade': k})
    return {'contagem': dict(c), 'candidatos': melhores, 'coverage_credit': False}


def nasa(t, kind, q):
    if kind not in ('video', 'image'):
        return []
    d = _json(t, HOSTS['nasa'], '/search', {'q': q[:200], 'media_type': 'video' if kind == 'video' else 'image', 'page_size': 20})
    out = []
    for it in ((d.get('collection') or {}).get('items') or []):
        da = (it.get('data') or [{}])[0]
        nid = da.get('nasa_id')
        if not isinstance(nid, str):
            continue
        thumb = next((lk.get('href') for lk in it.get('links') or [] if lk.get('render') == 'image'), None)
        x = U.lead('https://images.nasa.gov/details/' + nid, kind, da.get('title'), da.get('description'), preview=thumb,
                   provider='nasa', license_hint='NASA media guidelines (individual review)')
        if x:
            out.append(x)
    return out


def archive(t, kind, q):
    if kind not in ('video', 'animation'):
        return []
    d = _json(t, HOSTS['archive'], '/advancedsearch.php', {'q': q[:200] + ' AND mediatype:(movies)', 'fl[]': ['identifier', 'title', 'description', 'licenseurl'],
                                                          'rows': 20, 'output': 'json'})
    out = []
    for r in ((d.get('response') or {}).get('docs') or []):
        ident = r.get('identifier')
        if not isinstance(ident, str):
            continue
        desc = r.get('description')
        x = U.lead('https://archive.org/details/' + ident, 'video', r.get('title'), ' '.join(desc) if isinstance(desc, list) else desc,
                   preview='https://archive.org/services/img/' + ident, provider='archive', license_hint=r.get('licenseurl'))
        if x:
            out.append(x)
    return out


def sketchfab(t, kind, q):
    if kind != 'model3d':
        return []
    d = _json(t, HOSTS['sketchfab'], '/v3/search', {'type': 'models', 'q': q[:200], 'count': 20})
    out = []
    for r in d.get('results') or []:
        thumbs = sorted(((x.get('width') or 0, x.get('url')) for x in ((r.get('thumbnails') or {}).get('images') or []) if x.get('url')), key=lambda x: x[0])
        lic = r.get('license') if isinstance(r.get('license'), str) else ((r.get('license') or {}).get('label') if isinstance(r.get('license'), dict) else None)
        x = U.lead(r.get('viewerUrl'), 'model3d', r.get('name'), r.get('description'), preview=next((u for w, u in thumbs if w >= 200), thumbs[-1][1] if thumbs else None),
                   provider='sketchfab', license_hint=lic or ('downloadable' if r.get('isDownloadable') else 'view-only'))
        if x:
            out.append(x)
    return out


from src.v4.descoberta_extra_e412 import loc_video, peertube

PROVEDORES = {'openverse': openverse, 'commons': commons, 'nasa': nasa, 'archive': archive, 'sketchfab': sketchfab, 'loc_video': loc_video, 'peertube': peertube}
# contract kinds -> universal query ("web" stays with the keyed web providers)
TIPO_DA_CONSULTA = {'web': None, 'video': 'video', 'image': 'image', 'animation': 'animation'}


def descobrir(subject, transporte, caminho, *, provedores=None):
    """Topic portfolio (cached, deduplicated) + licence-class summary."""
    from src.v4 import descoberta_web_aberta_e410 as W
    prov = dict({**W.providers(), **PROVEDORES} if provedores is None else provedores)
    port = U.Portfolio(caminho)
    vistos = []
    for nome, fn in prov.items():
        def search(kind, q, fn=fn):
            if nome == 'searxng':
                return fn(transporte,kind,q)
            if nome in ('crossref','nasa_svs','gdelt'):
                # one bare-subject request per provider, not five identical searches
                if kind!='web' or q.endswith('3D model vector illustration'):return []
                return fn(transporte,'web',subject)
            k2 = TIPO_DA_CONSULTA.get(kind, kind)
            rows = []
            # The contract phrases queries for web engines ("... footage b-roll");
            # catalogue APIs AND every word (run 48428036700: 0 results on all 5).
            # Catalogues get the bare subject; the media kind goes in the API filter.
            # The 5th contract query asks 3D/vector: route it to the right kinds.
            for kk in ((k2,) if k2 else ('model3d', 'vector')):
                rows += fn(transporte, kk, subject)
            return rows
        vistos += port.discover(subject, search, provider=nome, continue_on_error=(nome=='searxng'))
    leads = U.rank(U.dedupe(vistos), subject)
    # The standard production route explores actual public pages across
    # independent indexed domains, rather than merely listing catalogue hits.
    expansion={'pages':0,'errors':[],'media_leads':0}
    if provedores is None and leads and os.getenv('CORINGA_CI_OFFLINE')!='1':
        from src.v4.paginas_publicas_e410 import expand
        media,expansion=expand(leads,subject,caminho)
        leads=U.rank(U.dedupe(leads+media),subject)
    resumo = U.summary(leads)
    resumo['public_page_expansion']=expansion
    def classe(x):
        h = (x.get('license_hint') or '').lower()
        if not h:
            return 'desconhecida'
        if any(s in h for s in ('-nc', ' nc', 'noncommercial', 'non-commercial', '-nd', ' nd', 'all rights', 'view-only')):
            return 'restrita_referencia'
        if any(s in h for s in ('cc0', 'public domain', 'pdm', 'cc by', 'by-sa', 'by ', 'creativecommons.org/licenses/by', 'publicdomain', 'nasa')):
            return 'aberta_pendente_recibo'
        return 'a_verificar'
    from collections import Counter
    resumo.update(provedores={n: sum(1 for x in leads if x['provider'] == n) for n in prov}, licencas=dict(Counter(classe(x) for x in leads)),
                  consultas=port.calls, consultas_cache=port.hits, erros=port.errors,
                  web_universal={'searxng': 'CONFIGURADO' if os.getenv('CORINGA_SEARXNG_URL') else 'NAO_CONFIGURADO',
                                 'crossref': 'ATIVO', 'nasa_svs': 'ATIVO', 'gdelt': 'ATIVO',
                                 'brave': 'CONFIGURADO' if os.getenv('BRAVE_API_KEY') else 'NAO_CONFIGURADO_SEM_CUSTO_AUTORIZADO',
                                 'youtube': 'CONFIGURADO' if os.getenv('YOUTUBE_API_KEY') else 'NAO_CONFIGURADO_SEM_CUSTO_AUTORIZADO'},
                  assunto=subject, vertical=resumo_vertical(leads))
    return leads, resumo


def descobrir_varios(assuntos, transporte, caminho, *, provedores=None):
    """Several subjects of the same documentary into ONE cached portfolio
    (same file, per-query cache keys); leads deduplicated across subjects."""
    vistos, resumos = [], []
    for a in assuntos:
        leads, r = descobrir(a, transporte, caminho, provedores=provedores)
        vistos += leads
        resumos.append(r)
    leads = U.dedupe(vistos)
    if len(resumos) == 1:
        return leads, resumos[0]
    from collections import Counter
    r = U.summary(leads)
    soma = lambda k: dict(sum((Counter(x.get(k) or {}) for x in resumos), Counter()))
    r.update(provedores=soma('provedores'), licencas=soma('licencas'), consultas=sum(x.get('consultas', 0) for x in resumos),
             consultas_cache=sum(x.get('consultas_cache', 0) for x in resumos), erros=[e for x in resumos for e in x.get('erros') or []],
             web_universal=resumos[0].get('web_universal'), assunto=assuntos)
    return leads, r
