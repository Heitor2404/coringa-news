import json, os, subprocess, tempfile, unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest import mock
from scripts import visual_recovery_jobs as J

FAKE = '''#!/usr/bin/env python3
import json, os, sys, hashlib, shutil
from pathlib import Path
d = Path(os.environ["FAKE"]); a = sys.argv[1:]; (d/"calls").open("a").write(" ".join(a[:2])+"\\n")
if a[0] == "quota": print("resource,used,remaining,total,refreshAt\\nGPU,1.00h,%s,30.00h,x" % os.environ.get("LEFT","25.00h"))
elif a[1] == "status":
    if not (d/"pushed").exists(): print("404 Not Found"); sys.exit(1)
    print('%s has status "KernelWorkerStatus.%s"' % (a[2], os.environ.get("END","COMPLETE")))
elif a[1] == "push": (d/"pushed").touch(); print("Kernel version 1 successfully pushed.")
elif a[1] == "output":
    o = Path(a[a.index("-p")+1]); b = (d/"raw.mp4").read_bytes()
    if "NOGPU" in os.environ: (o/"result.json").write_text(json.dumps({"boot":{"cuda":False,"internet":False,"torch":"cpu"},"seconds":0})); sys.exit()
    (o/"raw.mp4").write_bytes(b)
    (o/"result.json").write_text(json.dumps({"sha256":hashlib.sha256(b).hexdigest(),"seconds":720}))
'''


def lavfi(out, spec, n): subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", spec, "-frames:v", str(n), "-pix_fmt", "yuv420p", str(out)], check=True)


class Provider:
    def __init__(self, name, act): self.name, self.act, self.n = name, act, 0
    def produce(self, store, key, req, source, work): self.n += 1; return self.act(work)


