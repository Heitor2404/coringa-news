"""P26/R10: semantic repetition between visual resources.

Two different files can carry the same information (a Commons photo and its
resized copy; a crop of the same frame; two clips whose windows show the same
moment). The SHA/page rules of the bridge do not see that. This module gives
each candidate a *signature* (perceptual hashes + ORB keypoints of the shown
pixels, sampled over the selected window for video) plus its informational
content (observed referents and actions) and decides whether two candidates
REPEAT information. It is consumed by the global planner as an exclusivity
conflict, not as a report.

Rules (deliberately conservative):
  * same bytes (SHA) and not a video  -> repetition;
  * same original video, different windows -> never decided here by pixels
    alone: windows with distinct observed actions are legitimate (the bridge
    keeps its own action-receipt rule); equivalent windows with the same
    action are repetition;
  * different files, visually the same picture (resize: dHash distance; crop:
    ORB homography inliers) -> repetition unless the reviewed information
    differs (distinct referents or distinct observed actions);
  * merely *similar* pictures (close hashes but no geometric match) are not
    repetition.
"""
from __future__ import annotations

import hashlib
import json
import subprocess
from functools import lru_cache
from pathlib import Path

import numpy as np

DHASH_IGUAL = 6        # bits of 64: same picture after resize / re-encode
DHASH_SEMELHANTE = 20  # similar picture (not enough alone)
ORB_INLIERS = 30       # geometric match (crop / scale) of the same picture
ORB_RAZAO = 0.35


def _dhash(gray: np.ndarray) -> int:
    import cv2
    s = cv2.resize(gray, (9, 8), interpolation=cv2.INTER_AREA)
    bits = (s[:, 1:] > s[:, :-1]).flatten()
    return int(''.join('1' if b else '0' for b in bits), 2)


def hamming(a: int, b: int) -> int:
    return bin(int(a) ^ int(b)).count('1')


def _cinza_arquivo(path: Path) -> np.ndarray:
    from PIL import Image
    with Image.open(path) as im:
        im = im.convert('L')
        im.thumbnail((640, 640))
        return np.asarray(im, dtype=np.uint8)


def _quadros_video(path: Path, inicio: float, dur: float, n: int = 3) -> list[np.ndarray]:
    out = []
    for k in range(n):
        t = max(0.0, inicio + dur * (k + 0.5) / n)
        r = subprocess.run(['ffmpeg', '-v', 'error', '-ss', f'{t:.3f}', '-i', str(path), '-frames:v', '1',
                            '-vf', 'scale=320:-2,format=gray', '-f', 'rawvideo', '-'], capture_output=True)
        if r.returncode != 0 or not r.stdout:
            continue
        probe = subprocess.run(['ffprobe', '-v', 'error', '-select_streams', 'v:0', '-show_entries', 'stream=width,height',
                                '-of', 'json', str(path)], capture_output=True, text=True)
        s = json.loads(probe.stdout)['streams'][0]
        h = round(320 * s['height'] / s['width'] / 2) * 2
        a = np.frombuffer(r.stdout, dtype=np.uint8)
        if a.size == 320 * h:
            out.append(a.reshape(h, 320))
    return out


@lru_cache(maxsize=512)
def _assinatura_cache(path: str, sha: str, inicio: float, dur: float, video: bool) -> tuple:
    p = Path(path)
    quadros = _quadros_video(p, inicio, dur) if video else [_cinza_arquivo(p)]
    return tuple(_dhash(q) for q in quadros), sha


def assinatura(candidato: dict, janela: dict | None = None) -> dict | None:
    """Signature of what a candidate shows (None when bytes are unavailable)."""
    a = candidato.get('aquisicao') or {}
    src = candidato.get('local_source')
    if not src or not Path(src).is_file():
        return None
    video = candidato.get('tipo') == 'video'
    w = janela or candidato.get('selecao_janela') or {}
    ini = float(w.get('source_in_seconds') or 0) if video else 0.0
    dur = float(w.get('duracao_s') or 3.0) if video else 0.0
    try:
        hashes, _ = _assinatura_cache(str(Path(src).resolve()), a.get('sha256') or '', round(ini, 3), round(dur, 3), video)
    except (OSError, ValueError, KeyError, IndexError):
        return None
    d = candidato.get('decisao') or {}
    rev = candidato.get('revisao') or {}
    return {'sha256': a.get('sha256'), 'tipo': candidato.get('tipo'), 'arquivo': str(src), 'janela': (ini, ini + dur) if video else None,
            'dhash': list(hashes),
            'referentes': sorted(set(d.get('referentes') or rev.get('referentes') or candidato.get('referentes') or [])),
            'acoes': sorted(set(d.get('acoes_observadas') or rev.get('acoes_observadas') or candidato.get('acoes_observadas') or []))}


