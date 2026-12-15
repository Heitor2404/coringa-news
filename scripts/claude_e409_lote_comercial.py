"""E409 (Claude) — lote comercial Tonga/Aral, sem IA, sem voz, sem publicação.

adquirir  : baixa SOMENTE as referências já verificadas por metadados
            (rotas_comerciais_diretas + referencias_comerciais_exatas), guarda
            recibo (página, licença declarada, autor, URL, bytes, SHA-256) e roda
            a pré-triagem local (movimento, cortes, faixas embutidas, capacidade
            vertical). Vídeo Commons acima do teto usa o derivado oficial do
            Commons (registrado como derivado). Nada é cobertura nem aprovação.
descobrir : busca dirigida SÓ das lacunas ainda abertas, em vídeo (Commons,
            NASA, Archive) e estoque livre (Pexels/Pixabay, chaves gratuitas já
            configuradas; grau máximo 'contexto'). Metadados apenas.

python -m scripts.claude_e409_lote_comercial adquirir <saida>
python -m scripts.claude_e409_lote_comercial descobrir <saida>
"""
import hashlib
import json
import os
import sys
import zipfile
from pathlib import Path
from urllib.parse import quote, urlsplit

import requests

UA = {'User-Agent': 'CoringaExplica/4.0 (https://github.com/Heitor2404/coringa-news; documentary media research)'}
HOSTS = {'upload.wikimedia.org', 'commons.wikimedia.org', 'sos.noaa.gov', 'cimss.ssec.wisc.edu', 'nctr.pmel.noaa.gov'}
TETO_ARQUIVO = 130_000_000
TETO_TOTAL = 700_000_000
API = 'https://commons.wikimedia.org/w/api.php'


def referencias():
    rotas = json.loads(Path('benchmarks/e409/rotas_comerciais_diretas_20261214.json').read_text())
    exatas = json.loads(Path('benchmarks/e409/referencias_comerciais_exatas_20261214.json').read_text())
    out, vistos = [], set()
    for caso, c in rotas['cases'].items():
        for d in c.get('direct') or []:
            out.append({'caso': caso, 'tipo': 'direto', 'url': d['url'], 'pagina': d['source'], 'needs': d['needs'], 'natureza': d['type'], 'restricao': d['constraint']})
        for d in c.get('commons') or []:
            out.append({'caso': caso, 'tipo': 'commons', 'arquivo': d['file'], 'needs': d['needs']})
    lote2 = Path('benchmarks/e409/referencias_claude_lote2.json')
    fontes = [exatas] + ([json.loads(lote2.read_text())] if lote2.is_file() else [])
    for caso, c in [(k, v) for f in fontes for k, v in f['cases'].items()]:
        for d in c.get('refs') or []:
            out.append({'caso': caso, 'tipo': 'commons', 'arquivo': d['file'], 'needs': d['needs'], 'motivo': d.get('reason')})
    res = []
    for r in out:
        k = r.get('url') or r.get('arquivo')
        if k in vistos:
            continue
        vistos.add(k)
        res.append(r)
    return res


def commons_info(s, arquivo):
    r = s.get(API, params={'action': 'query', 'format': 'json', 'titles': arquivo, 'prop': 'imageinfo|videoinfo',
                           'iiprop': 'url|size|mime|extmetadata', 'viprop': 'derivatives', 'iiextmetadatafilter': 'LicenseShortName|Artist|DateTimeOriginal'},
              headers=UA, timeout=30)
    page = next(iter(r.json()['query']['pages'].values()))
    ii = (page.get('imageinfo') or [{}])[0]
    vi = (page.get('videoinfo') or [{}])[0]
    meta = ii.get('extmetadata') or {}
    return {'url': ii.get('url'), 'pagina': ii.get('descriptionurl'), 'bytes_declarados': ii.get('size'), 'mime': ii.get('mime'),
            'w': ii.get('width'), 'h': ii.get('height'), 'licenca': (meta.get('LicenseShortName') or {}).get('value'),
            'autor': ((meta.get('Artist') or {}).get('value') or '')[:200], 'derivados': vi.get('derivatives') or []}


