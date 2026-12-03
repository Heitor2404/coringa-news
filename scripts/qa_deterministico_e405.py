"""P19 — deterministic inspection of EVERY decoded frame of the final film.

The assisted pixel review samples three fixed frames per scene (15/50/85 %).
It cannot see a black gap between samples, a frozen video, a missing cut or a
duration mismatch. This pass decodes the whole film locally (FFmpeg, small
grayscale frames, no AI, no network) and checks:

  * black frames  — no visible content at all (max luma < 24), >= 3 frames
  * frozen video  — identical decoded frames inside a *video* shot >= 1.5 s
  * duration      — decoded frame count vs. props duration
  * cuts          — activity peak near each planned boundary (warning only)

It also records, per shot, the most and least active moments so later
semantic review can target informative instants. Bound to the film SHA and
props SHA; never an approval.
"""
from __future__ import annotations
import hashlib
import json
import subprocess
import sys
from pathlib import Path

import numpy as np

SCHEMA = 'coringa.final.deterministic_review.v1'
W, H, FPS = 54, 96, 30
PRETO_MAX_LUMA = 24
PRETO_MIN_QUADROS = 3
CONGELADO_DIFF = 0.05
CONGELADO_MIN_S = 1.5


def sha(p) -> str:
    with Path(p).open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def decodificar(video: Path) -> np.ndarray:
    raw = subprocess.check_output(['ffmpeg', '-v', 'error', '-i', str(video), '-vf', f'fps={FPS},scale={W}:{H}:flags=area,format=gray',
                                   '-f', 'rawvideo', 'pipe:1'], timeout=600)
    n = len(raw) // (W * H)
    return np.frombuffer(raw[:n * W * H], dtype=np.uint8).reshape(n, H, W)


def _corridas(mask: np.ndarray):
    out, start = [], None
    for k, v in enumerate(list(mask) + [False]):
        if v and start is None:
            start = k
        elif not v and start is not None:
            out.append((start, k)); start = None
    return out


def analisar(frames: np.ndarray, props: dict) -> dict:
    n = len(frames)
    f = frames.astype(np.int16)
    maxl = frames.reshape(n, -1).max(axis=1)
    diff = np.concatenate([[255.0], np.abs(f[1:] - f[:-1]).reshape(n - 1, -1).mean(axis=1)]) if n > 1 else np.array([255.0])
    errors, warnings, shots = [], [], []
    for a, b in _corridas(maxl < PRETO_MAX_LUMA):
        if b - a >= PRETO_MIN_QUADROS:
            errors.append({'rule': 'QUADROS_PRETOS', 'start_s': round(a / FPS, 3), 'end_s': round(b / FPS, 3), 'shot': _shot_at(props, a)})
    expected = round(float(props.get('duracao', 0)) * FPS)
    if expected and abs(n - expected) > 1:
        errors.append({'rule': 'DURACAO_DIVERGENTE', 'decoded_frames': n, 'expected_frames': expected})
    med = float(np.median(diff[1:])) if n > 2 else 0.0
    for s in props.get('shots', []):
        a, b = int(round(s['start'] * FPS)), min(n, int(round(s['end'] * FPS)))
        if b <= a:
            continue
        seg = diff[a + 1:b] if b - a > 1 else np.array([])
        if s.get('type') == 'video' and len(seg):
            for x, y in _corridas(seg <= CONGELADO_DIFF):
                if (y - x) / FPS >= CONGELADO_MIN_S:
                    errors.append({'rule': 'VIDEO_CONGELADO', 'shot': s['id'], 'start_s': round((a + 1 + x) / FPS, 3), 'end_s': round((a + 1 + y) / FPS, 3)})
        if a > 0:
            w = diff[max(1, a - 3):min(n, a + 4)]
            if len(w) and float(w.max()) <= max(2.0, 2 * med):
                warnings.append({'rule': 'CORTE_NAO_DETECTADO', 'shot': s['id'], 'at_s': round(a / FPS, 3), 'peak': round(float(w.max()), 3)})
        if len(seg):
            peak, low = int(seg.argmax()), int(seg.argmin())
            shots.append({'id': s['id'], 'kind': s.get('type'), 'momento_mais_ativo_s': round((a + 1 + peak) / FPS, 3),
                          'momento_menos_ativo_s': round((a + 1 + low) / FPS, 3), 'atividade_media': round(float(seg.mean()), 3)})
    return {'schema': SCHEMA, 'publish': False, 'method': 'DETERMINISTIC_ALL_DECODED_FRAMES', 'ai_used': False,
            'decoded_frames': n, 'fps': FPS, 'errors': errors, 'warnings': warnings, 'shots': shots,
            'status': 'FAIL' if errors else 'PASS', 'human_approval': 'PENDING'}


def _shot_at(props, frame):
    t = frame / FPS
    return next((s['id'] for s in props.get('shots', []) if s['start'] <= t < s['end']), None)


def main():
    root = Path(sys.argv[1])
    video, props_p = root / 'filme.mp4', root / 'props.json'
    props = json.loads(props_p.read_text())
    try:
        r = analisar(decodificar(video), props)
    except Exception as exc:  # a failed inspection can never pass
        r = {'schema': SCHEMA, 'publish': False, 'status': 'FAIL', 'errors': [{'rule': 'INSPECAO_FALHOU', 'reason': type(exc).__name__}], 'human_approval': 'PENDING'}
    r.update(video_sha256=sha(video), props_sha256=sha(props_p))
    out = root / 'qa-deterministico.json'
    out.write_text(json.dumps(r, ensure_ascii=False, indent=2))
    qa_p = root / 'qa.json'
    if qa_p.is_file():
        qa = json.loads(qa_p.read_text())
        qa.update(deterministic_status=r['status'], deterministic_sha256=sha(out))
        qa_p.write_text(json.dumps(qa, indent=2))
    print('E405 deterministic review', r['status'], len(r.get('errors', [])), 'errors', flush=True)
    if r['status'] != 'PASS':
        raise SystemExit('E405: inspeção determinística reprovada; entrega bloqueada')


if __name__ == '__main__':
    main()
