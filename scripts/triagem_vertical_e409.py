"""E409 (Claude): per-sentence VERTICAL triage before any acquisition.

Metadata only (no media bytes, no AI, no voice, no secrets). For every proven
gap (unit without admissible picture in the local lab) it lists catalogue
leads able to fill the 9:16 frame (native portrait or tall enough for a sharp
cover window), so a later, separately authorized acquisition downloads and
reviews only those instead of a broad search. Leads are never coverage.

python -m scripts.triagem_vertical_e409 [pedido.json] [saida.json]
"""
import json
import sys
from pathlib import Path

from src.v4.aquisicao_documental import Transporte
from src.v4 import descoberta_universal_rotas_e407 as DU


def main():
    pedido = Path(sys.argv[1] if len(sys.argv) > 1 else 'benchmarks/e409/triagem_vertical.json')
    saida = Path(sys.argv[2] if len(sys.argv) > 2 else '/tmp/e409-vertical/triagem.json')
    req = json.loads(pedido.read_text(encoding='utf-8'))
    if req.get('publicar') is not False:
        raise SystemExit('E409-TRIAGEM-ESCOPO')
    t = Transporte(max_http=400, max_bytes=80_000_000, max_wait=15, max_elapsed=900)
    cache = saida.parent / 'portfolios'
    cache.mkdir(parents=True, exist_ok=True)
    out = {'schema': 'coringa.e409.triagem_vertical.resultado.v1', 'publicar': False, 'coverage_credit': False, 'pautas': {}}
    for pauta, itens in req['pedidos'].items():
        rows = []
        for it in itens:
            vistos, cont = {}, {}
            for q in it['consultas_en']:
                try:
                    leads, res = DU.descobrir(q, t, cache / f"{pauta}-{abs(hash(q))}.json")
                except Exception as exc:
                    rows.append({'unidade': it['unidade'], 'consulta': q, 'erro': type(exc).__name__});continue
                for k, v in ((res.get('vertical') or {}).get('contagem') or {}).items():
                    cont[k] = cont.get(k, 0) + v
                for c in (res.get('vertical') or {}).get('candidatos') or []:
                    vistos.setdefault(c['pagina'], {**c, 'consulta': q})
            rows.append({'unidade': it['unidade'], 'necessidades': it['necessidades'], 'contagem': cont,
                         'candidatos': sorted(vistos.values(), key=lambda c: (c['capacidade'] != 'capaz', c['tipo'] != 'video'))[:15]})
            print(f"E409 VERTICAL {pauta} {it['unidade']} contagem={json.dumps(cont)} candidatos={len(vistos)}", flush=True)
            for c in rows[-1]['candidatos']:
                print(f"   {c['capacidade']:7} {c['tipo']:5} {c['dimensoes']} {c['licenca']} | {c['titulo']} | {c['pagina']}", flush=True)
        out['pautas'][pauta] = rows
    saida.parent.mkdir(parents=True, exist_ok=True)
    saida.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding='utf-8')


if __name__ == '__main__':
    main()