class Jobs(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory(); self.addCleanup(t.cleanup); self.d = Path(t.name); self.store = J.Store(self.d / "store")
        lavfi(self.d / "src.mp4", "testsrc2=size=320x180:rate=16", 12); lavfi(self.d / "raw.mp4", "testsrc=size=432x768:rate=16", 5)
        self.req = {"operation": "outpaint", "prompt": "mar", "frames": 5, "license": "domínio público", "blend": "estrito"}

    def fake(self, **env):
        cli = self.d / "kaggle"; cli.write_text(FAKE); cli.chmod(0o755)
        p = mock.patch.dict(os.environ, {"FAKE": str(self.d), "KAGGLE_API_TOKEN": "teste", **env}); p.start(); self.addCleanup(p.stop)
        return J.Kaggle(user="u", cli=[str(cli)], wait=0, poll=0)

    def calls(self): return (self.d / "calls").read_text().split("\n")

    def test_kaggle_end_to_end_then_cache(self):
        k = self.fake(); r = J.fulfil(self.store, self.req, self.d / "src.mp4", [k])
        self.assertEqual((r["state"], r["provider"], r["cost_usd"]), ("DONE", "kaggle", 0)); self.assertTrue(r["qa"]["lossless_pixel_roundtrip"])
        self.assertFalse(r["evidence_credit"] or r["publish"]); self.assertEqual(r["review"], "PENDING")
        self.assertEqual(json.loads((self.store.root / "ledger.json").read_text())[0]["hours"], .2)
        n = len(self.calls()); self.assertTrue(J.fulfil(self.store, self.req, self.d / "src.mp4", [k])["cache_hit"]); self.assertEqual(len(self.calls()), n)
        Path(r["path"]).write_bytes(b"x"); self.assertIsNone(self.store.cached(r["key"]))  # corrompido não é servido

    def test_running_is_resumed_not_resubmitted(self):
        with mock.patch.dict(os.environ, {"END": "RUNNING"}): self.assertEqual(J.fulfil(self.store, self.req, self.d / "src.mp4", [self.fake()])["state"], "PAUSED_RESUMABLE")
        self.assertEqual(J.fulfil(self.store, self.req, self.d / "src.mp4", [self.fake()])["state"], "DONE"); self.assertEqual(self.calls().count("kernels push"), 1)

    def test_failed_kernel_is_not_relaunched(self):
        for _ in range(2): self.assertEqual(J.fulfil(self.store, self.req, self.d / "src.mp4", [self.fake(END="ERROR")])["state"], "DEFERRED")
        self.assertEqual(self.calls().count("kernels push"), 1)

    def test_harmonize_reduces_seam_and_keeps_original_pixels(self):
        import numpy as np
        from PIL import Image
        from scripts.visual_recovery_harmonize import harmonize
        g = np.tile(np.linspace(60, 180, 768, dtype=np.float32)[:, None, None], (1, 432, 3)); a, b = self.d / "o", self.d / "g"; a.mkdir(); b.mkdir()
        for i in range(5):
            Image.fromarray(g[262:505].astype("uint8")).save(a / f"{i:05}.png"); Image.fromarray(np.clip(g * 1.15 - 25, 0, 255).astype("uint8")).save(b / f"{i:05}.png")
        before = [p.read_bytes() for p in sorted(a.glob("*"))]; r = harmonize(a, b, self.d / "t")
        self.assertLess(r["seam_after"], r["seam_before"] / 4); self.assertEqual(before, [p.read_bytes() for p in sorted(a.glob("*"))])

    def test_container_without_gpu_is_diagnosed_and_costs_zero_quota(self):
        r = J.fulfil(self.store, self.req, self.d / "src.mp4", [self.fake(END="ERROR", NOGPU="1")])
        self.assertIn("sem GPU", r["attempts"][0]["reason"]); self.assertEqual(json.loads((self.store.root / "ledger.json").read_text())[0]["hours"], 0)

    def test_new_finishing_reuses_inference(self):
        p = Provider("cpu", lambda w: Path(J.shutil.copy(self.d / "raw.mp4", w / "raw.mp4"))); J.fulfil(self.store, self.req, self.d / "src.mp4", [p])
        with mock.patch.object(J, "POST", 99): self.assertEqual(J.fulfil(self.store, self.req, self.d / "src.mp4", [p])["state"], "DONE")
        self.assertEqual(p.n, 1)

    def test_output_is_accepted_by_chatgpt_art_bridge(self):
        from scripts.e412_recovery_art_bridge import attach
        lavfi(self.d / "long.mp4", "testsrc2=size=1920x1080:rate=30", 45); sha = J.digest(self.d / "long.mp4")
        pub = self.d / "public"; (pub / "film_editorial").mkdir(parents=True); J.shutil.copy(self.d / "long.mp4", pub / f"film_editorial/{sha}.mp4")
        r = J.fulfil(self.store, {**self.req, "start": .5}, self.d / "long.mp4", [Provider("cpu", lambda w: self.d / "raw.mp4")])
        shot = {"id": "s1", "type": "video", "asset": f"film_editorial/{sha}.mp4", "source_in_seconds": .5, "start": 0, "end": .3}
        props = {"preview": True, "private_review_only": True, "documentary_media_preview": True, "shots": [shot]}
        got = attach(props, "s1", r["path"], pub, r["sha256"]); self.assertTrue(got["protected_pixels"]); self.assertFalse(got["publish"])

    def test_low_quota_falls_to_cpu_without_push(self):
        cpu = Provider("cpu", lambda w: self.d / "raw.mp4"); r = J.fulfil(self.store, self.req, self.d / "src.mp4", [self.fake(LEFT="1.00h"), cpu])
        self.assertEqual((r["state"], r["provider"], cpu.n), ("DONE", "cpu", 1)); self.assertNotIn("kernels push", self.calls())

    def test_receipts_open_contract_gate_only_for_real_local_output(self):
        from scripts.visual_recovery_contract import verified_availability as gate
        self.assertEqual(gate(J.runtime_receipts(self.store, authorized=True)), {})
        J.fulfil(self.store, self.req, self.d / "src.mp4", [Provider("cpu", lambda w: self.d / "raw.mp4")])
        self.assertEqual(gate(J.runtime_receipts(self.store, authorized=True)), {"video_outpaint": ["wan-vace-1.3b"]})
        self.assertEqual(gate(J.runtime_receipts(self.store, authorized=False)), {})

    def test_no_credential_and_no_cpu_defers_natively(self):
        def off(w): raise J.Unavailable("sem RAM")
        with mock.patch.dict(os.environ, {}, clear=False):
            for k in ("KAGGLE_API_TOKEN", "KAGGLE_KEY", "KAGGLE_USERNAME"): os.environ.pop(k, None)
            r = J.fulfil(self.store, self.req, self.d / "src.mp4", [J.Kaggle(), Provider("cpu", off)])
        self.assertEqual((r["state"], r["fallback"], len(r["attempts"])), ("DEFERRED", "replace_or_factual_diagram", 2))

    def test_weekly_cap(self):
        now = datetime.now(timezone.utc)
        for i in range(13): self.store.reserve("kaggle", f"k{i}", 30, now)
        with self.assertRaises(J.Unavailable): self.store.reserve("kaggle", "z", 30, now)
        self.store.reserve("kaggle", "z", 30, now + timedelta(days=8))

    def test_key_and_validation(self):
        a = J.normalize({**self.req, "source_sha256": "0"}); self.assertEqual(J.job_key(a), J.job_key({**a, "license": "outra"}))
        self.assertNotEqual(J.job_key(a), J.job_key({**a, "seed": 7}))
        for bad in ({"frames": 6}, {"prompt": " "}, {"factual_integral": True}, {"license": ""}, {"crop": [0, 1, 2, 3]}):
            with self.assertRaises(ValueError): J.normalize({**a, **bad})

    def test_kernel_compiles_private_and_has_no_secret(self):
        req = J.normalize({**self.req, "source_sha256": "0"}); k = self.fake(KAGGLE_API_TOKEN="SEGREDO-XYZ"); k.package(req, self.d / "src.mp4", self.d / "pkg", "a" * 32)
        code = (self.d / "pkg/main.py").read_text(); compile(code, "main.py", "exec"); self.assertNotIn("SEGREDO-XYZ", code)
        m = json.loads((self.d / "pkg/kernel-metadata.json").read_text()); self.assertTrue(m["is_private"] and m["enable_gpu"])

    def test_large_source_travels_compact_with_same_frames(self):
        from scripts.visual_recovery_mp4 import probe
        lavfi(self.d / "big.mp4", "nullsrc=size=864x648:rate=16,geq=random(1)*255:128:128", 49); out = J.Kaggle.compact(self.d / "big.mp4", self.d / "pkg")
        self.assertLess(out.stat().st_size, (self.d / "big.mp4").stat().st_size); self.assertEqual(probe(out)[3], 49)

    def test_regenerated_border_has_no_hard_paste_and_exact_core(self):
        import numpy as np
        from PIL import Image
        from scripts.visual_recovery_harmonize import core_box, widen_masks
        self.assertEqual(core_box(432, 324, 432, 768), (0, 302, 432, 164)); self.assertEqual(core_box(432, 768, 432, 768), (0, 0, 432, 768))
        r = J.fulfil(self.store, {**self.req, "blend": "regenera"}, self.d / "src.mp4", [Provider("cpu", lambda w: self.d / "raw.mp4")])
        self.assertTrue(r["qa"]["regenerated_margin"]); x, y, w, h = r["qa"]["exact_core"]; self.assertLess(h, 243); self.assertGreater(h, 40)
        (self.d / "s").mkdir(); (self.d / "m").mkdir(); Image.new("RGB", (432, 324)).save(self.d / "s/0.png"); Image.new("L", (432, 768)).save(self.d / "m/0.png")
        widen_masks(self.d / "s", self.d / "m"); m = np.asarray(Image.open(self.d / "m/0.png")); self.assertEqual((m[301].min(), m[302].max(), m[465].max(), m[466].min()), (255, 0, 0, 255))

    def test_photo_tone_is_restored_and_jump_dropped(self):
        import numpy as np
        from PIL import Image
        from scripts.visual_recovery_harmonize import match_photo
        g = np.tile(np.linspace(60, 180, 128, dtype=np.float32)[:, None, None], (1, 64, 3)); Image.fromarray(g.astype("uint8")).save(self.d / "foto.png"); (self.d / "g").mkdir()
        for i in range(13): Image.fromarray(np.clip(g * (1.6 if i else 1) - (70 if i else 0), 0, 255).astype("uint8")).save(self.d / f"g/{i:05}.png")
        r = match_photo(self.d / "foto.png", self.d / "g", self.d / "t"); self.assertLess(r["tone_after"], 3); self.assertGreater(r["tone_before"], 10)
        self.assertEqual(len(list((self.d / "t").glob("*.png"))), 9)

    def test_animate_preset_and_source(self):
        req = J.normalize({**self.req, "operation": "animate", "source_sha256": J.digest(self.d / "src.mp4")}); img = J.prepare_source(req, self.d / "src.mp4", self.d)
        from PIL import Image
        with Image.open(img) as im: self.assertEqual(im.size, (576, 1024))
        c = J.animate_command("sd", {"q8": "q", "VAE/Wan2.2_VAE.safetensors": "v", "umt5-xxl-encoder-Q8_0.gguf": "t"}, req, img, self.d, "cpu")
        self.assertEqual(c[c.index("--sigmas") + 1], "1,0.757,0.522,0"); self.assertIn("--mmap", c); self.assertNotIn("--tae", c)
        light = J.normalize({**self.req, "operation": "animate", "source_sha256": "0", "profile": "leve"}); self.assertEqual(light["size"], [480, 832])
        self.assertIn("--tae", J.animate_command("sd", {"q8": "q", "VAE/Wan2.2_VAE.safetensors": "v", "umt5-xxl-encoder-Q8_0.gguf": "t", "tae": "x"}, light, img, self.d, "cpu"))


if __name__ == "__main__": unittest.main()
