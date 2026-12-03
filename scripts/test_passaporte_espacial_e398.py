import hashlib,json,struct,unittest
from scripts.passaporte_espacial_e398 import inspect_glb
def fixture(nodes,**kwargs):
    j=json.dumps({'asset':{'version':'2.0'},'nodes':nodes,'meshes':[{'primitives':[]}],**kwargs}).encode()
    j+=b' '*(-len(j)%4)
    b=struct.pack('<4sIIII',b'glTF',2,20+len(j),len(j),0x4e4f534a)+j
    return b,hashlib.sha256(b).hexdigest()
class PassportTests(unittest.TestCase):
    def test_inventory_not_authorization(self):
        p=inspect_glb(*fixture([{'name':'arm','children':[1]},{'name':'arm','mesh':0}]))
        self.assertFalse(p['nodes'][0]['unique_name']);self.assertEqual(p['nodes'][1]['parent'],0)
        self.assertEqual(p['capabilities_verified'],[]);self.assertEqual(p['commercial_clearance'],'pending')
    def test_hash(self):
        b,_=fixture([{'mesh':0}])
        with self.assertRaisesRegex(ValueError,'ASSET_HASH'):inspect_glb(b,'0'*64)
    def test_cycle(self):
        with self.assertRaisesRegex(ValueError,'NODE_CYCLE'):inspect_glb(*fixture([{'children':[1]},{'children':[0]}]))
    def test_duplicate_parent(self):
        with self.assertRaisesRegex(ValueError,'NODE_HIERARCHY'):inspect_glb(*fixture([{'children':[2]},{'children':[2]},{}]))
    def test_external(self):
        with self.assertRaisesRegex(ValueError,'EXTERNAL_RESOURCE'):inspect_glb(*fixture([{'mesh':0}],images=[{'uri':'https://example.org/a'}]))
if __name__=='__main__':unittest.main()
