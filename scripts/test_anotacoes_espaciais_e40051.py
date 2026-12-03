import unittest
from scripts.test_anotacoes_espaciais_e4004 import Contract
from src.v4.formatos.anotacoes_espaciais_e40051 import compile_regional
class Region(unittest.TestCase):
 def fixture(self):
    plan,p,facts,r=Contract().fixture()
    p['nodes'].extend([{'index':2,'name':'housing','unique_name':True,'parent':None},{'index':3,'name':'surface','unique_name':True,'parent':2},{'index':4,'name':'ref','unique_name':True,'parent':2}])
    plan['timeline']['shots'][0]['part']='housing';plan['beats']=[{'part':'ref'}]
    a=r['items'][0];a.update(kind='callout',part='surface',anchor='surface',region={'reference':'ref','group':'housing','radius_factor':3,'evidence':'fixture'})
    return plan,p,facts,r
 def test_accept(self):self.assertEqual(compile_regional(*self.fixture())[0]['region']['reference'],'ref')
 def test_reject_wrong_group(self):
    x=self.fixture();x[3]['items'][0]['region']['group']='rotor'
    with self.assertRaisesRegex(ValueError,'REGION_UNVERIFIED'):compile_regional(*x)
 def test_reject_wrong_focus(self):
    x=self.fixture();x[0]['beats'][0]['part']='surface'
    with self.assertRaisesRegex(ValueError,'REGION_UNVERIFIED'):compile_regional(*x)
if __name__=='__main__':unittest.main()
