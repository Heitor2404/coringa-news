import unittest
import subprocess
import tempfile
from pathlib import Path
import numpy as np
from scripts.sincronia_final_e428 import compare, verify, RATE

class Timing(unittest.TestCase):
    def test_corruptions(self):
        x = np.random.default_rng(4).normal(0,.1,RATE*4).astype('f')
        for bad, start in [(np.roll(x,400),0), (x,.1), (x[:-900],0),
                           (np.r_[x[:RATE*2],np.roll(x[RATE*2:],500)],0),
                           (np.zeros_like(x),0),(-x,0)]:
            with self.assertRaises(ValueError):
                compare(x,bad,start)
        self.assertLess(compare(x,.8*x)['max_offset_ms'],1)

    def test_actual_mux(self):
        with tempfile.TemporaryDirectory() as d:
            wav = Path(d)/'ref.wav'
            video = Path(d)/'test.mp4'
            subprocess.run(['ffmpeg','-v','error','-f','lavfi','-i',
                'anoisesrc=color=pink:sample_rate=48000:duration=60:seed=123',str(wav)], check=True)
            subprocess.run(['ffmpeg','-v','error','-f','lavfi','-i',
                'color=blue:s=64x96:r=30:d=60','-i',str(wav),'-c:a','aac','-b:a','160k',
                '-c:v','libx264','-preset','ultrafast',str(video)],check=True)
            report = verify(wav,video)
            self.assertEqual(report['active_windows'],60)
            print('E428 AAC',report)

class Camera(unittest.TestCase):
    def test_mid_pan_clipping_and_clamp(self):
        from src.v4.formatos.letreiro_e415 import validar_percurso, janela_renderizada
        q=dict(modo='PERCORRE',dims=[2160,1920],camera=[[0,.1,.5,1],[3,.9,.5,1]])
        self.assertEqual(janela_renderizada(q['camera'],q['dims'],0),[0,0,.5,1])
        self.assertEqual(validar_percurso(q,q,[[.2,.1,.4,.2]],[],3)['letreiro'],'CORTE_INEVITAVEL')

    def test_proof_survives_correction(self):
        from src.v4.formatos.letreiro_e415 import validar_percurso
        q=dict(modo='COBERTURA',dims=[2160,1920],camera=[[0,.25,.5,1]])
        candidate={**q,'camera':[[0,.75,.5,1]]}
        out=validar_percurso(q,candidate,[[.6,.1,.7,.2]],[(0,[.1,.1,.2,.3])],2)
        self.assertEqual(out['camera'],q['camera'])
