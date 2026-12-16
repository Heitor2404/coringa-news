import unittest
from scripts.e412_freefield_film import graph_for
from scripts.e412_ltx_runtime import command,run
class T(unittest.TestCase):
    def test_film_duration(self):
        g=graph_for("clip.mp4")
        self.assertEqual(g["16:9"]["inputs"]["value"],2)
        self.assertIs(g["16:13"]["inputs"]["value"],True)
        self.assertEqual(g["4"]["inputs"]["file"],"clip.mp4")
        with self.assertRaises(ValueError):graph_for("../clip.mp4")
    def test_ltx_command(self):
        args=command("python","repo","config.yaml","out","A documentary illustration of a machine in motion with a stable camera, consistent lighting, and natural mechanical movement throughout the scene.",source="photo.png")
        self.assertIn("--offload_to_cpu",args);self.assertIn("--conditioning_start_frames",args)
        with self.assertRaises(ValueError):run({},"out","x")
