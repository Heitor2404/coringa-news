from pathlib import Path
import subprocess

import numpy as np
import unittest
import tempfile

from scripts.sound_design_e444 import (RECIPES, RATE, digest, mix_samples, pcm,
                                       remux, synthesize, video_digest, visual_events,
                                       write_wav)


def base():
    h = 'b' * 64
    asset = 'doc/' + h + '.mp4'
    shot = dict(id='n1',start=0.,end=4.,type='video',asset=asset,
                documentary_observed_focus=dict(schema='coringa.focus.observed.private.v1',
                    publish=False,asset=asset,sha256=h,
                    anchor=dict(at=1.17,word='rio',publish=False),
                    window={'from': 1., 'until': 3.}))
    return dict(private_review_only=True,preview=True,
        documentary_contract_version='coringa.aderencia.e405.v1',
        documentary_caption_origin='PALAVRAS_MEDIDAS',
        scene_narration_asset='e202/'+'c'*64+'.wav',duracao=4.,
        documentary_captions=[dict(start=1.,end=1.4,words=[dict(w='rio')])],shots=[shot])


class SoundDesignTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)

    def test_visual_receipt_not_keywords(self):
        p = base()
        events,rejected = visual_events(p)
        assert not rejected
        assert [(x['frame'],x['kind'],x['source']) for x in events] == [(31,'arrow','observed_focus')]
        # An utterance with no visible event must never produce decorative cues.
        del p['shots'][0]['documentary_observed_focus']
        p['documentary_captions'][0]['words'] += [dict(w='distância'),dict(w='alerta')]
        assert visual_events(p) == ([],[])


    def test_reject_unbound_or_nonprivate(self):
        p=base()
        p['shots'][0]['documentary_observed_focus']['sha256']='a'*64
        events,rejected=visual_events(p)
        assert not events and rejected[0]['reason']=='UNBOUND_VISUAL_CUE'
        p['private_review_only']=False
        with self.assertRaisesRegex(ValueError,'SCOPE'):
            visual_events(p)


    def test_recipe_bank_is_original_finite_and_smooth(self):
        for recipe,length in RECIPES.values():
            v=synthesize(recipe,length,7)
            assert len(v)==round(length*RATE) and np.isfinite(v).all()
            assert v[0]==v[-1]==0 and np.max(np.abs(v))<=1
            assert np.array_equal(v,synthesize(recipe,length,7))


    def test_real_mix_keeps_voice_and_sample_clock(self):
        p=base()
        events,_=visual_events(p)
        t=np.arange(4*RATE)/RATE
        voice=(.18*np.sin(2*np.pi*181*t)).astype(np.float32)
        mixed,rows=mix_samples(voice,events)
        start=31*RATE//30
        assert rows[0]['sample']==start
        assert rows[0]['effect_rms'] <= rows[0]['voice_rms']*.08
        assert np.max(np.abs(mixed-voice)) <= .035
        assert np.array_equal(mixed[:start],voice[:start])
        assert len(mixed)==len(voice)
        # Near-full-scale existing samples cannot be clipped by the optional mix.
        high=np.full_like(voice,.95)
        assert np.array_equal(mix_samples(high,events)[0],high)


    def test_actual_aac_remux_preserves_video_and_sync(self):
        tmp_path = Path(self.temp.name)
        wav=tmp_path/'voice.wav'
        mp4=tmp_path/'source.mp4'
        dst=tmp_path/'candidate.mp4'
        mw=tmp_path/'mixed.wav'
        t=np.arange(4*RATE)/RATE
        # Synthetic test tone, not a human voice or commercial approval.
        data=(.2*np.sin(2*np.pi*197*t)*(.5+.5*np.sin(2*np.pi*2.9*t)**2)).astype(np.float32)
        write_wav(wav,data)
        subprocess.run(['ffmpeg','-v','error','-y','-f','lavfi','-i','testsrc2=size=128x224:rate=30:duration=4',
                        '-i',str(wav),'-c:v','libx264','-c:a','aac',str(mp4)],check=True,timeout=30)
        mixed,_=mix_samples(pcm(wav),visual_events(base())[0])
        write_wav(mw,mixed)
        remux(mp4,mw,dst)
        assert video_digest(mp4)==video_digest(dst)
        assert digest(mp4)!=digest(dst)
        actual=pcm(dst)
        assert abs(len(actual)-len(data))<=1024
        m=min(len(actual),len(data))
        corr=float(np.corrcoef(actual[:m],data[:m])[0,1])
        assert corr>.97

    def test_canonical_60s_gate_and_receipt(self):
        from scripts.sound_design_e444 import apply, read, write
        from scripts.audio_integral_e405 import final
        from scripts.sincronia_final_e428 import inspect
        root=Path(self.temp.name)
        raw=root/'raw.wav'; wav=root/'narracao48k.wav'; mp4=root/'filme.mp4'
        t=np.arange(round(60.6*RATE))/RATE
        freq=270+43*np.sin(2*np.pi*.327*t)+84*np.sin(2*np.pi*.083*t)
        phase=2*np.pi*np.cumsum(freq)/RATE
        tone=np.sin(phase)+.35*np.sin(2.17*phase)+.2*np.sin(3.43*phase)
        envelope=.55+.45*np.sin(2*np.pi*2.3*t+np.sin(2*np.pi*.31*t))**2
        signal=(tone*envelope*.19).astype(np.float32)
        write_wav(raw,signal)
        # The real narration is pre-mastered before measured alignment.
        subprocess.run(['ffmpeg','-v','error','-y','-i',str(raw),'-af',
                        'loudnorm=I=-14:TP=-2.5:LRA=11,aresample=48000','-ac','1',str(wav)],check=True)
        subprocess.run(['ffmpeg','-v','error','-y','-f','lavfi','-i',
                        'testsrc2=size=96x160:rate=30:duration=60.6','-i',str(wav),
                        '-c:v','libx264','-preset','ultrafast','-c:a','aac','-b:a','192k',str(mp4)],
                       check=True,timeout=60)
        p=base()
        p['duracao']=60.6
        p['shots'][0]['end']=60.6
        p['scene_narration_asset']='e202/'+digest(wav)+'.wav'
        write(root/'props.json',p)
        write(root/'narracao.json',dict(publish=False,audio_sha256=digest(wav)))
        original=digest(wav)
        exact_video=video_digest(mp4)
        result=apply(root)
        assert result['status']=='MIXED_MEASURED_PASS', result
        assert result['video_sha256']==digest(mp4)
        assert result['mixed_events'][0]['frame']==31
        assert result['mixed_events'][0]['sample']==31*RATE//30
        assert read(root/'sound-design-e444.json')==result
        assert digest(wav)==original and video_digest(mp4)==exact_video
        assert final(mp4,root/'audio-final.json')['ok']
        sync=inspect(root)
        assert sync['status']=='PASS' and sync['max_offset_ms']<=1000/30
        from scripts.e415_delivery import sound_gate
        receipt_path=root/'sound-design-e444.json'
        q=dict(sound_design_sha256=digest(receipt_path),sound_design_status=result['status'])
        assert sound_gate(root,q,p,digest(mp4),digest(root/'props.json')) is None
        result['mixed_events'][0]['frame']+=1
        write(receipt_path,result)
        assert sound_gate(root,q,p,digest(mp4),digest(root/'props.json'))=='BLOCKED_SOUND_DESIGN_BINDING'
        q['sound_design_sha256']=digest(receipt_path)
        assert sound_gate(root,q,p,digest(mp4),digest(root/'props.json'))=='BLOCKED_SOUND_DESIGN_EVENT_BINDING'
        result=read(receipt_path)
        result['status']='FALLBACK_NARRATION_ONLY'
        q['sound_design_status']=result['status']
        write(receipt_path,result)
        q['sound_design_sha256']=digest(receipt_path)
        assert sound_gate(root,q,p,digest(mp4),digest(root/'props.json'))=='BLOCKED_SOUND_DESIGN_MIX'

    def test_legacy_delivery_sound_receipt_optional_but_new_marker_required(self):
        from scripts.e415_delivery import sound_gate
        root=Path(self.temp.name)
        assert sound_gate(root,{}, {},'video','props') is None
        assert sound_gate(root,{'sound_design_status':'MIXED_MEASURED_PASS'}, {},'video','props')=='BLOCKED_SOUND_DESIGN_BINDING'
