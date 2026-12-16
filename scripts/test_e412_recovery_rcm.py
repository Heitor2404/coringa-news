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
