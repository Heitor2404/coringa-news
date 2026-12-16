import unittest
from src.v4.visual_models_e412 import contrast_supported,CorroboratedDetector
from scripts.e412_voice_asr import wer
from PIL import Image
class T(unittest.TestCase):
    def test_independent_contrast(self):
        self.assertTrue(contrast_supported([.09,.000001,.000002]))
        self.assertFalse(contrast_supported([.000001,.09,.000002]))
        self.assertFalse(contrast_supported([.001,.000001,.000002]))
        self.assertFalse(contrast_supported([.1,.09,.01]))
    def test_false_positive_and_region(self):
        class D:
            def detect(self,i,p):return [{"bbox":[.1,.1,.9,.9],"score":.9}]
        class S:
            def __init__(self,rows):self.rows=iter(rows)
            def rank(self,*a):return next(self.rows)
        im=Image.new("RGB",(100,100))
        for scores,expected in [([[[.001,.9,.001]]],False),([[[.9,.001,.001]],[[.001,.9,.001]]],False),([[[.9,.001,.001]],[[.9,.001,.001]]],True)]:
            g=CorroboratedDetector(D(),S(scores),"airplane",["flower","building"])
            self.assertEqual(bool(g.detect(im,"airplane")),expected)
    def test_wer(self):
        self.assertEqual(wer("Você já?","voce ja"),0)
        self.assertAlmostEqual(wer("um dois tres","um tres"),1/3)
