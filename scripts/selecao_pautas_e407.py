"""E407: commercial topic selection before acquisition (metadata only: no media
bytes, no AI, no voice, no render, no secrets). Reads the editorial queue,
runs the cached universal discovery per proposal and prints the ordered queue.

python -m scripts.selecao_pautas_e407 [fila.json] [saida.json]
"""
import json
import sys
from pathlib import Path

from src.v4.aquisicao_documental import Transporte
from src.v4 import selecao_pautas_e407 as SP


def main():
    fila = Path(sys.argv[1] if len(sys.argv) > 1 else 'benchmarks/e407/fila_pautas.json')
    saida = Path(sys.argv[2] if len(sys.argv) > 2 else '/tmp/e407-selecao/selecao.json')
    props = json.loads(fila.read_text(encoding='utf-8'))['propostas']
    # E409 (Claude): one HTTP budget PER proposal. A single shared budget
    # starved the last proposals (run 49435407553: six new pautas reported 0
    # leads/unknown only because earlier ones spent the 300 requests).
    rows = []
    for p in props:
        t = Transporte(max_http=220, max_bytes=60_000_000, max_wait=15, max_elapsed=300)
        rows += SP.selecionar([p], t, saida.parent / 'portfolios')['fila']
    fila = SP.ordenar(rows)
    out = {'schema': SP.SCHEMA, 'publicar': False, 'fila': fila,
           'escolhida': next((r['id'] for r in fila if r['apto_preflight'] and r['papel'] == 'comercial'), None)}
    saida.parent.mkdir(parents=True, exist_ok=True)
    saida.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding='utf-8')
    print('E407 SELECAO ' + json.dumps(out, ensure_ascii=False), flush=True)
    for r in out['fila']:
        print(f"E407 PAUTA {r['id']} apto={r['apto_preflight']} demanda={r['demanda']} gancho={r['gancho']} "
              f"visual={r['visual']} fontes={r['fontes']} portas={r['portas_reprovadas']} "
              f"interesse={r.get('interesse')} {json.dumps({k: (r.get('interesse_detalhe') or {}).get(k) for k in ('media_mensal', 'pico_relativo')})}", flush=True)
        # E409 (Claude): per-beat leads and how many can fill the 9:16 frame
        for b in (r.get('beats_detalhe') or {}).get('detalhe') or []:
            print(f"   beat {b['id']} {b['papel']} rotas={b['rotas']} leads={b.get('leads_triagem')} verticais={b.get('leads_verticais')}", flush=True)
            for c in (r.get('candidatos_verticais_por_beat') or {}).get(b['id'], [])[:6]:
                print(f"      {c['capacidade']:7} {c['tipo']:5} {c['dimensoes']} {c['licenca']} | {c['titulo']} | {c['pagina']}", flush=True)


if __name__ == '__main__':
    main()
