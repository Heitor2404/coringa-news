"""Compare rendered AAC with the aligned narration, including the stream clock."""
import json
import math
from pathlib import Path
import subprocess
import numpy as np

RATE = 8000
FRAME = 1 / 30


def decode(path):
    raw = subprocess.check_output([
        'ffmpeg', '-v', 'error', '-xerror', '-i', str(path), '-map', '0:a:0',
        '-ac', '1', '-ar', str(RATE), '-f', 'f32le', '-'
    ], timeout=120)
    return np.frombuffer(raw, dtype='<f4')


def compare(reference, actual, start=0.0):
    if not math.isfinite(start) or abs(start) > FRAME:
        raise ValueError('E428_AUDIO_CLOCK')
    if not np.isfinite(reference).all() or not np.isfinite(actual).all():
        raise ValueError('E428_PCM')
    if abs(len(reference) - len(actual)) > RATE * (FRAME + 1024 / 48000):
        raise ValueError('E428_AUDIO_LENGTH')
    # Cross-correlate every active second, including the last partial window.
    radius = RATE // 8
    padded = np.pad(actual, (radius, radius + RATE))
    rows = []
    for i in range(0, len(reference), RATE):
        x = reference[i:i + RATE]
        if len(x) < RATE // 4:
            i = max(0, len(reference) - RATE)
            x = reference[i:]
        energy = float(x @ x)
        if energy < 1e-6 * len(x):
            continue
        y = padded[i:i + len(x) + radius * 2]
        scores = np.correlate(y, x, 'valid')
        j = int(scores.argmax())
        z = y[j:j + len(x)]
        corr = float(scores[j]) / math.sqrt(max(energy * float(z @ z), 1e-20))
        lag = (j - radius) / RATE + start
        if corr < .85 or abs(lag) > FRAME:
            raise ValueError(f'E428_AUDIO_MISMATCH at {i/RATE:.2f}s corr={corr:.3f} lag={lag:.5f}')
        rows.append((corr, abs(lag)))
    if not rows:
        raise ValueError('E428_NO_SPEECH')
    return dict(active_windows=len(rows), min_correlation=min(x for x,_ in rows),
                max_offset_ms=max(y for _,y in rows)*1000)


def verify(master, video):
    probe = subprocess.check_output([
        'ffprobe','-v','error','-select_streams','a','-show_entries',
        'stream=start_time,sample_rate,duration','-of','json',str(video)
    ],timeout=30)
    stream, = json.loads(probe)['streams']
    if int(stream['sample_rate']) != 48000:
        raise ValueError('E428_RATE')
    duration = float(stream['duration'])
    if not math.isfinite(duration) or duration < 60:
        raise ValueError('E428_SHORT_AUDIO')
    return compare(decode(master), decode(video), float(stream['start_time']))


def inspect(root):
    from scripts.media_contract_e418 import digest
    root = Path(root)
    video = root/'filme.mp4'
    wav = root/'narracao48k.wav'
    narration = json.loads((root/'narracao.json').read_text())
    if narration['audio_sha256'] != digest(wav) or narration['publish'] is not False:
        raise ValueError('E428_MASTER_BINDING')
    return dict(verify(wav, video), publish=False, status='PASS',
                video_sha256=digest(video), audio_sha256=narration['audio_sha256'],
                narration_sha256=digest(root/'narracao.json'))
