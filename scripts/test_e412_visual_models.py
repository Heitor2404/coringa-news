import unittest
from src.v4.visual_models_e412 import observed_track
from src.v4.public_player_e412 import resolve
class T(unittest.TestCase):
    def test_track(self):
        class D:
            def detect(self,im,p):return [{"bbox":im,"score":.9}] if im else []
        self.assertIsNotNone(observed_track([[.1,.1,.4,.4],[.12,.1,.42,.4]],D(),"flower"))
        self.assertIsNone(observed_track([[.1,.1,.4,.4],None],D(),"flower"))
        self.assertIsNone(observed_track([[.1,.1,.4,.4],[.8,.8,.9,.9]],D(),"flower"))
    def test_resolver(self):
        def f(u):return {"title":"public","formats":[{"url":"https://cdn.example.org/video.mp4?secret=123","protocol":"https","vcodec":"avc","format_id":"a"},{"url":"https://cdn.example.org/drm","protocol":"https","vcodec":"avc","has_drm":True}]}
        url="https://videos.fisheries.noaa.gov/detail/video/123/example"
        row=resolve(url,authorized_public_reference=True,extractor=f)
        self.assertEqual(len(row["variants"]),1);self.assertFalse(row["download_authorized"]);self.assertNotIn("secret",str(row))
        with self.assertRaises(ValueError):resolve(url,extractor=f)
        with self.assertRaises(ValueError):resolve("https://example.com/",authorized_public_reference=True,extractor=f)
        with self.assertRaises(ValueError):resolve(url,authorized_public_reference=True,extractor=lambda u:{"has_drm":True})
