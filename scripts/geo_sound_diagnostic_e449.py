"""Private source-map + procedural SFX diagnostic. No narration or film approval.

Concatenate the exact silent source videos without video re-encoding.
Compare every decoded output frame to originals and verify AAC cue clock,
waveform correlation and silence outside the documented sound windows.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

import numpy as np

from scripts import geo_temporal_e448 as G
from scripts import geo_temporal_sound_e449 as T
from scripts import sound_design_e444 as S

SCHEMA = 'coringa.geo.temporal.sound.diagnostic.e449.v1'
REF = 'refs/heads/chatgpt-e414-integracao-20261217'


def _frame_hashes(video):
    raw = subprocess.check_output([
        'ffmpeg','-v','error','-xerror','-threads','4','-i',str(video),
        '-map','0:v:0','-an','-pix_fmt','yuv420p','-fps_mode','passthrough',
        '-f','framehash','-hash','sha256','-'
    ], timeout=160).decode()
    return [s.rsplit(',',1)[-1].strip() for s in raw.splitlines()
            if s.strip() and not s.startswith('#')]


def _sources(roots):
    rows, events, videos, total_frames = [], [], [], 0
    for k, root in enumerate(roots):
        root = Path(root)
        p = G.read(root/'proof.json')
        if G.verify_package(root,p) is not True:
            raise ValueError('E449_SOUND_DIAGNOSTIC_SOURCE')
        src = G.read(G.bound(root,p['source']))
        tl = G.read(G.bound(root,p['timeline']))
        r = G.read(G.bound(root,p['render']))
        output = G.bound(root,p['output'])
        if r.get('profile') != G.PROFILE_E449 or p['human_approval'] != 'PENDING':
            raise ValueError('E449_SOUND_DIAGNOSTIC_PROFILE')
        hashes = _frame_hashes(output)
        frames = p['output']['frames']
        if len(hashes) != frames:
            raise ValueError('E449_SOUND_DIAGNOSTIC_FRAMES')
        proof_sha = G.sha(root/'proof.json')
        row = dict(id=src['id'],start_frame=total_frames,frames=frames,
                   output_sha256=p['output']['sha256'],proof_sha256=proof_sha,
                   source_sha256=p['source']['sha256'],timeline_sha256=p['timeline']['sha256'],
                   render_sha256=p['render']['sha256'],
                   decoded_frames_sha256=hashlib.sha256(G.raw(hashes)).hexdigest())
        rows.append(row)
        for c in T.source_cues(src,tl,r):
            frame = total_frames + c['local_frame']
            cue = {**c, 'frame':frame,'timeline_sha256':row['timeline_sha256'],
                   'render_sha256':row['render_sha256'],'output_sha256':row['output_sha256'],
                   'package_proof_sha256':proof_sha}
            events.append(dict(shot=src['id'],kind=c['kind'],recipe=S.RECIPES[c['kind']][0],
                               frame=frame,t=frame/30,source='geo_temporal_source',
                               proof_sha256=hashlib.sha256(json.dumps(cue,sort_keys=True,ensure_ascii=False).encode()).hexdigest(),
                               temporal_event=cue))
        total_frames += frames
        videos.append((output,hashes))
    if len(rows) != 2 or rows[0]['id']==rows[1]['id'] or not events:
        raise ValueError('E449_SOUND_DIAGNOSTIC_TWO_SOURCES')
    # Same density guard as E444; no sound collisions across concat boundary.
    chosen=[]
    for c in sorted(events,key=lambda e:e['frame']):
        if not chosen or c['frame']-chosen[-1]['frame'] >= int(.85*S.FPS):
            chosen.append(c)
    return rows,chosen,videos,total_frames


def _encoded_video(output, videos, count):
    from scripts.media_contract_e418 import verify
    verify(output,count,strict_sar=False,audio='require')
    returned = _frame_hashes(output)
    expected = [h for _, hashes in videos for h in hashes]
    if returned != expected:
        raise ValueError('E449_SOUND_DIAGNOSTIC_VISUAL_CHANGED')
    return hashlib.sha256(G.raw(returned)).hexdigest()


def _measure_audio(video, expected, details):
    actual = S.pcm(video)
    if abs(len(actual)-len(expected))>S.RATE/S.FPS+1:
        raise ValueError('E449_SOUND_DIAGNOSTIC_AUDIO_DURATION')
    max_shift = S.RATE//S.FPS
    n=min(len(actual),len(expected));active=np.zeros(n,dtype=bool)
    check=[]
    for d in details:
        start=d['sample'];length=round(d['duration_s']*S.RATE)
        cue=expected[start:start+length].astype(np.float64)
        a=max(0,start-max_shift);b=min(n,start+length+max_shift)
        signal=actual[a:b].astype(np.float64)
        if len(signal)<len(cue) or not np.any(cue):
            raise ValueError('E449_SOUND_DIAGNOSTIC_AUDIO_MISSING')
        energy=np.concatenate(([0.],np.cumsum(signal*signal)))
        seg_energy=energy[length:]-energy[:-length]
        # FFT of the convolution with the reversed cue avoids thousands of
        # BLAS dot-product thread launches on typical shared CI CPUs.
        fft_len = 1 << (len(signal)+length-2).bit_length()
        cross = np.fft.irfft(np.fft.rfft(signal,fft_len)*np.fft.rfft(cue[::-1],fft_len),fft_len)
        corr=cross[length-1:len(signal)]/np.sqrt(np.maximum(1e-24,seg_energy*np.sum(cue*cue)))
        j=int(np.argmax(corr));offset=a+j-start;score=float(corr[j])
        # Check timing AND direct correlation at exact expected sample; a
        # periodic oscillator cannot mask a displaced envelope via phase.
        zero=start-a
        direct=float(corr[zero]) if 0<=zero<len(corr) else 0.
        if abs(offset)>max_shift or score<.85 or direct<.75:
            raise ValueError(f'E449_SOUND_DIAGNOSTIC_AUDIO_SYNC:{offset}:{score:.4f}:{direct:.4f}')
        active[max(0,start-2*max_shift):min(n,start+length+2*max_shift)]=True
        check.append(dict(frame=d['frame'],sample=start,max_offset_ms=round(offset*1000/S.RATE,4),
                          correlation=round(score,6),exact_sample_correlation=round(direct,6)))
    quiet=float(np.max(np.abs(actual[:n][~active]))) if np.any(~active) else 0.
    peak=float(np.max(np.abs(actual)))
    if quiet>.0015 or peak>.034001:
        raise ValueError(f'E449_SOUND_DIAGNOSTIC_AUDIO_LEVEL:{quiet:.6f}:{peak:.6f}')
    return dict(events=check,outside_cues_peak=round(quiet,7),audio_peak=round(peak,7),
                decoded_samples=len(actual),sample_rate=S.RATE)


def _receipt(output,wav,rows,events,videos,count):
    expected,details=S.mix_samples(np.zeros(count*S.RATE//S.FPS,dtype=np.float32),events)
    # The deterministic WAV is archived along with MP4; check exact quantized
    # samples and the encoded audio separately, no trusted metadata shortcut.
    if not np.array_equal(S.pcm(wav),np.round(expected*32767).astype('<i2').astype(np.float32)/32768):
        raise ValueError('E449_SOUND_DIAGNOSTIC_WAV_CHANGED')
    return dict(schema=SCHEMA,publish=False,scope='DIAGNOSTIC_ONLY',commercial_approval=False,
                voice=False,audio=True,financial_cost_brl=0,artistic_approval='PENDING',
                scenes=rows,requested_events=events,mixed_events=details,
                decoded_video_frames_sha256=_encoded_video(output,videos,count),
                measured_audio=_measure_audio(output,expected,details),
                frames=count,fps=30,dimensions=[1080,1920],duration_s=count/30,
                video_sha256=G.sha(output),wav_sha256=G.sha(wav))


def create(out,roots):
    rows,events,videos,count=_sources(roots)
    out=Path(out);out.mkdir(parents=True,exist_ok=True)
    output=out/'preview.mp4';wav=out/'effects.wav'
    samples,_=S.mix_samples(np.zeros(count*S.RATE//S.FPS,dtype=np.float32),events)
    S.write_wav(wav,samples)
    with tempfile.TemporaryDirectory(prefix='geo-sound-e449-',dir=out) as temp:
        t=Path(temp)
        paths=[]
        for k,(src,_) in enumerate(videos):
            dst=t/f'scene{k}.mp4'
            try:os.link(src,dst)
            except OSError:shutil.copyfile(src,dst)
            paths.append(dst.name)
        manifest=t/'concat.txt'
        manifest.write_text(''.join(f"file '{name}'\n" for name in paths),encoding='utf8')
        subprocess.run(['ffmpeg','-v','error','-xerror','-y','-f','concat','-safe','1','-i',str(manifest),
                        '-i',str(wav),'-map','0:v:0','-map','1:a:0','-c:v','copy','-c:a','aac',
                        '-b:a','192k','-ar','48000','-movflags','+faststart',str(output)],
                       check=True,timeout=160)
    receipt=_receipt(output,wav,rows,events,videos,count)
    G.write(out/'proof.json',receipt)
    print('E449_SOUND_DIAGNOSTIC',json.dumps(receipt,ensure_ascii=False),flush=True)
    return receipt


def send(out,roots):
    from scripts.e445_diagnostic_delivery import deliver
    if os.environ.get('GITHUB_REF')!=REF:
        raise ValueError('E449_SOUND_DIAGNOSTIC_BRANCH')
    out=Path(out);video=out/'preview.mp4';receipt=G.read(out/'proof.json')
    rows,events,videos,count=_sources(roots)
    check=_receipt(video,out/'effects.wav',rows,events,videos,count)
    if check!=receipt:
        raise ValueError('E449_SOUND_DIAGNOSTIC_RECEIPT')
    r=dict(publish=False,scope='DIAGNOSTIC_ONLY',commercial_approval=False,
           video_sha256=receipt['video_sha256'],frames=count,duration_s=count/30,
           width=1080,height=1920,audio=True,title='E449 · cartografia temporal + efeitos sonoros · sem narração',
           source_tag=f"review-e449-sound-{os.environ['GITHUB_RUN_ID']}-1",
           status='PRIVATE_TECHNICAL_PASS_PENDING_ART')
    def verify_exact(p,row):
        if row!=r or p!=video or G.sha(p)!=receipt['video_sha256']:
            raise ValueError('E449_SOUND_DIAGNOSTIC_DELIVERY_BINDING')
    delivered=deliver(video,r,out/'delivery',verify_package=verify_exact)
    print('E449_SOUND_PRIVATE_RECEIPT',json.dumps(delivered,ensure_ascii=False),flush=True)
    return delivered


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('out',type=Path)
    p.add_argument('sources',type=Path,nargs=2)
    p.add_argument('--send',action='store_true')
    a=p.parse_args()
    (send if a.send else create)(a.out,a.sources)
