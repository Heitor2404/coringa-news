"""E444: free, deterministic, conservative sound design for the real documentary master.

The visuals are the authority, not keywords in the script. Only accepted, timed
visual events can emit a sound. Existing aligned narration is never overwritten.
An optional sound track is mixed and remuxed without re-encoding the video,
then the existing E405 audio and E428 narration gates check the actual AAC.
If the mix cannot preserve the voice, revert to the original rendered master.
All recipes are original procedural audio: no downloads, music or licenses.
"""
from __future__ import annotations

import hashlib
import json
import math
from pathlib import Path
import re
import subprocess
import tempfile
import wave

import numpy as np

RATE = 48000
FPS = 30
SCHEMA = 'coringa.sound-design.e444.v1'
# These names refer to events, not subjects or imagined occurrences.
RECIPES = {
    'circle': ('identify', .24),
    'ellipse': ('identify', .24),
    'marker': ('identify', .24),
    'pin': ('identify', .24),
    'object': ('identify', .24),
    'arrow': ('route', .36),
    'pointer': ('route', .36),
    'dotted_line': ('route', .36),
    'route': ('route', .36),
    'outline': ('reveal', .32),
    'contour': ('reveal', .32),
    'distance': ('measure', .30),
    'speed': ('measure', .30),
    'height': ('measure', .30),
    'time': ('measure', .30),
    'quantity': ('measure', .30),
    'measurement': ('measure', .30),
    'number': ('measure', .30),
    'alert': ('alert', .28),
    'prohibition': ('alert', .28),
    'photo_link': ('identify', .24),
    'photo_connector': ('identify', .24),
    'glow': ('reveal', .32),
    'tracked_text': ('reveal', .32),
    'tracked_label': ('reveal', .32),
    'label': ('identify', .24),
    'zoom_in': ('rise', .45),
    'zoom_out': ('fall', .45),
    'perspective': ('rise', .45),
    'transition': ('fall', .45),
    'reveal': ('reveal', .32),
}
HEX = re.compile(r'^[a-f0-9]{64}$')


