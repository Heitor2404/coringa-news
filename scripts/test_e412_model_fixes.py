import unittest
from scripts.e412_voxcpm_cpu import model_inventory
from src.v4.visual_models_e412 import LocalVisual
from contextlib import nullcontext

class Regression(unittest.TestCase):
    def test_audio_inventory(self):
        files=["config.json","tokenizer.json","model.safetensors","audiovae.pth","README.md"]
        self.assertIn("audiovae.pth",model_inventory(files))
        with self.assertRaisesRegex(ValueError,"AUDIOVAE"):model_inventory(files[:3])
        self.assertIn("audiovae.safetensors",model_inventory(files+["audiovae.safetensors"]))
        self.assertNotIn("audiovae.pth",model_inventory(files+["audiovae.safetensors"]))
    def test_siglip_batch_explicit_length(self):
        class P:
            def __call__(self,**kw):
                assert kw["max_length"]==64 and kw["padding"]=="max_length" and kw["truncation"] is True
                return {}
        class O:
            def sigmoid(self):return self
            def tolist(self):return [[.8,.1]]
        class M:
            def __call__(self,**kw):return type("Result",(),{"logits_per_image":O()})()
        v=LocalVisual.__new__(LocalVisual);v.kind="siglip";v.processor=P();v.model=M()
        v.torch=type("Torch",(),{"inference_mode":staticmethod(nullcontext)})()
        self.assertEqual(v.rank([object()],["flower","an aircraft"]),[[.8,.1]])
