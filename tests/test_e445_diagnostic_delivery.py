import unittest,tempfile
from pathlib import Path
from scripts.e445_diagnostic_delivery import verify

class TestDiagnostic(unittest.TestCase):
    def test_verified_scope_and_explicit_no_audio(self):
        calls=[]
        row={'publish':False,'commercial_approval':False,'scope':'DIAGNOSTIC_ONLY',
             'status':'PRIVATE_TECHNICAL_PASS_PENDING_ART','frames':61,'width':1080,'height':1920,
             'audio':False,'duration_s':61/30,'video_sha256':'a'*64}
        def check(*a,**kw):calls.append((a,kw))
        verify('x',row,digest=lambda p:'a'*64,probe=check)
        self.assertEqual(calls,[(('x',61),{'strict_sar':False,'audio':'forbid'})])
        for change in ({'publish':True},{'commercial_approval':True},{'audio':True},
                       {'duration_s':4},{'video_sha256':'b'*64},{'scope':'INTEGRAL'}):
            with self.assertRaisesRegex(ValueError,'RECEIPT'):
                verify('x',{**row,**change},digest=lambda p:'a'*64,probe=check)
