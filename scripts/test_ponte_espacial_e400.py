import copy,json,unittest
from pathlib import Path
from src.v4.formatos.ponte_espacial_e400 import select_and_compile
class Bridge(unittest.TestCase):
    def fixture(self):
        f=json.loads(Path('benchmarks/e400/wind-narrative.json').read_text());r=f['registry'];sha=r['wind_rotor']['asset_sha256']
        c={'passport':{'publish':False,'schema':'coringa.spatial.passport.inventory.v1','sha256':sha,'nodes':[{'name':'rotor','unique_name':True}]},'asset':{'id':'wind','sha256':sha,'commercial_clearance':'pending'},'art':{'id':'wind','title':'WIND','environment':'field','motion':[{}]},'roles':r}
        return f,c
    def test_select(self):
        f,c=self.fixture();bad=copy.deepcopy(c);bad['roles']={}
        r=select_and_compile(f['request'],f['facts'],[bad,c]);self.assertEqual(r['route'],'spatial_candidate');self.assertEqual(r['rejected'][0]['reason'],'ROLE_UNSUPPORTED');self.assertEqual(r['plan']['timeline']['duration'],10);self.assertNotIn('motion',r['plan']);self.assertEqual(len(r['plan']['beats']),3)
    def test_refuse(self):
        f,c=self.fixture();c['roles']['wind_rotor']['motion_capabilities']={}
        r=select_and_compile(f['request'],f['facts'],[c]);self.assertEqual(r['route'],'replan_real_media_or_2d');self.assertEqual(r['rejected'][0]['reason'],'MOTION_UNVERIFIED')
    def test_hash(self):
        f,c=self.fixture();c['asset']['sha256']='0'*64
        self.assertEqual(select_and_compile(f['request'],f['facts'],[c])['route'],'replan_real_media_or_2d')
if __name__=='__main__':unittest.main()
