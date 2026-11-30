import unittest,copy
from src.v4.formatos.anotacoes_espaciais_e4004 import compile_annotations
class Contract(unittest.TestCase):
 def fixture(self):
    sha='a'*64;p={'sha256':sha,'nodes':[{'index':0,'name':'rotor','unique_name':True,'parent':None},{'index':1,'name':'hub','unique_name':True,'parent':0}]}
    plan={'timeline':{'asset_sha256':sha,'shots':[{'start':0,'end':2,'fact_ids':['f']}],'tracks':[{'part':'rotor','channel':'rotation','segments':[{'start':0,'end':2,'from':0,'to':1,'axis':[0,0,1]}]}]}}
    facts=[{'id':'f','texto':'fixture','fonte':'fixture'}]
    r={'asset_sha256':sha,'items':[{'id':'a','kind':'rotation','part':'rotor','anchor':'hub','shot':0,'start_frame':0,'end_frame':60,'fact_id':'f','label':'GIRO','lane':'left','evidence':'fixture'}]}
    return plan,p,facts,r
 def test_direction(self):
    self.assertEqual(compile_annotations(*self.fixture())[0]['sign'],1)
 def test_invalid(self):
    for key,value,code in [('anchor','unknown','TARGET'),('fact_id','unknown','FACT'),('end_frame',61,'TIME'),('evidence','','EVIDENCE')]:
        x=self.fixture();x[3]['items'][0][key]=value
        with self.assertRaisesRegex(ValueError,code):compile_annotations(*x)
 def test_no_motion(self):
    x=self.fixture();x[0]['timeline']['tracks']=[]
    with self.assertRaisesRegex(ValueError,'MOTION'):compile_annotations(*x)
 def test_overlap(self):
    x=self.fixture();a=copy.deepcopy(x[3]['items'][0]);a['id']='b';x[3]['items'].append(a)
    with self.assertRaisesRegex(ValueError,'COLLISION'):compile_annotations(*x)
 def test_hash(self):
    x=self.fixture();x[3]['asset_sha256']='b'*64
    with self.assertRaisesRegex(ValueError,'HASH'):compile_annotations(*x)
if __name__=='__main__':unittest.main()