def baixar(s, url, destino, teto):
    if urlsplit(url).hostname not in HOSTS:
        raise ValueError('HOST_NAO_PERMITIDO')
    h = hashlib.sha256()
    n = 0
    with s.get(url, headers=UA, stream=True, timeout=(15, 60)) as r:
        r.raise_for_status()
        with open(destino, 'wb') as f:
            for ch in r.iter_content(1 << 20):
                n += len(ch)
                if n > teto:
                    raise ValueError('TETO_ARQUIVO')
                h.update(ch)
                f.write(ch)
    return n, h.hexdigest()


def adquirir(saida: Path):
    so_novos = os.getenv('CORINGA_E409_SO_LOTE2') == '1'
    from src.v4.pretriagem_local_e409 import analisar
    saida.mkdir(parents=True, exist_ok=True)
    midia = saida / 'midia'
    midia.mkdir(exist_ok=True)
    s = requests.Session()
    total, recibos = 0, []
    ja = set()
    if so_novos:
        for f in ('benchmarks/e409/rotas_comerciais_diretas_20261214.json', 'benchmarks/e409/referencias_comerciais_exatas_20261214.json'):
            d = json.loads(Path(f).read_text())
            for c in d['cases'].values():
                ja |= {x.get('url') or x.get('file') for x in (c.get('direct') or []) + (c.get('commons') or []) + (c.get('refs') or [])}
    for k, ref in enumerate(referencias()):
        if (ref.get('url') or ref.get('arquivo')) in ja:
            continue
        rec = {**ref, 'publicar': False, 'cobertura': False, 'direitos': 'PENDENTE_AUDITORIA_INDIVIDUAL'}
        try:
            if ref['tipo'] == 'commons':
                info = commons_info(s, ref['arquivo'])
                rec.update({x: info[x] for x in ('pagina', 'licenca', 'autor', 'mime', 'bytes_declarados', 'w', 'h')})
                url = info['url']
                if (info['bytes_declarados'] or 0) > TETO_ARQUIVO and info['derivados']:
                    # largest official Commons transcode under the cap (recorded)
                    ders = sorted([d for d in info['derivados'] if d.get('src')], key=lambda d: -(d.get('height') or 0))
                    pick = next((d for d in ders if (d.get('height') or 0) <= 1080), ders[-1])
                    url = pick['src']
                    rec['derivado_commons'] = {'altura': pick.get('height'), 'tipo': pick.get('type'), 'original_bytes': info['bytes_declarados']}
                rec['url'] = url
            ext = Path(urlsplit(rec['url']).path).suffix.lower() or '.bin'
            nome = f"{k:02d}-{ref['caso'][:5]}{ext}"
            dest = midia / nome
            n, sha = baixar(s, rec['url'], dest, min(TETO_ARQUIVO, TETO_TOTAL - total))
            total += n
            rec.update(arquivo_local=nome, bytes=n, sha256=sha)
            rec['pretriagem'] = analisar(dest, folha=saida / (nome + '.folha.jpg'))
            print('E409 ADQUIRIDO', json.dumps({x: rec.get(x) for x in ('caso', 'needs', 'arquivo', 'url', 'bytes', 'licenca')}, ensure_ascii=False)[:300], flush=True)
            p = rec['pretriagem']
            print('   pretriagem', json.dumps({x: p.get(x) for x in ('w', 'h', 'duracao_s', 'vertical', 'faixas_embutidas', 'movimento_medio', 'fracao_estatica', 'n_cortes', 'segundos_com_movimento')}), flush=True)
        except Exception as exc:
            rec['erro'] = type(exc).__name__ + ':' + str(exc)[:160]
            print('E409 FALHA', rec.get('arquivo') or rec.get('url'), rec['erro'], flush=True)
        recibos.append(rec)
    resumo = {'schema': 'coringa.e409.acervo_comercial_privado.v1', 'publicar': False, 'cobertura': False, 'ia': False, 'voz': False,
              'bytes_total': total, 'itens': recibos}
    (saida / 'recibos.json').write_text(json.dumps(resumo, ensure_ascii=False, indent=1))
    with zipfile.ZipFile(saida / 'acervo-comercial-e409.zip', 'w', zipfile.ZIP_STORED) as z:
        for f in sorted(saida.rglob('*')):
            if f.is_file() and f.suffix != '.zip':
                z.write(f, str(f.relative_to(saida)))
    print('E409 LOTE bytes', total, 'itens', len(recibos), 'falhas', sum(1 for r in recibos if r.get('erro')), flush=True)


