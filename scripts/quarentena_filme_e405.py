"""P20 — private quarantine record of a rendered film that did not pass QA.

The film stays evidence for correction: SHA, reasons, failed scenes and the
reports it was judged by. A quarantined film can never be delivered as an
approved product (``documentario_telegram`` refuses it) and is never published.
"""
from __future__ import annotations
import hashlib
import json
import sys
from pathlib import Path

SCHEMA = 'coringa.film.quarantine.v1'
RELATORIOS = ('qa.json', 'integral.json', 'qa-pixels-finais.json', 'qa-deterministico.json', 'aderencia-cenas.json', 'audio-final.json', 'props.json')


def sha(p: Path) -> str:
    with Path(p).open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def _json(p: Path):
    try:
        return json.loads(p.read_text(encoding='utf8'))
    except (OSError, ValueError):
        return None


def registrar(root: Path) -> dict:
    root = Path(root)
    video = root / 'filme.mp4'
    if not video.is_file() or not video.stat().st_size:
        raise ValueError('E405-QUARENTENA-SEM-FILME')
    reasons, scenes = [], set()
    qa = _json(root / 'qa.json') or {}
    for k in ('adherence_status', 'audio_status', 'pixel_review_status', 'deterministic_status'):
        if qa.get(k) == 'FAIL':
            reasons.append(k.upper() + '_FAIL')
    gate = _json(root / 'integral.json') or {}
    if gate.get('motivo'):
        reasons.append(str(gate['motivo'])[:200])
    pix = _json(root / 'qa-pixels-finais.json') or {}
    if pix.get('status') == 'FAIL':
        reasons.append('PIXEL_REVIEW_FAIL' + (':' + str(pix['reason'])[:80] if pix.get('reason') else ''))
        scenes |= {s['id'] for s in pix.get('scenes', []) if s.get('status') == 'FAIL' and s.get('id')}
    det = _json(root / 'qa-deterministico.json') or {}
    if det.get('status') == 'FAIL':
        reasons.append('DETERMINISTIC_FAIL')
        scenes |= {e['shot'] for e in det.get('errors', []) if e.get('shot')}
    ader = _json(root / 'aderencia-cenas.json') or {}
    for s in ader.get('scenes') or []:
        if any((r or {}).get('status') == 'FAIL' for r in (s.get('rules') or {}).values()):
            scenes.add(s.get('id'))
    if not reasons:
        reasons.append('RENDER_SEM_VERIFICACAO_CONCLUIDA')
    record = {
        'schema': SCHEMA, 'estado': 'QUARENTENA_REPROVADO', 'publish': False, 'delivery_as_approved': False,
        'video_sha256': sha(video), 'bytes': video.stat().st_size, 'motivos': reasons,
        'cenas_afetadas': sorted(x for x in scenes if x),
        'relatorios': {n: sha(root / n) for n in RELATORIOS if (root / n).is_file()},
    }
    (root / 'quarentena.json').write_text(json.dumps(record, ensure_ascii=False, indent=2), encoding='utf8')
    return record


def bloqueia(root: Path, video_sha: str) -> bool:
    q = _json(Path(root) / 'quarentena.json')
    return bool(q and q.get('schema') == SCHEMA and q.get('video_sha256') == video_sha)


if __name__ == '__main__':
    print(json.dumps(registrar(Path(sys.argv[1])), ensure_ascii=False))
