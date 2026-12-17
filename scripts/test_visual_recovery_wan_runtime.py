"""VACE minúsculo com pesos ALEATÓRIOS: prova o encanamento, nunca qualidade de geração."""
import importlib.util, tempfile, unittest
from pathlib import Path
from PIL import Image
from scripts import visual_recovery_wan_runtime as rt

HAS = all(importlib.util.find_spec(m) for m in ("torch", "diffusers", "transformers"))


class Schedule(unittest.TestCase):
    def test_rcm_schedule(self):
        s = rt.rcm_sigmas(4)
        self.assertAlmostEqual(s[0], 80 / 81, 6); self.assertEqual(s[-1], 0)
        self.assertEqual(s, sorted(s, reverse=True))
        with self.assertRaises(ValueError): rt.rcm_sigmas(5)


@unittest.skipUnless(HAS, "torch/diffusers ausentes")
class TinyVace(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import torch
        from diffusers import AutoencoderKLWan, WanVACETransformer3DModel
        cls.tmp = tempfile.TemporaryDirectory(); cls.root = Path(cls.tmp.name); cls.repo = cls.root / "repo"
        torch.manual_seed(0)
        AutoencoderKLWan(base_dim=3, z_dim=16, dim_mult=[1, 1, 1, 1], num_res_blocks=1,
                         temperal_downsample=[False, True, True]).save_pretrained(cls.repo / "vae")
        WanVACETransformer3DModel(patch_size=(1, 2, 2), num_attention_heads=2, attention_head_dim=12, in_channels=16,
                                  out_channels=16, text_dim=32, freq_dim=32, ffn_dim=32, num_layers=3,
                                  cross_attn_norm=True, qk_norm="rms_norm_across_heads", rope_max_seq_len=32,
                                  vace_layers=[0, 2], vace_in_channels=96).save_pretrained(cls.repo / "transformer")
        from scripts.visual_recovery_executor import prepare_png_frames
        src = cls.root / "src"; src.mkdir()
        for i in range(5): Image.new("RGB", (64, 36), (i * 40, 90, 30)).save(src / f"{i:05}.png")
        prepare_png_frames(src, cls.root / "prep", (48, 80))

    @classmethod
    def tearDownClass(cls): cls.tmp.cleanup()

    def prepared(self, name):
        import torch
        w = self.root / name; w.mkdir()
        rt.main(["condition", "--work", str(w), "--repo", str(self.repo), "--prep", str(self.root / "prep")])
        torch.save(torch.randn(1, rt.SEQ, 32, generator=torch.Generator().manual_seed(1)), w / "text.pt")
        return w

    def test_end_to_end_and_resume_identical(self):
        import torch
        args = lambda w: ["denoise", "--work", str(w), "--repo", str(self.repo), "--steps", "4"]
        a, b = self.prepared("a"), self.prepared("b")
        rt.main(args(a)); rt.main(["decode", "--work", str(a), "--repo", str(self.repo)])
        files = sorted((a / "generated").glob("*.png")); self.assertEqual(len(files), 5)
        with Image.open(files[0]) as im: self.assertEqual(im.size, (48, 80))
        # Interrompe antes do passo 3 e retoma em outro processo lógico.
        real, n = rt.save_atomic, 0
        def stop(o, p):
            nonlocal n
            real(o, p); n += 1
            if n == 2: raise KeyboardInterrupt
        rt.save_atomic = stop
        try:
            with self.assertRaises(KeyboardInterrupt): rt.main(args(b))
        finally: rt.save_atomic = real
        rt.main(args(b))
        self.assertTrue(torch.equal(torch.load(a / "latent.pt"), torch.load(b / "latent.pt")))

    def test_distilled_must_cover_whole_base(self):
        import torch
        from diffusers import WanVACETransformer3DModel
        m = WanVACETransformer3DModel.from_pretrained(self.repo / "transformer")
        own = {k: v.clone() for k, v in m.state_dict().items()}
        # caminho inverso: nomes originais Wan como no checkpoint rCM
        ren = [("condition_embedder.time_embedder.linear_1", "time_embedding.0"), ("condition_embedder.time_embedder.linear_2", "time_embedding.2"),
               ("condition_embedder.text_embedder.linear_1", "text_embedding.0"), ("condition_embedder.text_embedder.linear_2", "text_embedding.2"),
               ("condition_embedder.time_proj", "time_projection.1"), ("attn1", "self_attn"), ("attn2", "cross_attn"), (".to_out.0.", ".o."),
               (".to_q.", ".q."), (".to_k.", ".k."), (".to_v.", ".v."), ("ffn.net.0.proj", "ffn.0"), ("ffn.net.2", "ffn.2"), (".norm2.", ".norm3.")]
        state = {}
        for k, v in own.items():
            if k.startswith(("vace_blocks.", "vace_patch")): continue
            for x, y in ren: k = k.replace(x, y)
            if k == "scale_shift_table": k = "head.modulation"
            k = k.replace("scale_shift_table", "modulation").replace("proj_out", "head.head")
            state["net." + k] = (v + 1).flatten(1) if k == "patch_embedding.weight" else v + 1
        broken = dict(list(state.items())[1:])
        rt.apply_distilled(m, dict(state)); now = m.state_dict()
        for k in own:
            vace = k.startswith(("vace_blocks.", "vace_patch"))
            self.assertTrue(torch.equal(now[k], own[k] if vace else own[k] + 1), k)
        with self.assertRaises((RuntimeError, KeyError)): rt.apply_distilled(m, broken)


if __name__ == "__main__": unittest.main()
