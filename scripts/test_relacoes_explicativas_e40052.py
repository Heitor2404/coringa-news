import unittest,copy
from src.v4.formatos.relacoes_explicativas_e40052 import compile_relations
class TestRelations(unittest.TestCase):
 def fixture(self):
    sha='a'*64
    p={'sha256':sha,'nodes':[{'index':0,'name':'group','unique_name':True,'parent':None},{'index':1,'name':'a','unique_name':True,'parent':0},{'index':2,'name':'b','unique_name':True,'parent':0}]}
    plan={'timeline':{'asset_sha256':sha,'shots':[{'start':0,'end':2,'fact_ids':['f']}]}}
    facts=[{'id':'f','texto':'fixture','fonte':'fixture'}]
    item={'id':'r','kind':'flow','representation':'schematic','shot':0,'start_frame':3,'end_frame':57,'fact_id':'f','label':'FLUXO','evidence':'synthetic','anchors':[{'part':'group','mesh':'a','local':[0,0,0]},{'part':'group','mesh':'b','local':[0,0,0]}]}
    return plan,p,facts,[item]
 def test_flow(self):self.assertEqual(compile_relations(*self.fixture())[0]['kind'],'flow')
 def test_no_invented_physics(self):
    x=self.fixture();x[3][0]['representation']='measured'
    with self.assertRaisesRegex(ValueError,'PHYSICS'):compile_relations(*x)
 def test_unknown(self):
    x=self.fixture();x[3][0]['anchors'][1]['mesh']='missing'
    with self.assertRaisesRegex(ValueError,'ANCHOR'):compile_relations(*x)
 def test_time(self):
    x=self.fixture();x[3][0]['end_frame']=61
    with self.assertRaisesRegex(ValueError,'TIME'):compile_relations(*x)
 def test_dimension(self):
    x=self.fixture();x[3][0].update(kind='dimension',representation='verified_measurement',value=2,unit='m')
    with self.assertRaisesRegex(ValueError,'MEASUREMENT'):compile_relations(*x)
    x[3][0]['measurement_source']='fixture'
    self.assertEqual(compile_relations(*x)[0]['value'],2)
if __name__=='__main__':unittest.main()
