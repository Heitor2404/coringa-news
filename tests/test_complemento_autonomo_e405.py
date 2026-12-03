import pytest
from scripts import complemento_autonomo_e405 as A

def fixture():
    n={'id':'n','necessidade':'lacuna_explicativa','fatos':['f'],'mostrar':'Mostrar camadas de um modelo','lacuna':'Relação conceitual'}
    unit={'fact':'f','text':'A água pode subir no modelo conceitual.','source':'https://example.org/f'}
    c={'id':'case','fatos':[{'id':'f','descricao':unit['text'],'fonte':unit['source']}],'editorial_asset_first':{'schema':A.AF.VERSION,'core_units':['f:1'],'motion_units':['f:1'],'subject_queries':['water model'],'complement_units':{'n':'f:1'}}}
    return {'publish':False,'case':c,'triagem':[n],'cobertura':[{'necessidade_id':'n','estado':'LACUNA_PENDENTE'}]},n,unit

def test_no_new_animation_without_registered_gap():
    r,n,u=fixture()
    assert A.obligations(r,{})==[(n,u,True)]
    assert A.obligations(r,{'n':{}})==[]
    r['cobertura'][0]['estado']='CANDIDATO_PRIVADO_REVISADO'
    assert A.obligations(r,{})==[]
    r['cobertura'][0]['estado']='LACUNA_PENDENTE';n['necessidade']='registro'
    assert A.obligations(r,{})==[]

def test_rejected_pixels_cannot_register(tmp_path):
    r,n,u=fixture();v=tmp_path/'v.mp4';v.write_bytes(b'not an approved film')
    with pytest.raises(ValueError,match='NOT-VERIFIED'):
        A.register(n,u,v,120,{'status':'FAIL'}, {},1)

def test_proposal_must_use_exact_need_and_fact():
    r,n,u=fixture()
    scene={'id':'n','modalidade':'cena_declarativa','beats':[{'fatos':['f'],'acoes':[{'verbo':'fluxo'}]}]}
    a={'scene':scene,'reason':'Relação conceitual não visível diretamente por filmagem externa.'}
    p,frames=A.proposal(n,u,a)
    assert p['fatos']==['f'] and 90<=frames<=240
    scene['beats'][0]['fatos']=['inventado']
    with pytest.raises(ValueError,match='FACTS'):A.proposal(n,u,a)


def test_native_prompt_one_envelope_and_legacy_single_scene():
    r,n,u=fixture()
    assert '"cenas":[' not in A.request(n,u)
    scene={'id':'n','modalidade':'cena_declarativa','justificativa_modalidade':'Relação conceitual não visível diretamente por filmagem externa.','beats':[{'fatos':['f'],'acoes':[{'verbo':'fluxo'}]}]}
    p,_=A.proposal(n,u,{'titulo':'Modelo','cenas':[scene]})
    assert p['scene']==scene
    with pytest.raises(ValueError,match='ENVELOPE'):A.proposal(n,u,{'cenas':[scene,scene]})
    with pytest.raises(ValueError,match='DECLINED'):A.proposal(n,u,{'scene':None,'reason':'Não há base para demonstrar.'})
