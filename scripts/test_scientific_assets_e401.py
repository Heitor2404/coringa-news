import unittest,hashlib,json
from scripts.scientific_assets_e401 import inspect,valid_record,CAT
class ScientificAssets(unittest.TestCase):
 def setUp(self):self.records=json.loads(CAT.read_text())['assets']
 def svg(self,raw):
    r=dict(self.records[1]);r['git_blob']=hashlib.sha1(('blob '+str(len(raw))+'\0').encode()+raw).hexdigest();return r
 def test_catalog(self):
    for r in self.records:valid_record(r)
 def test_svg(self):
    raw=b'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 10 10"><path d="M0 0L10 10" fill="url(#gradient)"/></svg>'
    self.assertEqual(inspect(self.svg(raw),raw)['elements']['path'],1)
 def test_active(self):
    raw=b'<svg xmlns="http://www.w3.org/2000/svg"><script>alert(1)</script></svg>'
    with self.assertRaisesRegex(ValueError,'ACTIVE'):inspect(self.svg(raw),raw)
 def test_external(self):
    raw=b'<svg xmlns="http://www.w3.org/2000/svg"><image href="https://example.com/x"/></svg>'
    with self.assertRaisesRegex(ValueError,'EXTERNAL'):inspect(self.svg(raw),raw)
 def test_bad_hash(self):
    with self.assertRaisesRegex(ValueError,'GIT_BLOB'):inspect(self.records[1],b'<svg/>')
 def test_host(self):
    with self.assertRaisesRegex(ValueError,'SOURCE_HOST'):valid_record(dict(self.records[0],url='https://example.com/a.glb'))
if __name__=='__main__':unittest.main()
