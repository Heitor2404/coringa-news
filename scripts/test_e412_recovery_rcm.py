import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from scripts import e412_gpu_voice as voice
from scripts import e412_rcm_adapter as rcm
from scripts import visual_recovery_mp4 as mp4
from scripts.visual_recovery_wan_runtime import rcm_sigmas

class E412Recovery(unittest.TestCase):
    def test_poll_after_transient_error(self):
        calls=[]
        def query(*args):
            calls.append(args)
            if len(calls)==1:raise RuntimeError("KAGGLE_COMMAND_FAILED:kernels:exit=1:UNCLASSIFIED")
            return "KernelWorkerStatus.COMPLETE"
        self.assertEqual(voice.poll_existing("private/kernel",100,query,lambda:0,lambda _:None),"COMPLETE")
        self.assertEqual(calls,[("kernels","status","private/kernel")]*2)
    def test_bounded_pending(self):
        def query(*args):return "KernelWorkerStatus.QUEUED"
        self.assertEqual(voice.poll_existing("private/kernel",0,query,lambda:0,lambda _:None),"PENDING_COLLECT_ONLY")
    def test_auth_error_not_retried(self):
        def query(*args):raise RuntimeError("HTTP_403")
        with self.assertRaisesRegex(RuntimeError,"HTTP_403"):
            voice.poll_existing("private/kernel",100,query,lambda:0,lambda _:None)
    def test_rcm_schedule_and_manifest(self):
        sig=rcm_sigmas(4)
        self.assertEqual(len(sig),5)
        self.assertEqual(sig[-1],0)
        self.assertTrue(all(a>b for a,b in zip(sig,sig[1:])))
        self.assertEqual(len(rcm.PINNED),7)
    def test_rcm_requires_authorization(self):
        with self.assertRaisesRegex(RuntimeError,"RCM_NOT_AUTHORIZED"):
            rcm.run_rcm({},Path("unused"),Path("unused"),"test",5)
    def test_regenerated_dispatch(self):
        with tempfile.TemporaryDirectory() as d:
            with patch.object(mp4,"prepare",side_effect=lambda source,work,*a,**kw:(work.mkdir(),{})[1]), patch.object(mp4,"finalize",return_value={"review":"PENDING"}), patch.object(rcm,"run_rcm",return_value={"steps":4}) as run, patch.object(mp4,"run_model") as old:
                row=mp4.execute("unused",Path(d)/"out.mp4",{"runtime":"wan-vace-rcm-4"},"test",5,profile="wan-regenerated")
                self.assertEqual(row["model"]["steps"],4)
                run.assert_called_once();old.assert_not_called()
                with self.assertRaisesRegex(ValueError,"RCM_REGENERATED_PROFILE_REQUIRED"):
                    mp4.execute("unused",Path(d)/"strict.mp4",{"runtime":"wan-vace-rcm-4"},"test",5,profile="strict")

    def test_title_slug_resolution(self):
        def query(*args):
            self.assertEqual(args[:3],("kernels","list","--mine"))
            return "ref,title\nowner/coringa-voice-reference-t4,Coringa voice reference T4\nother/coringa-voice-reference-t4,Other\n"
        self.assertEqual(voice.resolve_existing("owner",query),"owner/coringa-voice-reference-t4")
    def test_ambiguous_kernel_refused(self):
        def query(*args):
            return "ref,title\nowner/coringa-voice-reference-t4,a\nowner/coringa-voxcpm2-reference-t4-01,b\n"
        with self.assertRaisesRegex(RuntimeError,"KERNEL_NOT_UNIQUELY_RESOLVED:2"):
            voice.resolve_existing("owner",query)
    def test_persistent_error_bounded(self):
        calls=[]
        def query(*args):
            calls.append(args);raise RuntimeError("UNCLASSIFIED")
        with self.assertRaisesRegex(RuntimeError,"KERNEL_STATUS_UNAVAILABLE_AFTER_3_READS"):
            voice.poll_existing("private/kernel",100,query,lambda:0,lambda _:None)
        self.assertEqual(len(calls),3)

    def test_discovery_metadata_fallback(self):
        import json
        def query(*args):
            if args[1]=="list":return "ref,title\n"
            self.assertEqual(args[1],"pull")
            if args[2]=="owner/coringa-voice-reference-t4":
                (Path(args[-1])/"kernel-metadata.json").write_text(json.dumps({"id":args[2],"is_private":True}))
                return ""
            raise RuntimeError("KAGGLE_COMMAND_FAILED:kernels:exit=1:HTTP_404")
        self.assertEqual(voice.resolve_existing("owner",query),"owner/coringa-voice-reference-t4")

    def test_terminal_diagnostic_no_raw_secret(self):
        def query(*args):
            self.assertEqual(args[:2],("kernels","logs"))
            return "token=PRIVATE_TOKEN\nERROR: No matching distribution found for torch==2.8.0\nCalledProcessError"
        with tempfile.TemporaryDirectory() as d:
            diag=voice.diagnose_failed_kernel("owner/kernel",d,query)
            self.assertIn("PIP_NO_MATCH",diag["categories"])
            self.assertIn("torch==2.8.0",diag["package_errors"])
            self.assertNotIn("PRIVATE_TOKEN",str(diag))

    def test_isolated_notebook_compiles_and_keeps_host_intact(self):
        import ast,hashlib,wave
        with tempfile.TemporaryDirectory() as d:
            ref=Path(d)/"ref.wav"
            with wave.open(str(ref),"wb") as f:
                f.setnchannels(1);f.setsampwidth(2);f.setframerate(48000);f.writeframes(b"\0\0"*453120)
            with patch.object(voice.S,"REFERENCE_SHA",hashlib.sha256(ref.read_bytes()).hexdigest()):
                nb=voice.notebook(ref)
            source="".join(nb["cells"][0]["source"])
            tree=ast.parse(source)
            payload=ast.literal_eval(tree.body[0].value)
            compile(payload,"<synth>","exec")
            self.assertIn('"3.11","--managed-python","--seed"',source)
            self.assertIn('"boot.json"',source)
            self.assertIn('"cuda_preflight"',source)
            self.assertNotIn('if not (3,10)<=sys.version_info',source)
    def test_retry_refuses_nonterminal_previous_kernel(self):
        with tempfile.TemporaryDirectory() as d:
            with patch.object(voice,"owner",return_value="owner"),patch.object(voice,"resolve_existing",return_value="owner/old"),patch.object(voice,"cli",return_value="KernelWorkerStatus.RUNNING") as cli:
                with self.assertRaisesRegex(RuntimeError,"PREVIOUS_KERNEL_NOT_TERMINAL_ERROR"):
                    voice.submit_isolated_retry("unused",Path(d)/"work",Path(d)/"out")
                cli.assert_called_once_with("kernels","status","owner/old")

    def test_core_audit_exact_pixels_and_fraction(self):
        from PIL import Image
        from scripts.e412_visual_pixel_audit import CoreAudit
        source=Image.new("RGB",(32,32),(20,40,60))
        frame=Image.new("RGB",(32,64),(10,10,10));frame.paste(source,(0,16))
        audit=CoreAudit((32,64),1)
        audit.add(0,source,frame,(0,16,32,32),(0,20,32,44),(0,24,32,40))
        report=audit.finish()
        self.assertTrue(report["protected_core_all_frames_verified"])
        self.assertEqual(report["protected_core_fraction_of_source_min"],.5)
        self.assertEqual(report["protected_core_fraction_of_canvas_min"],.25)
        self.assertGreater(report["core_frame_receipts"][0]["old_boundary_mean_delta"],0)
    def test_core_audit_rejects_pixel_drift_and_partial_sequence(self):
        from PIL import Image
        from scripts.e412_visual_pixel_audit import CoreAudit
        source=Image.new("RGB",(32,32),(20,40,60))
        frame=Image.new("RGB",(32,64));frame.paste(source,(0,16))
        frame.putpixel((4,25),(0,0,0))
        audit=CoreAudit((32,64),1)
        with self.assertRaisesRegex(ValueError,"CORE_AUDIT_PIXEL_MISMATCH"):
            audit.add(0,source,frame,(0,16,32,32),(0,20,32,44),(0,24,32,40))
        with self.assertRaisesRegex(ValueError,"CORE_AUDIT_INCOMPLETE"):audit.finish()
