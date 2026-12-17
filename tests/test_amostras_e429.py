import subprocess
import tempfile
import unittest
from pathlib import Path
from scripts.amostras_finais_e429 import extract_many


class Samples(unittest.TestCase):
    def test_exact_display_frame_and_duplicates(self):
        with tempfile.TemporaryDirectory() as folder:
            video=Path(folder)/'clip.mp4'
            subprocess.run(['ffmpeg','-v','error','-f','lavfi','-i','testsrc2=size=320x240:rate=30:duration=1',
                            '-c:v','libx264',str(video)],check=True)
            images=extract_many(video,[.99,.001,.033333,.02,.5,.5])
            self.assertEqual(len(images),5)
            self.assertEqual(images[.001],images[.02])
            self.assertNotEqual(images[.02],images[.033333])
            with self.assertRaisesRegex(ValueError,'MISSING_SAMPLE'):
                extract_many(video,[.5,1.05])
