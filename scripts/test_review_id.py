import re,unittest
from scripts.review_id import review_id

class ReviewIdTest(unittest.TestCase):
    def test_real_failure_case(self):
        ident=review_id('e403-diagram','shield_layers',46631280482,1)
        self.assertEqual(ident,'e403-diagram-shield-layers-46631280482-1')
        self.assertRegex(ident,r'^[a-z0-9-]{1,100}$')
        self.assertRegex('review-'+ident,r'^review-[a-z0-9-]+$')
    def test_existing_case(self):
        self.assertEqual(review_id('e403-diagram','induction',42,2),'e403-diagram-induction-42-2')
    def test_reject_invalid(self):
        for prefix,case,run,attempt in [('bad_prefix','a',1,1),('e403','../a',1,1),('e403','a__b',1,1),('e403','a',0,1),('e403','a','1/2',1),('e403','a'*101,1,1)]:
            with self.subTest(case=case),self.assertRaises(ValueError):
                review_id(prefix,case,run,attempt)
