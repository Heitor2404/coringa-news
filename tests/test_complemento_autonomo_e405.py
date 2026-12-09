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


def test_e406_reconstrucao_de_comportamento_real_e_esquema_rotulado_nunca_registro(tmp_path):
    """A real behaviour may be explained by a labelled schematic (planner adds
    the real-footage anchor and the share limit); the request and the pixel
    review demand an explicit scheme that cannot be mistaken for footage."""
    r,n,u=fixture()
    n.update(reconstrucao_explicativa=True,tipo_lacuna='mecanismo_comportamento',lacuna='Comportamento real sem registro filmado utilizável.')
    assert A.obligations(r,{})==[(n,u,True)]
    q=A.request(n,u)
    assert 'mecanismo_comportamento' in q and 'sem aparência de filmagem' in q
    seen={}
    def ask(prompt,images):
        seen['p']=prompt
        return {k:'PASS' for k in A.RULES}|{'observation':'Esquema com círculos de bolhas e seta de subida, rótulo ESQUEMA CONCEITUAL visível no rodapé.'}
    import subprocess
    v=tmp_path/'v.mp4'
    subprocess.run(['ffmpeg','-v','error','-y','-f','lavfi','-i','color=c=black:s=1080x1920:r=30:d=4','-c:v','libx264','-pix_fmt','yuv420p',str(v)],check=True)
    rev=A.review_pixels(n,u,v,120,ask)
    assert rev['status']=='PASS' and A.CONCEITUAL_RECONSTRUCAO in seen['p'] and A.CONCEITUAL_PADRAO not in seen['p']
    n2=dict(n);n2.pop('reconstrucao_explicativa')
    A.review_pixels(n2,u,v,120,ask)
    assert A.CONCEITUAL_PADRAO in seen['p']


def test_art_direction_prefers_recognizable_supported_shapes_over_generic_boxes():
    _,n,u=fixture()
    prompt=A.request(n,u)
    assert 'catálogo de ícones e contornos' in prompt
    assert 'nunca como substituto automático de um organismo ou máquina reconhecível' in prompt
    assert 'rota ATLAS existente' in prompt
    assert 'não transforme o fato num conjunto de caixas rotuladas' in prompt