def digest(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def write(path, obj):
    path = Path(path)
    pending = path.with_suffix(path.suffix + '.tmp')
    pending.write_text(json.dumps(obj, ensure_ascii=False, indent=2), encoding='utf8')
    pending.replace(path)


def read(path):
    return json.loads(Path(path).read_text(encoding='utf8'))


def finite(x):
    return type(x) in (float, int) and math.isfinite(x)


def bound(shot, item):
    sha = item.get('sha256')
    asset = shot.get('asset')
    return (isinstance(sha, str) and bool(HEX.fullmatch(sha)) and
            isinstance(asset, str) and Path(asset).stem == sha and
            item.get('asset', asset) == asset and item.get('publish') is False)


def matched_anchor(shot, item, captions):
    anchor = item.get('anchor') or {}
    at = anchor.get('at')
    if anchor.get('publish') is not False or not finite(at) or not isinstance(anchor.get('word'), str):
        return False
    when = shot['start'] + at
    return 0 <= at < shot['end'] - shot['start'] and any(
        finite(g.get('start')) and finite(g.get('end')) and g['start'] <= when + 1/FPS + .001 and
        g['end'] > when and any(w.get('w') == anchor['word'] for w in g.get('words', []))
        for g in captions)


def visual_events(props, *, rendered_charts=()):
    """Return deterministic event schedule from actual canonical post-voice props.

    A word match alone cannot create a cue. The existing renderer's exact
    proof/asset, time window and measured-word anchor are prerequisites.
    """
    if (props.get('private_review_only') is not True or props.get('preview') is not True or
        props.get('documentary_contract_version') != 'coringa.aderencia.e405.v1' or
        props.get('documentary_caption_origin') != 'PALAVRAS_MEDIDAS' or
        not props.get('scene_narration_asset')):
        raise ValueError('E444_SOUND_SCOPE')
    total = props.get('duracao')
    if not finite(total) or not 0 < total <= 600:
        raise ValueError('E444_SOUND_DURATION')
    captions = props.get('documentary_captions') or []
    events = []
    rejected = []

    def add(shot, kind, at, source, proof, *, item=None, require_bound=True,
            absolute_frame=None, temporal_event=None):
        if kind not in RECIPES or not finite(at) or not 0 <= at < shot['end'] - shot['start']:
            rejected.append({'shot': shot['id'], 'source': source, 'reason': 'INVALID_VISUAL_CUE'})
            return
        if item is not None and (not matched_anchor(shot, item, captions) or
                                  (require_bound and not bound(shot, item))):
            rejected.append({'shot': shot['id'], 'source': source, 'reason': 'UNBOUND_VISUAL_CUE'})
            return
        # Visual onset rounded up to the first rendered frame, never guessed from speech.
        frame = (math.ceil((shot['start'] + at) * FPS - 1e-7)
                 if absolute_frame is None else absolute_frame)
        if frame >= round(shot['end'] * FPS) or frame >= round(total * FPS):
            return
        event = dict(shot=shot['id'], kind=kind, recipe=RECIPES[kind][0],
                     frame=frame, t=frame/FPS, source=source,
                     proof_sha256=hashlib.sha256(json.dumps(proof, sort_keys=True, ensure_ascii=False).encode()).hexdigest())
        if temporal_event is not None:
            event['temporal_event'] = temporal_event
        events.append(event)

    for shot in props.get('shots', []):
        if not (finite(shot.get('start')) and finite(shot.get('end')) and
                0 <= shot['start'] < shot['end'] <= total + .001 and isinstance(shot.get('id'), str)):
            raise ValueError('E444_SOUND_SHOT_CLOCK')
        # Native temporal maps contain their own clock and source markers.
        # They intentionally reject generic overlays; use only the verified
        # baked visual schedule, never words or an inferred physical event.
        from src.v4.formatos.geo_temporal_intake_e448 import is_shot as geo_temporal_shot
        if geo_temporal_shot(shot):
            from scripts.geo_temporal_sound_e449 import bound_cues
            for cue in bound_cues(shot):
                add(shot, cue['kind'], cue['local_frame']/FPS, 'geo_temporal_source',
                    cue, absolute_frame=cue['frame'], temporal_event=cue)
            continue
        focus = shot.get('documentary_observed_focus')
        if isinstance(focus, dict) and focus.get('schema') == 'coringa.focus.observed.private.v1':
            at = (focus.get('window') or {}).get('from')
            if finite(at):
                add(shot, 'arrow', at + 1/FPS, 'observed_focus', focus, item=focus)
        for focus in [shot.get('documentary_explanatory_focus'), *(shot.get('documentary_additional_foci') or [])]:
            if not isinstance(focus, dict) or focus.get('schema') != 'coringa.focus.postvoice.private.v1':
                continue
            a = focus.get('start_frame')
            if finite(a):
                # The existing SVG opacity becomes >.03 at the second eased frame.
                add(shot, focus.get('mark'), (a + 2)/FPS, 'explanatory_focus', focus, item=focus)
        supplement = shot.get('documentary_motion_supplement')
        if isinstance(supplement, dict) and supplement.get('schema') == 'coringa.motion.supplement.private.v1':
            at = (supplement.get('window') or {}).get('from')
            if finite(at) and not (supplement.get('claim') or {}).get('fixture') and any(
                    r.get('shot') == shot['id'] and finite(r.get('at')) and r['at'] >= at and
                    finite(r.get('opacity')) and r['opacity'] > 0 for r in rendered_charts):
                add(shot, 'quantity', at + 1/FPS, 'motion_supplement', supplement, item=supplement)
        # Original resolved chart does not have an asset of its own. Require its
        # actual renderer probe bound to this shot and exact documented claim.
        chart, anchor = shot.get('documentary_chart_trial'), shot.get('documentary_chart_anchor')
        if isinstance(chart, dict) and not chart.get('fixture') and isinstance(anchor, dict):
            at = anchor.get('at')
            if finite(at):
                rows = [r['at'] for r in rendered_charts if r.get('shot') == shot['id'] and
                        r.get('claim') == chart and finite(r.get('at')) and
                        finite(r.get('opacity')) and r['opacity'] > 0]
                if rows:
                    add(shot, 'quantity', min(rows), 'rendered_chart', {'claim': chart, 'anchor': anchor},
                        item={'anchor': anchor}, require_bound=False)
        # Universal visual signal contract: opt in only to cues the renderer
        # was given, with exact reviewed media and measured timing.
        signals = shot.get('documentary_signals_e444')
        if isinstance(signals, dict) and signals.get('publish') is False:
            from src.v4.formatos.sinalizacao_e444 import valid_receipt
            if not valid_receipt(shot,signals,props):
                rejected.append({'shot':shot['id'],'source':'universal_signal','reason':'INVALID_SIGNAL_RECEIPT'})
                continue
            for cue in signals.get('cues', []):
                if not isinstance(cue, dict):
                    continue
                it = {**signals, **cue}
                at = (cue.get('window') or {}).get('from')
                if finite(at):
                    add(shot, cue.get('kind'), at + 1/FPS, 'universal_signal', cue, item=it)

    # Respect conversational rhythm: do not turn every marker into a jingle.
    priority = {'alert': 0, 'measure': 1, 'identify': 2, 'route': 3, 'reveal': 4, 'rise': 5, 'fall': 5}
    selected = []
    limit = max(1, int(total / 2.5))
    for event in sorted(events, key=lambda e: (e['frame'], priority[e['recipe']])):
        if selected and event['frame']-selected[-1]['frame'] < int(.85*FPS):
            rejected.append(dict(shot=event['shot'], source=event['source'], reason='DENSITY_GUARD'))
            continue
        if len(selected) >= limit:
            rejected.append(dict(shot=event['shot'], source=event['source'], reason='EPISODE_DENSITY_GUARD'))
            continue
        selected.append(event)
    return selected, rejected


def synthesize(recipe, length, seed=0):
    """Tiny original timbres, no oscillator discontinuities or abrupt cuts."""
    n = max(2, round(length*RATE))
    t = np.arange(n, dtype=np.float64)/RATE
    u = t/length
    bell = lambda f: np.sin(2*np.pi*f*t) + .20*np.sin(2*np.pi*1.52*f*t)
    rng = np.random.default_rng(seed)
    if recipe == 'identify':
        z = bell(620) * np.exp(-22*t)
    elif recipe == 'measure':
        z = sum((bell(f)*np.exp(-24*np.maximum(0,t-a))*(t>=a)
                * np.minimum(1,np.maximum(0,(t-a)/.004))) for f,a in ((460,0),(710,.075)))
    elif recipe == 'alert':
        z = (.7*np.sin(2*np.pi*240*t)+.3*np.sin(2*np.pi*365*t))*np.exp(-11*t)
        z *= .7+.3*np.cos(2*np.pi*7*t)
    elif recipe == 'reveal':
        z = (bell(430)*.6 + bell(640)*.2) * np.exp(-9*t)
    else:
        # Band-shaped noise paired with a quiet chirp. No phase jump, no bass blast.
        white = rng.normal(0, 1, n)
        noise = np.convolve(white, np.ones(18)/18, mode='same')
        noise -= np.convolve(noise, np.ones(44)/44, mode='same')
        f0, f1 = (300,760) if recipe in ('rise','route') else (760,300)
        phase = 2*np.pi*(f0*t + (f1-f0)/(2*length)*t*t)
        z = (.8*noise + .12*np.sin(phase)) * np.sin(np.pi*np.minimum(u,1))**2
    envelope = np.minimum(1,t/.012) * np.maximum(0,np.minimum(1,(length-t)/.045))
    z = z*envelope
    z[0] = z[-1] = 0.0
    peak = np.max(np.abs(z))
    return (z/max(peak,1e-8)).astype(np.float32)


def mix_samples(voice, events, attenuation=1.0):
    """Bound the contribution in each cue by its measured local speech RMS,
    absolute peak and existing sample headroom. Voice samples are untouched.
    """
    voice = np.asarray(voice, dtype=np.float32)
    if voice.ndim != 1 or not np.isfinite(voice).all() or not 0 < attenuation <= 1:
        raise ValueError('E444_SOUND_PCM')
    fx = np.zeros_like(voice)
    receipts = []
    for event in events:
        at = int(round(event['frame'] * RATE/FPS))
        if at < 0 or at >= len(voice): 
            continue
        length = min(RECIPES[event['kind']][1], (len(voice)-at)/RATE)
        if length < .06:
            continue
        seed = int(event['proof_sha256'][:8], 16)
        z = synthesize(event['recipe'], length, seed)
        z = z[:len(voice)-at]
        v = voice[at:at+len(z)]
        rms = float(np.sqrt(np.mean(v*v)))
        local_peak = float(np.max(np.abs(v)))
        # -22 dB RMS vs active voice; in pauses max absolute transient .018.
        # Leave enough headroom for AAC true-peak reconstruction.
        requested = min(.034, (.018 if rms < .009 else rms*.079/max(float(np.sqrt(np.mean(z*z))),1e-8)))
        headroom = max(0,.86-local_peak)
        gain = min(requested, headroom)*attenuation
        fx[at:at+len(z)] += z*gain
        receipts.append({**event, 'sample': at, 'duration_s': len(z)/RATE,
                         'peak': round(float(np.max(np.abs(z*gain))),6),
                         'voice_rms': round(rms,6), 'effect_rms': round(float(np.sqrt(np.mean((z*gain)**2))),6)})
    return voice + fx, receipts


def pcm(path):
    raw = subprocess.check_output(['ffmpeg','-v','error','-xerror','-i',str(path),'-map','0:a:0',
        '-ac','1','-ar',str(RATE),'-f','f32le','-'], timeout=120)
    return np.frombuffer(raw, dtype='<f4')


def write_wav(path, samples):
    if not np.isfinite(samples).all() or np.max(np.abs(samples)) > 1:
        raise ValueError('E444_SOUND_CLIPPING')
    with wave.open(str(path), 'wb') as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(RATE)
        w.writeframes(np.round(samples*32767).astype('<i2').tobytes())


def video_digest(path):
    return subprocess.check_output(['ffmpeg','-v','error','-xerror','-i',str(path),'-map','0:v:0',
        '-c','copy','-f','hash','-hash','sha256','-'],timeout=120).decode().strip()


def remux(source, wav, target):
    subprocess.run(['ffmpeg','-v','error','-xerror','-y','-i',str(source),'-i',str(wav),
                    '-map','0:v:0','-map','1:a:0','-c:v','copy','-c:a','aac','-b:a','192k',
                    '-ar',str(RATE),'-movflags','+faststart',str(target)],check=True,timeout=240)


def apply(root):
    from scripts.audio_integral_e405 import errors as audio_errors
    from src.fiscal import medir_audio
    from scripts.sincronia_final_e428 import verify
    root = Path(root)
    props = read(root/'props.json')
    video = root/'filme.mp4'
    wav = root/'narracao48k.wav'
    narration = read(root/'narracao.json')
    original_sha = digest(video)
    narration_sha = digest(wav)
    if narration.get('publish') is not False or narration.get('audio_sha256') != narration_sha:
        raise ValueError('E444_SOUND_NARRATION_BINDING')
    if props.get('scene_narration_asset') != 'e202/'+narration_sha+'.wav':
        raise ValueError('E444_SOUND_PROPS_BINDING')
    charts = read(root/'chart-probe.json') if (root/'chart-probe.json').is_file() else []
    events, rejected = visual_events(props, rendered_charts=charts)
    receipt = dict(schema=SCHEMA,publish=False,status='NO_JUSTIFIED_EVENTS',
        video_sha256=original_sha, source_video_sha256=original_sha,
        narration_sha256=narration_sha, props_sha256=digest(root/'props.json'),
        original_procedural_sfx=True, financial_cost_brl=0,
        requested_events=events, rejected_events=rejected, mixed_events=[], attempts=[])
    if events:
        voice = pcm(wav)
        if abs(len(voice)/RATE-props['duracao']) > 1/FPS+.001:
            raise ValueError('E444_SOUND_NARRATION_DURATION')
        exact_video = video_digest(video)
        with tempfile.TemporaryDirectory(prefix='sound-e444-',dir=root) as td:
            td = Path(td)
            receipt['status'] = 'FALLBACK_NARRATION_ONLY'
            for attenuation in (1.0,.5):
                try:
                    mixed, details = mix_samples(voice,events,attenuation)
                    if not any(d['peak'] > .0001 for d in details):
                        raise ValueError('E444_SOUND_INSUFFICIENT_HEADROOM')
                    dst, mw = td/'candidate.mp4', td/'mixed.wav'
                    write_wav(mw,mixed)
                    remux(video,mw,dst)
                    if video_digest(dst) != exact_video:
                        raise ValueError('E444_SOUND_VIDEO_CHANGED')
                    # Measure the exact encoded AAC packets without decoding
                    # unchanged Full HD video a second time. The canonical
                    # E405 final gate still decodes/measures the complete MP4.
                    aac = td/'candidate.m4a'
                    subprocess.run(['ffmpeg','-v','error','-xerror','-y','-i',str(dst),
                          '-map','0:a:0','-c:a','copy',str(aac)],check=True,timeout=120)
                    audio = medir_audio(aac)
                    errors = audio_errors(audio)
                    if errors:
                        raise ValueError('E444_SOUND_AUDIO_GATE:'+','.join(errors))
                    sync = verify(wav,dst)
                    receipt['attempts'].append(dict(attenuation=attenuation,audio=audio,sync=sync))
                    receipt.update(status='MIXED_MEASURED_PASS', mixed_events=details,
                                   video_sha256=digest(dst), video_packet_digest=exact_video)
                    dst.replace(video)
                    break
                except (OSError,ValueError,subprocess.SubprocessError) as exc:
                    receipt['attempts'].append(dict(attenuation=attenuation,error=str(exc)[:180]))
    write(root/'sound-design-e444.json',receipt)
    return receipt


if __name__ == '__main__':
    import sys
    print(json.dumps(apply(sys.argv[1]),ensure_ascii=False))
