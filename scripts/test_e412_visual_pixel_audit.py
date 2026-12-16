import unittest

class E412PixelAudit(unittest.TestCase):
    def test_core_audit_exact_pixels_and_fraction(self):
        from PIL import Image
        from scripts.e412_visual_pixel_audit import CoreAudit
        source=Image.new("RGB",(32,32),(20,40,60))
        frame=Image.new("RGB",(32,64),(10,10,10));frame.paste(source,(0,16))
        audit=CoreAudit((32,64),1)
        audit.add(0,source,frame,(0,16,32,32),(0,20,32,44),(0,24,32,40))
        report=audit.finish()
        self.assertTrue(report["protected_core_all_frames_verified"])
        self.assertEqual(report["protected_core_fraction_of_source_min"],.5)
        self.assertEqual(report["protected_core_fraction_of_canvas_min"],.25)
        self.assertGreater(report["core_frame_receipts"][0]["old_boundary_mean_delta"],0)
    def test_core_audit_rejects_pixel_drift_and_partial_sequence(self):
        from PIL import Image
        from scripts.e412_visual_pixel_audit import CoreAudit
        source=Image.new("RGB",(32,32),(20,40,60))
        frame=Image.new("RGB",(32,64));frame.paste(source,(0,16))
        frame.putpixel((4,25),(0,0,0))
        audit=CoreAudit((32,64),1)
        with self.assertRaisesRegex(ValueError,"CORE_AUDIT_PIXEL_MISMATCH"):
            audit.add(0,source,frame,(0,16,32,32),(0,20,32,44),(0,24,32,40))
        with self.assertRaisesRegex(ValueError,"CORE_AUDIT_INCOMPLETE"):audit.finish()
