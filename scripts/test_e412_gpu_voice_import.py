import hashlib,json,tempfile,unittest,wave
from pathlib import Path
from src import voz_voxcpm_e412 as V

class GPUImportTest(unittest.TestCase):
    def fixture(self,root):
        text="Uma turbina gira."
        wav=root/"voz.wav"
        with wave.open(str(wav),"wb") as f:
            f.setnchannels(1);f.setsampwidth(2);f.setframerate(48000);f.writeframes(b"\x01\x00"*48000)
        sha=hashlib.sha256(wav.read_bytes()).hexdigest()
        binding={"audio_sha256":sha,"revision":V.REVISION,"reference_sha256":V.REFERENCE_SHA,"duration_s":1}
        (root/"voz.json").write_text(json.dumps({**binding,"text":text,"text_sha256":hashlib.sha256(text.encode()).hexdigest(),"device":"cuda","reference_conditioning":True,"inference_steps":10,"tempo_multiplier":1}))
        (root/"summary.json").write_text(json.dumps({**binding,"status":"SYNTHESIS_COMPLETE_PENDING_ASR"}))
        (root/"asr").mkdir()
        (root/"asr"/"report.json").write_text(json.dumps({"audio_sha256":sha,"status":"ASR_PASS_PENDING_LISTENING","expected":text,"wer":0,"words":[{"word":"Uma","start":0,"end":.2}]}))
        return text,sha
    def test_exact_import_and_no_overwrite(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);text,sha=self.fixture(root);out=root/"dst"/"voz.wav"
            V.import_verified_gpu_voice(text,root,out)
            self.assertEqual(hashlib.sha256(out.read_bytes()).hexdigest(),sha)
            self.assertTrue(json.loads(out.with_suffix(".json").read_text())["imported_gpu"])
            with self.assertRaises(FileExistsError):V.import_verified_gpu_voice(text,root,out)
    def test_different_script_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);self.fixture(root);out=root/"dst"/"voz.wav"
            with self.assertRaisesRegex(ValueError,"VOXCPM_GPU_IMPORT_BINDING"):V.import_verified_gpu_voice("Outro roteiro.",root,out)
            self.assertFalse(out.exists())
    def test_different_audio_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);text,_=self.fixture(root);out=root/"dst"/"voz.wav"
            with (root/"voz.wav").open("ab") as f:f.write(b"x")
            with self.assertRaisesRegex(ValueError,"VOXCPM_GPU_IMPORT_BINDING"):V.import_verified_gpu_voice(text,root,out)
    def test_asr_unapproved_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);text,_=self.fixture(root);out=root/"dst"/"voz.wav"
            p=root/"asr"/"report.json";row=json.loads(p.read_text());row["wer"]=.3;p.write_text(json.dumps(row))
            with self.assertRaisesRegex(ValueError,"VOXCPM_GPU_IMPORT_BINDING"):V.import_verified_gpu_voice(text,root,out)