LACUNAS = {
    'hunga_tonga_2022': [('n9_1', 'Tonga tsunami 2022'), ('n10_2', 'Tonga tsunami Japan 2022'), ('n10_2', 'tsunami Peru 2022 Tonga'),
                         ('n2_2', 'Hunga Tonga Hunga Haapai island'), ('n8_2', 'Tonga eruption barograph pressure'), ('n4_1', 'Tonga eruption lightning')],
    'mar_de_aral': [('n1_1', 'Aral Sea ship'), ('n1_1', 'Moynaq'), ('n1_1', 'abandoned ship desert'), ('n4_2', 'cotton field Uzbekistan'),
                    ('n4_2', 'cotton harvest'), ('n9_2', 'Kokaral dam'), ('n11_1', 'Aral Sea fishing'), ('n3_2', 'Amu Darya river')],
}


def descobrir(saida: Path):
    saida.mkdir(parents=True, exist_ok=True)
    from src.v4.aquisicao_documental import Transporte
    from src.v4 import descoberta_universal_rotas_e407 as DU
    from src.v4 import fontes_contextuais_e359 as S
    os.environ.setdefault('CORINGA_STOCK_CACHE_DB', str(saida / 'cache-stock.sqlite3'))
    t = Transporte(max_http=300, max_bytes=80_000_000, max_wait=15, max_elapsed=900)
    out = {}
    for caso, itens in LACUNAS.items():
        for need, q in itens:
            row = {'need': need, 'consulta': q, 'commons_nasa_archive': [], 'estoque': []}
            try:
                leads, res = DU.descobrir(q, t, saida / f'pf-{caso}-{abs(hash(q))}.json', provedores={k: DU.PROVEDORES[k] for k in ('commons', 'nasa', 'archive')})
                vids = [x for x in leads if x['kind'] in ('video', 'animation')]
                for x in vids[:12]:
                    wh = DU.DIMENSOES.get(x['id'])
                    row['commons_nasa_archive'].append({'titulo': x['title'][:90], 'pagina': x['page'], 'licenca': x.get('license_hint'),
                                                        'dimensoes': list(wh) if wh else None, 'capacidade': DU.capacidade_vertical(x['kind'], *(wh or (None, None)))})
            except Exception as exc:
                row['erro_catalogo'] = type(exc).__name__
            for nome, fn in (('pexels', S.pexels), ('pixabay', S.pixabay)):
                if not os.getenv(nome.upper() + '_API_KEY'):
                    continue
                try:
                    r = fn(q)
                    for c in (r.get('candidates') or [])[:6]:
                        v = c.get('variant') or {}
                        row['estoque'].append({'provedor': nome, 'titulo': str(c.get('title'))[:90], 'pagina': c.get('page'), 'w': v.get('w'), 'h': v.get('h'),
                                               'duracao': c.get('duration'), 'grau_maximo': 'contexto'})
                except Exception as exc:
                    row['erro_' + nome] = type(exc).__name__
            out.setdefault(caso, []).append(row)
            print(f"E409 LACUNA {caso} {need} '{q}': catalogo={len(row['commons_nasa_archive'])} estoque={len(row['estoque'])}", flush=True)
            for x in row['commons_nasa_archive'][:8]:
                print(f"    {x['capacidade']:11} {x['dimensoes']} {x['licenca']} | {x['titulo']} | {x['pagina']}", flush=True)
            for x in row['estoque'][:6]:
                print(f"    estoque {x['provedor']} {x['w']}x{x['h']} {x['duracao']}s | {x['titulo']} | {x['pagina']}", flush=True)
    (saida / 'lacunas.json').write_text(json.dumps({'publicar': False, 'cobertura': False, 'casos': out}, ensure_ascii=False, indent=1))


if __name__ == '__main__':
    cmd, dest = sys.argv[1], Path(sys.argv[2])
    {'adquirir': adquirir, 'descobrir': descobrir}[cmd](dest)
