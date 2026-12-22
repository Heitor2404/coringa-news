"""Seleção automática de pautas (E444): só entra pauta com ACERVO comercial suficiente; entre as viáveis, a de maior interesse medido.

python -m scripts.e444_pautas <candidatas.json> <saida.json>
candidatas = [{"comando": "Quero um vídeo sobre X", "consulta_en": "X in English"}]

- viabilidade: acervo do tema no Commons (metadados, sem baixar), contado por arquivos de uso comercial que falam do
  ASSUNTO (`acervo_primeiro_e444.viabilidade`). Uma frase = um arquivo distinto, por isso o portão é contagem.
- interesse: visualizações reais dos artigos da Wikipédia (en + pt, últimos 90 dias; API pública da Wikimedia).
  É sinal de interesse do público, não previsão de audiência; ausência de dado fica como desconhecida, nunca zero.
- pautas já feitas (`benchmarks/e444/pautas_feitas.json`) ficam fora: nada se repete.
"""
import datetime as dt
import json
import sys
import time
from pathlib import Path
from urllib.parse import quote

import requests

S = requests.Session()
S.headers.update({'User-Agent': 'CoringaExplica/QA-Research/1.0 (documentary planning; contact via repository)'})


def _get(url, **p):
    for i in range(4):
        try:
            r = S.get(url, params=p, timeout=30)
            if r.status_code in (429, 503):
                time.sleep(10 * (i + 1)); continue
            if r.status_code == 404:
                return None
            r.raise_for_status()
            return r.json()
        except requests.RequestException:
            time.sleep(5 * (i + 1))
    return None


def artigos(consulta_en):
    d = _get('https://en.wikipedia.org/w/api.php', action='query', list='search', srsearch=consulta_en, srlimit=1, format='json', formatversion=2)
    if not d or not d['query']['search']:
        return {}
    en = d['query']['search'][0]['title']
    ll = _get('https://en.wikipedia.org/w/api.php', action='query', prop='langlinks', titles=en, lllang='pt', format='json', formatversion=2)
    pt = (((ll or {}).get('query') or {}).get('pages') or [{}])[0].get('langlinks') or []
    return {'en': en, **({'pt': pt[0]['title']} if pt else {})}


def visualizacoes(arts, hoje=None):
    hoje = hoje or dt.date.today()
    ini, fim = (hoje - dt.timedelta(days=90)).strftime('%Y%m%d'), (hoje - dt.timedelta(days=1)).strftime('%Y%m%d')
    out = {}
    for lang, t in arts.items():
        d = _get(f'https://wikimedia.org/api/rest_v1/metrics/pageviews/per-article/{lang}.wikipedia/all-access/user/{quote(t.replace(" ", "_"), safe="")}/daily/{ini}/{fim}')
        out[lang] = sum(x['views'] for x in d['items']) if d and d.get('items') else None
    return out


def ordenar(linhas):
    """Portões primeiro (viável, inédita); depois interesse medido; desconhecido vai depois do medido."""
    def k(x):
        v = x['visualizacoes_90d']
        tot = sum(y for y in v.values() if y) if any(y is not None for y in v.values()) else -1
        return (not x['viabilidade']['viavel'], x['ja_feita'], -tot, -x['viabilidade']['videos'])
    return sorted(linhas, key=k)


def avaliar(candidatas, feitas=(), do_tema=None):
    from src.v4 import acervo_primeiro_e444 as A, recuperador_e426 as R
    if do_tema is None:
        from scripts.e426_sonda import do_tema
    out = []
    for c in candidatas:
        al = A.alvo(c['consulta_en'])
        try:
            tema = do_tema([c['consulta_en']], max_arquivos=500)
            via = A.viabilidade(tema['arquivos'], al, R.utilizavel)
        except Exception as e:
            via = {'viavel': False, 'videos': 0, 'erro': type(e).__name__ + ':' + str(e)[:80]}
        arts = artigos(c['consulta_en'])
        linha = {**c, 'artigos': arts, 'visualizacoes_90d': visualizacoes(arts) if arts else {}, 'viabilidade': via, 'ja_feita': c['consulta_en'] in set(feitas)}
        out.append(linha)
        print('E444-PAUTA', json.dumps(linha, ensure_ascii=False)[:500], flush=True)
    return ordenar(out)


if __name__ == '__main__':
    cand = json.loads(Path(sys.argv[1]).read_text())
    f = Path('benchmarks/e444/pautas_feitas.json')
    feitas = json.loads(f.read_text()) if f.is_file() else []
    r = avaliar(cand, feitas)
    Path(sys.argv[2]).parent.mkdir(parents=True, exist_ok=True)
    Path(sys.argv[2]).write_text(json.dumps({'schema': 'coringa.e444.pautas.v1', 'data': dt.date.today().isoformat(), 'ranking': r}, ensure_ascii=False, indent=1))
    print('E444-RANKING', [(x['consulta_en'], x['viabilidade'].get('videos'), x['viabilidade'].get('relevantes'), x['visualizacoes_90d']) for x in r], flush=True)
