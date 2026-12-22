"""E449: sparse, source-time-bound cues for a verified native temporal map.

A source timestamp is an editorial time-label reveal, not the onset of a
physical event. Never sonify guessed speed, rain magnitude, or fire spread.
The existing E444 voice-protected mix remains the only final audio writer.
"""
from __future__ import annotations

import math
import subprocess
from datetime import datetime, timezone
from pathlib import Path

FPS = 30
MIN_LOCAL_FRAME = 12
TAIL_FRAMES = 15
MIN_GAP_FRAMES = 26


def _visible_time(time, timestamp):
    """Match the renderer's clock precision, not hidden source seconds."""
    dt = datetime.fromtimestamp(timestamp(time), timezone.utc)
    return dt.strftime('%d/%m/%Y  ·  %H:%M UTC' if 'T' in time else '%d/%m/%Y')


def source_cues(src, timeline, render):
    """Pure schedule from verified source, timeline and renderer profile.

    One measured-time reveal on the first useful visible clock change;
    source-backed markers only when the actual renderer reports a visible
    revelation. Opening/static labels aren't events and there are no
    guessed motion, physical change, or camera-generated sounds.
    """
    from scripts import geo_temporal_e448 as geo
    frames = timeline['frames']
    n = timeline['duration_s'] * FPS
    if (timeline['fps'] != FPS or render.get('frames') != n or
            render.get('fps') != FPS or not frames):
        raise ValueError('E449_SOUND_TIMELINE_CLOCK')
    marker_cues = []
    # The marker visibility helper is meaningful only for the E449 profile:
    # existing E448 videos remain valid, but never receive guessed sounds for
    # a marker that might have been clipped by the old camera.
    if render.get('profile') == getattr(geo, 'PROFILE_E449', 'E449_CINEMATIC_V1'):
        seen = set()
        for marker in geo.visible_marker_events(src, timeline, profile=render['profile']):
            frame = marker['first_frame']
            label = marker['marker_label']
            if type(frame) is not int or not 0 <= frame < n:
                raise ValueError('E449_SOUND_MARKER_CLOCK')
            f = frames[geo.choose(timeline, frame)]
            if marker['source_time'] != f['time'] or not any(
                m['label'] == label and geo.timestamp(m['start_at']) <= geo.timestamp(f['time'])
                for m in src.get('markers', [])
            ):
                raise ValueError('E449_SOUND_MARKER_SOURCE')
            if label in seen:
                continue
            seen.add(label)
            if MIN_LOCAL_FRAME <= frame <= n - TAIL_FRAMES:
                marker_cues.append({
                    'kind': 'marker', 'basis': 'SOURCE_MARKER_VISIBLE',
                    'local_frame': frame, 'source_time': f['time'],
                    'source_sample_sha256': f['sha256'], 'marker_label': label,
                })
    previous = _visible_time(frames[0]['time'], geo.timestamp)
    time_cues = []
    for f in frames[1:]:
        current = _visible_time(f['time'], geo.timestamp)
        frame = f['first_frame']
        if (current != previous and MIN_LOCAL_FRAME <= frame <= n - TAIL_FRAMES
                and all(abs(frame - m['local_frame']) >= MIN_GAP_FRAMES for m in marker_cues)):
            time_cues.append({
                'kind': 'time', 'basis': 'SOURCE_CLOCK_LABEL_CHANGE',
                'local_frame': frame, 'source_time': f['time'],
                'source_sample_sha256': f['sha256'],
            })
            break  # not a click for every sample
        previous = current
    return sorted([*time_cues, *marker_cues], key=lambda cue: (cue['local_frame'], cue['kind']))


def bound_cues(shot):
    """Reverify admission and exact bytes; caller must not trust props alone.

    Clock frame uses the same positive Math.round as FilmeEditorial's
    Sequence.from; local frame is always from the rendered map's own timeline.
    """
    from scripts import geo_temporal_e448 as geo
    from src.v4.formatos import geo_temporal_intake_e448 as intake
    if not intake.is_shot(shot):
        return []
    try:
        intake.verify_shot(shot)
    except (RuntimeError, subprocess.SubprocessError) as exc:
        raise ValueError('E449_SOUND_GEO_TEMPORAL_VERIFY') from exc
    envelope = shot['animation_review']['geo_temporal_envelope']
    # Rehash after verifier. Any changed/missing provenance is a hard failure,
    # not an invitation to synthesize a generic cue.
    path = intake._checked(Path('stage_documental'), {
        'path': str(Path(*Path(envelope['proof']).parts[1:])),
        'sha256': envelope['proof_sha256'],
    })
    proof = geo.read(path)
    root = path.parent
    src = geo.read(geo.bound(root, proof['source']))
    tl = geo.read(geo.bound(root, proof['timeline']))
    render = geo.read(geo.bound(root, proof['render']))
    output = proof['output']
    geo.bound(root, output)
    if (output['sha256'] != shot['animation_proof']['sha256']
            or output['fps'] != FPS or abs((shot['end'] - shot['start']) * FPS - output['frames']) > 1e-5):
        raise ValueError('E449_SOUND_GEO_BINDING')
    start_frame = math.floor(shot['start'] * FPS + .5)
    return [
        {**cue, 'frame': start_frame + cue['local_frame'],
         'timeline_sha256': proof['timeline']['sha256'],
         'render_sha256': proof['render']['sha256'],
         'output_sha256': output['sha256'], 'package_proof_sha256': envelope['proof_sha256']}
        for cue in source_cues(src, tl, render)
    ]
