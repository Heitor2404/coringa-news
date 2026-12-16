import json,tempfile,unittest
from pathlib import Path
from scripts.kaggle_vace_smoke import fixture,N,W,H
from scripts.prepare_kaggle_vace import prepare

class KaggleSmokeTests(unittest.TestCase):
    def test_fixture_preserves_source(self):
        frames,masks,originals=fixture()
        self.assertEqual(len(frames),N)
        for frame,mask,source in zip(frames,masks,originals):
            self.assertEqual(frame.size,(W,H));self.assertEqual(mask.size,(W,H))
            y=(H-source.height)//2
            self.assertEqual(frame.crop((0,y,W,y+source.height)).tobytes(),source.tobytes())
            self.assertEqual(mask.crop((0,y,W,y+source.height)).getextrema(),(0,0))
            self.assertEqual(mask.crop((0,0,W,y)).getextrema(),(255,255))
    def test_private_notebook_and_no_embedded_secrets(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);src=Path("notebooks/coringa_vace_smoke.ipynb")
            kernel=prepare("example-user",root/"submission",src)
            meta=json.loads((root/"submission/kernel-metadata.json").read_text())
            self.assertEqual(kernel,"example-user/coringa-vace-smoke")
            self.assertIs(meta["is_private"],True);self.assertIs(meta["enable_gpu"],True)
            self.assertEqual(meta["dataset_sources"],[])
            self.assertEqual(meta["machine_shape"],"NvidiaTeslaT4")
            self.assertEqual(src.read_bytes(),(root/"submission"/src.name).read_bytes())
            notebook=json.loads(src.read_text())
            for cell in notebook["cells"]:
                if cell["cell_type"]=="code":
                    code="".join(cell["source"])
                    compile("\n".join(l for l in code.splitlines() if not l.startswith("%")),"cell","exec")
            with self.assertRaises(ValueError):prepare("../bad",root/"bad",src)
if __name__=="__main__":unittest.main()
