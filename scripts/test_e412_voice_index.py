import unittest
from src.voz_voxcpm_e412 import split_script,verify_reference
from src.v4.semantic_index_e412 import select_candidates
class T(unittest.TestCase):
    def test_chunk(self):
        self.assertEqual(split_script("One two. Three four. Five six.",max_words=4),["One two. Three four.","Five six."])
        with self.assertRaises(ValueError):split_script("one two three",max_words=2)
        with self.assertRaises(ValueError):verify_reference("missing.wav")
    def test_index(self):
        rows=[{"t":0,"scores":[.5,.001,.001,.001]},{"t":1,"scores":[.6,.001,.001,.001]},{"t":20,"scores":[.8,.001,.001,.001]},{"t":30,"scores":[.01,.01,.8,.001]}]
        r=select_candidates(rows,["a","b","c","d"],target_count=2,limit=3)
        self.assertEqual([x["t"] for x in r["a"]],[20,1]);self.assertEqual(r["b"],[])
