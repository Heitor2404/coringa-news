"""E409 (Claude): factual preflight of EVERY curated anchor of a draft brief,
before registration, acquisition, voice or render. One fetch per document
(engine's own collector); no media, no AI, no secrets. A missing anchor shows
which sentence must be re-anchored or rewritten BEFORE spending anything.

python -m scripts.preflight_ancoras_brief_e409 <brief.json> [saida_dir]
"""
import json
import sys
from pathlib import Path

from src.v4 import verificacao_factual_e405 as VF


def main():
    brief = json.loads(Path(sys.argv[1]).read_text(encoding='utf-8'))
    if brief.get('publicar') is not False:
        raise SystemExit('E409-BRIEF-ESCOPO')
    raiz = Path(sys.argv[2] if len(sys.argv) > 2 else '/tmp/e409-ancoras')
    acervo = VF.AcervoDocumental(raiz, obter=VF.obtentor_http(max_bytes=8_000_000, timeout=30))
    caso = brief['caso']
    rows = []
    for f in caso['fatos']:
        for fo in (f.get('curadoria_documental') or {}).get('fontes') or []:
            ev, faltas, _ = VF._avaliar_fonte_curada({'url': fo['url'], 'ancoras': fo['ancoras']}, acervo)
            rows.append({'fato': f['id'], 'url': fo['url'], 'confirmado': bool(ev), 'faltas': faltas})
            print(f"E409 ANCORA {caso['id']} {f['id']} {'OK ' if ev else 'FALTA'} {fo['url'][:70]} {json.dumps(faltas, ensure_ascii=False)[:200]}", flush=True)
    fatos = {r['fato'] for r in rows}
    ok = {x for x in fatos if all(r['confirmado'] for r in rows if r['fato'] == x)}
    print(f"E409 ANCORAS {caso['id']}: fatos confirmados {len(ok)}/{len(fatos)}; pendentes {sorted(fatos - ok)}", flush=True)
    raiz.mkdir(parents=True, exist_ok=True)
    (raiz / f"ancoras-{caso['id']}.json").write_text(json.dumps({'caso': caso['id'], 'publicar': False, 'linhas': rows}, ensure_ascii=False, indent=1))


if __name__ == '__main__':
    main()
