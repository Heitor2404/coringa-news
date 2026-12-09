"""E407 — free stock libraries (Pexels, Pixabay) as a canonical TRUE-CONTEXT route.

Discovery, reference and authorized use stay separate:
- discovery: the providers' official search APIs (free keys already configured:
  PEXELS_API_KEY, PIXABAY_API_KEY), 24 h metadata cache as their terms require
  (``cache_stock_e365``), declared-synthetic/CGI items filtered;
- use: the platform licence (Pexels License / Pixabay Content License) allows
  commercial use and modification without attribution; we still keep the
  author/page receipt and credit it. Restrictions recorded with every item:
  no resale of unaltered copies, no implied endorsement, identifiable people,
  brands and artworks need human review (``restricoes``);
- evidence: a stock clip is NEVER proof of a specific event, place or action
  (``grau_maximo='contexto'``): it can only show the real subject as context,
  after the same SHA/window-bound vision review as any other source.
No new paid service. Bytes come only from the providers' own media hosts.
"""
from __future__ import annotations

import os
import re
from pathlib import Path
from urllib.parse import urlsplit

LICENCAS = {'pexels': ('Pexels License', 'https://www.pexels.com/license/'),
            'pixabay': ('Pixabay Content License', 'https://pixabay.com/service/license-summary/')}
HOSTS_MIDIA = {'pexels': {'videos.pexels.com'}, 'pixabay': {'cdn.pixabay.com'}}
HOSTS_PAGINA = {'pexels': {'www.pexels.com', 'pexels.com'}, 'pixabay': {'pixabay.com', 'www.pixabay.com'}}
RESTRICOES = ('PLATAFORMA: proibida revenda/redistribuicao da copia inalterada; sem endosso implicito; '
              'pessoas identificaveis, marcas e obras de arte exigem revisao humana antes de publicar')


def ativo() -> bool:
    return os.getenv('CORINGA_E407_STOCK') == '1'


def _cache_padrao():
    # The provider metadata cache is ephemeral (24 h) and never holds media or keys.
    os.environ.setdefault('CORINGA_STOCK_CACHE_DB', str(Path(os.getenv('CORINGA_E407_STOCK_CACHE_DIR', 'stage_documental')) / 'cache-stock-e407.sqlite3'))


def documental(c: dict) -> dict | None:
    """Stock lead (fontes_contextuais_e359 format) -> documentary candidate
    accepted by ``acervo_v4._candidato_documental``. Never a coverage credit."""
    prov = c.get('provider')
    if prov not in LICENCAS or not isinstance(c.get('id'), str) or not re.fullmatch(r'[0-9]+', c['id']):
        return None
    page = c.get('page')
    if not isinstance(page, str) or urlsplit(page).hostname not in HOSTS_PAGINA[prov]:
        return None
    variantes = [{'url': v['url'], 'width': v['w'], 'height': v['h'], 'size': v.get('size')}
                 for v in (c.get('variants') or []) if urlsplit(str(v.get('url'))).hostname in HOSTS_MIDIA[prov]]
    if not variantes or not str(c.get('author') or '').strip():
        return None
    best = variantes[0]
    lic, url_lic = LICENCAS[prov]
    nome = 'Pexels' if prov == 'pexels' else 'Pixabay'
    title = ' '.join(str(c.get('title') or '').split())[:240]
    return {'url': best['url'], 'pagina': page, 'source_id': prov + '-' + c['id'], 'titulo': title, 'descricao': title,
            'credito': f"{c['author'].strip()} · {nome}", 'licenca': lic, 'licenca_url': url_lic, 'restricoes': RESTRICOES,
            'w': best['width'], 'h': best['height'], 'tamanho_original': best.get('size'), 'variantes': variantes[1:],
            'grau_maximo': 'contexto',
            **({'miniatura': c['preview']} if urlsplit(str(c.get('preview'))).hostname in ('images.pexels.com', 'cdn.pixabay.com') else {}),
            'recibo_stock': {'provedor': prov, 'id': c['id'], 'pagina': page, 'autor': c['author'].strip(), 'licenca': lic,
                             'licenca_url': url_lic, 'hosts_midia': sorted(HOSTS_MIDIA[prov]), 'restricoes': RESTRICOES,
                             'direitos': 'PENDENTE_AUDITORIA_INDIVIDUAL', 'prova_factual': False, 'publicar': False}}


def rota(prov: str):
    """Search route for acervo_v4.fontes_documentais('video', expandir=True)."""
    from src.v4 import fontes_contextuais_e359 as S
    fn = S.pexels if prov == 'pexels' else S.pixabay

    def buscar(q):
        _cache_padrao()
        r = fn(q)
        if r.get('status') not in ('LEADS', 'EMPTY'):
            raise RuntimeError('E407-STOCK-' + str(r.get('status')))
        return [x for x in (documental(c) for c in r.get('candidates') or []) if x]
    return buscar


def rotas(tipo: str):
    if tipo != 'video' or not ativo():
        return []
    return [(p + '_video', rota(p)) for p in ('pexels', 'pixabay') if os.getenv(p.upper() + '_API_KEY')]


def escolhas(c: dict):
    """(variants, allowed hosts) for the acquisition sampler; identity checked."""
    rec = c.get('recibo_stock') or {}
    prov = rec.get('provedor')
    if prov not in LICENCAS or c.get('fonte') != prov + '_video' or c.get('pagina') != rec.get('pagina') \
            or c.get('source_id') != prov + '-' + str(rec.get('id')) or c.get('licenca') != LICENCAS[prov][0]:
        raise ValueError('E407-STOCK-IDENTIDADE')
    v = [{'url': c['url'], 'width': c.get('largura_declarada'), 'height': c.get('altura_declarada'), 'size': c.get('tamanho_declarado')}] + list(c.get('variantes') or [])
    if any(urlsplit(str(x.get('url'))).hostname not in HOSTS_MIDIA[prov] for x in v):
        raise ValueError('E407-STOCK-HOST')
    return v, set(HOSTS_MIDIA[prov])


def recibo_valido(c: dict) -> bool:
    try:
        escolhas(c)
    except (ValueError, TypeError, KeyError):
        return False
    rec = c['recibo_stock']
    return bool(rec.get('autor')) and rec.get('prova_factual') is False and c.get('credito') == f"{rec['autor']} · {'Pexels' if rec['provedor'] == 'pexels' else 'Pixabay'}"
