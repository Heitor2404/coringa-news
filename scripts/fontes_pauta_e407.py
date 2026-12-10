"""E407: factual-source preflight of a selected pauta (veracity gate), before
any acquisition. Fetches each declared source ONCE with the engine's own
document collector, checks every curated anchor and lists short sentences
that contain the declared keywords (to curate anchors from the real text).
No media, no AI, no secrets.

python -m scripts.fontes_pauta_e407 <fila.json> <pauta_id> [saida_dir]
"""
import json
import re
import sys
from pathlib import Path

from src.v4 import verificacao_factual_e405 as VF


def main():
    fila, pid = Path(sys.argv[1]), sys.argv[2]
    raiz = Path(sys.argv[3] if len(sys.argv) > 3 else '/tmp/e407-fontes')
    p = next(x for x in json.loads(fila.read_text(encoding='utf-8'))['propostas'] if x['id'] == pid)
    acervo = VF.AcervoDocumental(raiz, obter=VF.obtentor_http(max_bytes=8_000_000, timeout=30))
    urls = list(dict.fromkeys([*(p.get('fontes_factuais') or []), *(p.get('fontes_candidatas') or []),
                               *(f['fonte'] for f in p.get('fatos_ancorados') or [])]))
    chaves = [re.compile(k, re.I) for k in p.get('palavras_chave_fontes') or []]
    out = {'pauta': pid, 'documentos': [], 'fatos': []}
    for u in urls:
        d = acervo.documento(u)
        row = {'url': u, 'estado': d.get('estado'), 'motivo': d.get('motivo'), 'bytes': d.get('bytes')}
        if d.get('estado') == 'OBTIDO':
            frases = [s.strip() for s in VF.sentencas(acervo.texto(d)) if 20 <= len(s.strip()) <= 260]
            row['trechos'] = [s for s in frases if any(k.search(s) for k in chaves)][:14]
        out['documentos'].append(row)
    for f in p.get('fatos_ancorados') or []:
        ev, faltas, _ = VF._avaliar_fonte_curada({'url': f['fonte'], 'ancoras': f['ancoras']}, acervo)
        out['fatos'].append({'texto': f['texto'], 'fonte': f['fonte'], 'confirmado': bool(ev), 'faltas': faltas})
    (raiz / 'fontes-pauta.json').write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding='utf-8')
    for r in out['documentos']:
        print('E407 FONTE ' + json.dumps({k: r[k] for k in ('url', 'estado', 'motivo', 'bytes')}, ensure_ascii=False), flush=True)
        for s in r.get('trechos') or []:
            print('E407 TRECHO ' + r['url'][:60] + ' | ' + s, flush=True)
    for f in out['fatos']:
        print('E407 FATO ' + json.dumps(f, ensure_ascii=False), flush=True)


if __name__ == '__main__':
    main()
