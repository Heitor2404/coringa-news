import unittest,copy
from src.v4.formatos.gramatica_espacial_e399 import compile_scene,route_scene,SpatialUnavailable
SHA='a'*64
def fixture():
    p={'schema':'coringa.spatial.passport.inventory.v1','publish':False,'sha256':SHA,'nodes':[{'name':'joint','unique_name':True},{'name':'slider','unique_name':True}]}
    f=[{'id':'f1','texto':'fixture','fonte':'synthetic'}]
    def binding(part,verb,unit):
        return {'asset_sha256':SHA,'verified':True,'evidence':'synthetic fixture','part':part,'fact_ids':['f1'],'visual_capabilities':['destacar'],'motion_capabilities':{verb:{'verified':True,'evidence':'synthetic','space':'parent_local','unit':unit,'axis':[0,0,1],'min':-2,'max':2,'max_rate':2}}}
    b={'a':binding('joint','articular','radian'),'b':binding('slider','transladar','parent_local_unit')}
    def beat(actor,verb,start,end):
        return {'fatos':['f1'],'fala':'fixture narration','camera':{'foco':actor,'enquadramento':'detalhe','motivo':'fixture'},'acoes':[{'alvo':actor,'verbo':verb,'inicio':0,'fim':1,'de':start,'para':end}]}
    s={'beats':[beat('a','articular',0,1),beat('b','transladar',0,.5),beat('a','articular',1,0)]}
    return s,f,p,b,[1.5,2,1]
class Contract(unittest.TestCase):
    def test_variable_duration(self):
        r=compile_scene(*fixture());self.assertEqual(r['duration'],4.5);self.assertEqual(r['tracks'][0]['segments'][1]['start'],3.5);self.assertFalse(r['publish'])
    def test_unknown_part(self):
        x=fixture();x[3]['a']['part']='missing';self.assertEqual(route_scene(*x)['reason'],'PART_MISSING_OR_AMBIGUOUS')
    def test_asset_hash(self):
        x=fixture();x[3]['a']['asset_sha256']='b'*64;self.assertEqual(route_scene(*x)['reason'],'UNREVIEWED_BINDING')
    def test_unverified_motion(self):
        x=fixture();x[3]['a']['motion_capabilities']={};self.assertEqual(route_scene(*x)['reason'],'MOTION_UNVERIFIED')
    def test_out_of_range(self):
        x=fixture();x[0]['beats'][0]['acoes'][0]['para']=3;self.assertEqual(route_scene(*x)['reason'],'MOTION_RANGE')
    def test_rate(self):
        x=fixture();x[4][0]=.2;self.assertEqual(route_scene(*x)['reason'],'MOTION_RATE')
    def test_jump(self):
        x=fixture();x[0]['beats'][2]['acoes'][0]['de']=.5;self.assertEqual(route_scene(*x)['reason'],'DISCONTINUITY')
    def test_overlap(self):
        x=fixture();x[0]['beats'][0]['acoes']*=2;self.assertEqual(route_scene(*x)['reason'],'OVERLAP')
    def test_wrong_fact(self):
        x=fixture();x[0]['beats'][0]['fatos']=['unverified'];self.assertEqual(route_scene(*x)['reason'],'FACTS')
    def test_unsupported(self):
        x=fixture();x[0]['beats'][0]['acoes'][0]['verbo']='deformar';self.assertEqual(route_scene(*x)['route'],'replan_real_media_or_2d')
    def test_camera_focus(self):
        x=fixture();x[0]['beats'][0]['camera']['foco']='b';self.assertEqual(route_scene(*x)['reason'],'FOCUS_NOT_ACTION')
if __name__=='__main__':unittest.main()
