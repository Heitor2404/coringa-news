"""E409 (Claude) — interesse público VERIFICÁVEL por pauta: pageviews da Wikipedia.

YouTube/TikTok bloqueiam a coleta (demanda Shorts fica 'desconhecida'). A API
pública de métricas da Wikimedia (sem chave, sem custo) dá um sinal auditável
de quanto as pessoas procuram o assunto, e se há picos (assunto que "explode"):

* ``media_mensal``: média dos últimos 12 meses completos (en + pt somados);
* ``pico_relativo``: maior mês / mediana (> 3 = assunto com surtos de atenção);
* nível: forte (>= 120 mil/mês), parcial (>= 30 mil), baixo, desconhecida.

Não é demanda de Shorts nem previsão de views: é ``interesse`` (campo separado
de ``demanda``), usado só como critério de desempate e de triagem em volume.
"""
from __future__ import annotations

import statistics
from datetime import date
from urllib.parse import quote

API = 'https://wikimedia.org/api/rest_v1/metrics/pageviews/per-article/{p}/all-access/user/{a}/monthly/{i}/{f}'
NIVEIS = ((120_000, 'forte'), (30_000, 'parcial'))


def janela(hoje=None):
    hoje = hoje or date.today()
    f = date(hoje.year, hoje.month, 1)
    i = date(f.year - 1, f.month, 1)
    return i.strftime('%Y%m0100'), f.strftime('%Y%m0100')


def nivel(media):
    if media is None:
        return 'desconhecida'
    return next((n for lim, n in NIVEIS if media >= lim), 'baixo')


def resumir(series):
    """series: {projeto/artigo: [views mensais]} -> resumo (sem rede)."""
    meses = [v for v in series.values() if v]
    if not meses:
        return {'interesse': 'desconhecida', 'media_mensal': None, 'pico_relativo': None, 'artigos': list(series)}
    n = max(len(v) for v in meses)
    total = [sum(v[k] for v in meses if k < len(v)) for k in range(n)]
    media = sum(total) / len(total)
    med = statistics.median(total) or 1
    return {'interesse': nivel(media), 'media_mensal': round(media), 'pico_relativo': round(max(total) / med, 2),
            'artigos': list(series), 'fonte': 'Wikimedia REST pageviews (user, all-access)', 'nao_e_demanda_shorts': True}


def coletar(artigos, get):
    """artigos: ['en:Aral Sea', 'pt:Mar de Aral']; get(url)-> dict JSON (injected)."""
    i, f = janela()
    series = {}
    for a in artigos or []:
        proj, _, titulo = a.partition(':')
        url = API.format(p=f'{proj}.wikipedia', a=quote(titulo.replace(' ', '_'), safe=''), i=i, f=f)
        try:
            d = get(url) or {}
            series[a] = [x['views'] for x in d.get('items') or [] if isinstance(x.get('views'), int)]
        except Exception:
            series[a] = []  # unknown, never zero
    return resumir(series)
