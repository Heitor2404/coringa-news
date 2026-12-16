import unittest
from scripts.submit_kaggle_vace_smoke import remaining_hours
class QuotaTests(unittest.TestCase):
    def test_only_gpu_remaining(self):
        self.assertEqual(remaining_hours("resource,used,remaining,total,refreshAt\nGPU,1,29.00h,30,2026-12-20\nTPU,0,0,0,2026-12-20"),29)
        self.assertEqual(remaining_hours("resource,remaining\nGPU,0"),0)
    def test_fail_closed(self):
        for value in ("resource,remaining\nTPU,30","resource,remaining\nGPU,unknown","resource,remaining\nGPU,30\nGPU,40",""):
            with self.assertRaises(ValueError):remaining_hours(value)
if __name__=="__main__":unittest.main()
