import copy
import pytest
from src.v4.formatos.ponte_espacial_e397h import compile_plan,SpatialPlanUnavailable
def fixture():
    h='a'*64
    a={'publish':False,'sha256':h,'nodes':['shell','hub','blade'],'provider_metadata':{'slug':'synthetic-asset','license':'CC0-1.0','version':1,'units':'meters','dimensions':{'x':2,'y':3,'z':4},'files':[{'sha256':h,'bytes':100}]}}
    facts=[{'id':'f1','texto':'synthetic fact','fonte':'synthetic fixture'}]
    b={'whole':{'verified':True,'evidence':'fixture','fact_ids':['f1']},'part':{'verified':True,'evidence':'fixture','part':'hub','fact_ids':['f1']},'human':{'verified':True,'evidence':'fixture','part':'shell','reference':'human_scale','fact_ids':['f1']}}
    s={'beats':[{'camera':{'foco':k,'enquadramento':v,'motivo':'fixture'},'fatos':['f1'],'etapa':'fixture','acoes':[]} for k,v in [('whole','geral'),('part','detalhe'),('human','medio')]]}
    return s,facts,a,b
def test_generic_plan():
    s,f,a,b=fixture();p=compile_plan(s,f,a,b,title='fixture')
    assert [x['mode'] for x in p['shots']]==['overview','detail','scale']
    assert p['shots'][1]['part']=='hub' and p['publish'] is False
@pytest.mark.parametrize('case',['missing','unverified','facts','scale','action','timed','license'])
def test_fail_closed(case):
    s,f,a,b=fixture()
    if case=='missing':b['part']['part']='absent'
    if case=='unverified':b['part']['verified']=False
    if case=='facts':s['beats'][0]['fatos']=['unknown']
    if case=='scale':a['provider_metadata']['units']='unknown'
    if case=='action':s['beats'][1]['acoes']=[{'verbo':'revelar_interior'}]
    if case=='timed':
        b['part']['motion']={'part':'hub','axis':[0,0,1],'speed':.4,'children':['blade']}
        s['beats'][1]['acoes']=[{'verbo':'girar','alvo':'part'}]
    if case=='license':a['provider_metadata']['license']='CC-BY-NC'
    with pytest.raises(SpatialPlanUnavailable):compile_plan(s,f,a,b,title='fixture')
def test_continuous_verified_motion():
    s,f,a,b=fixture();b['part']['motion']={'part':'hub','axis':[0,0,1],'speed':.4,'children':['blade']}
    s['beats'][1]['acoes']=[{'verbo':'girar','alvo':'part','continuous':True}]
    assert compile_plan(s,f,a,b,title='fixture')['motion'][0]['part']=='hub'