@lru_cache(maxsize=256)
def _orb_match(a: str, b: str) -> tuple[int, float]:
    """(homography inliers, inlier ratio) between two image files."""
    import cv2
    ga, gb = _cinza_arquivo(Path(a)), _cinza_arquivo(Path(b))
    orb = cv2.ORB_create(1500)
    ka, da = orb.detectAndCompute(ga, None)
    kb, db = orb.detectAndCompute(gb, None)
    if da is None or db is None or len(ka) < 8 or len(kb) < 8:
        return 0, 0.0
    m = cv2.BFMatcher(cv2.NORM_HAMMING).knnMatch(da, db, k=2)
    good = [x[0] for x in m if len(x) == 2 and x[0].distance < 0.75 * x[1].distance]
    if len(good) < 8:
        return 0, 0.0
    pa = np.float32([ka[g.queryIdx].pt for g in good])
    pb = np.float32([kb[g.trainIdx].pt for g in good])
    H, mask = cv2.findHomography(pa, pb, cv2.RANSAC, 4.0)
    if H is None or mask is None:
        return 0, 0.0
    inl = int(mask.sum())
    return inl, inl / max(1, min(len(ka), len(kb)))


def _mesma_imagem(x: dict, y: dict) -> tuple[bool, str]:
    d = min(hamming(a, b) for a in x['dhash'] for b in y['dhash'])
    if d <= DHASH_IGUAL:
        return True, f'DHASH_{d}'
    if x['tipo'] != 'video' and y['tipo'] != 'video':
        inl, raz = _orb_match(x['arquivo'], y['arquivo'])
        if inl >= ORB_INLIERS and raz >= ORB_RAZAO:
            return True, f'ORB_{inl}_{raz:.2f}'
    return False, f'DHASH_{d}'


def _janelas_equivalentes(x: dict, y: dict) -> bool:
    if len(x['dhash']) != len(y['dhash']) or not x['dhash']:
        return False
    return all(hamming(a, b) <= DHASH_IGUAL for a, b in zip(x['dhash'], y['dhash']))


def ganho_informativo(x: dict, y: dict) -> bool:
    """True when the second shows information the first does not (reviewed metadata)."""
    rx, ry, ax, ay = set(x['referentes']), set(y['referentes']), set(x['acoes']), set(y['acoes'])
    return bool((ry - rx) or (rx - ry) or (ay - ax) or (ax - ay)) if (rx or ry or ax or ay) else False


def comparar(x: dict | None, y: dict | None) -> dict:
    """{'repeticao': bool, 'motivo': str}. Missing signatures never invent a conflict."""
    if not x or not y:
        return {'repeticao': False, 'motivo': 'SEM_ASSINATURA'}
    if x['sha256'] and x['sha256'] == y['sha256']:
        if x['tipo'] == 'video' and y['tipo'] == 'video':
            if _janelas_equivalentes(x, y) and not ganho_informativo(x, y):
                return {'repeticao': True, 'motivo': 'MESMO_VIDEO_JANELAS_EQUIVALENTES'}
            return {'repeticao': False, 'motivo': 'MESMO_VIDEO_JANELAS_DISTINTAS'}
        return {'repeticao': True, 'motivo': 'MESMO_SHA'}
    if x['tipo'] == 'video' and y['tipo'] == 'video':
        if _janelas_equivalentes(x, y) and not ganho_informativo(x, y):
            return {'repeticao': True, 'motivo': 'VIDEOS_DIFERENTES_JANELAS_EQUIVALENTES'}
        return {'repeticao': False, 'motivo': 'VIDEOS_DISTINTOS'}
    if x['tipo'] == 'video' or y['tipo'] == 'video':
        return {'repeticao': False, 'motivo': 'MODALIDADES_DISTINTAS'}
    igual, prova = _mesma_imagem(x, y)
    if igual and not ganho_informativo(x, y):
        return {'repeticao': True, 'motivo': 'MESMA_FOTOGRAFIA_' + prova}
    return {'repeticao': False, 'motivo': ('MESMA_IMAGEM_COM_GANHO_INFORMATIVO_' if igual else 'IMAGENS_DISTINTAS_') + prova}


def chave(sig: dict | None) -> str | None:
    if not sig:
        return None
    return hashlib.sha256(json.dumps([sig['sha256'], sig['janela'], sig['dhash']], default=str).encode()).hexdigest()[:16]
