import pytest
from scripts import complemento_autonomo_e405 as A

@pytest.fixture
def mecanica_nativa(monkeypatch):
    """E426: exercita só a mecânica (contas, reuso, recusas). A política real segue em quarentena e é testada à parte."""
    from src.v4.formatos import politica_animacao as PA
    monkeypatch.setattr(PA,'native_generation_allowed',lambda:True);monkeypatch.setattr(PA,'quarantined',lambda *a,**k:False)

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


def _art_reuse_fixture(tmp_path,monkeypatch,*,passes=True):
    import hashlib,json
    r,n,u=fixture()
    v=tmp_path/'portrait.mp4';v.write_bytes(b'preserved clip fixture')
    digest=A.sha(v);key='native_e405_'+digest[:24]
    p={'renderer':key,'local_source':str(v),'sha256':digest,'necessidade_id':n['id'],'revisao_id':'prior'}
    entry={'frames':120,'reference_sha256':digest}
    monkeypatch.setitem(A.PA.POLICY['external_candidates'],key,entry)
    monkeypatch.setattr(A.E,'source_path',lambda src:A.Path(src))
    monkeypatch.setattr(A.E,'entrega',lambda *a,**k:{})
    monkeypatch.setattr(A,'technical',lambda *a:{'sha256':digest})
    review={'publish':False,'review_version':A.ART_REVIEW_VERSION,'sha256':digest,
        'need_id':n['id'],'fact':u['text'],'source':u['source'],'status':'PASS' if passes else 'FAIL',
        'rules':{k:('FAIL' if k=='quality' and not passes else 'PASS') for k in A.RULES},
        'observation':'O agente move água de modo reconhecível; revisão de composição e mecanismo.'}
    calls=[]
    def review_fn(*args):calls.append(1);return review.copy()
    monkeypatch.setattr(A,'review_pixels',review_fn)
    return r,n,u,v,p,review,calls

def test_old_native_revalidated_once_then_reused_without_new_review(tmp_path,monkeypatch,mecanica_nativa):
    r,n,u,v,p,review,calls=_art_reuse_fixture(tmp_path,monkeypatch)
    kept,audit=A.revalidar_arte_reutilizada(r,{n['id']:p},tmp_path)
    assert calls==[1] and audit[0]['status']=='REUSO_REVISADO_SEM_RENDER'
    assert kept[n['id']]['sha256']==p['sha256'] and A.art_review_current(kept[n['id']],n,u,v)
    same,audit=A.revalidar_arte_reutilizada(r,kept,tmp_path)
    assert same==kept and calls==[1] and audit[0]['status']=='REUSO_ARTISTICO_ATUAL'
    assert (tmp_path/'complementos-autonomos'/n['id']/'proof.json').is_file()
    bad={**kept[n['id']],'revisao_id':'tampered'}
    assert not A.art_review_current(bad,n,u,v)

def test_rejected_old_native_never_counts_and_original_is_preserved(tmp_path,monkeypatch,mecanica_nativa):
    r,n,u,v,p,review,calls=_art_reuse_fixture(tmp_path,monkeypatch,passes=False)
    kept,audit=A.revalidar_arte_reutilizada(r,{n['id']:p},tmp_path)
    assert not kept and calls==[1] and audit[0]['status']=='REUSO_REPROVADO_ARTISTICAMENTE'
    hist=tmp_path/'complementos-autonomos'/n['id']/'art-review-history'/p['sha256']
    assert (hist/'portrait.mp4').read_bytes()==v.read_bytes()
    assert (hist/'review.json').is_file() and (hist/'prior-packet.json').is_file()

def test_unavailable_review_does_not_trigger_generation_or_accept_old(tmp_path,monkeypatch,mecanica_nativa):
    r,n,u,v,p,review,calls=_art_reuse_fixture(tmp_path,monkeypatch)
    def unavailable(*a):raise RuntimeError('provider unavailable')
    monkeypatch.setattr(A,'review_pixels',unavailable)
    with pytest.raises(RuntimeError,match='provider unavailable'):
        A.revalidar_arte_reutilizada(r,{n['id']:p},tmp_path)
    assert v.is_file()


def test_refusal_not_retried_with_same_capability(tmp_path,monkeypatch,mecanica_nativa):
    r,_,_=fixture()
    monkeypatch.setenv('CORINGA_E405_CANONICAL','1')
    monkeypatch.setenv('CORINGA_SEM_COTA_DOCUMENTAL','1')
    monkeypatch.setenv('CAIXA_TETO_USD','0')
    monkeypatch.setenv('GITHUB_RUN_ID','1')
    calls=[]
    def ask(*args):
        calls.append(1)
        return {'scene':None,'reason':'Não há representação fiel no catálogo atual.'}
    results,audit=A.produce(r,{},tmp_path,ask=ask)
    assert not results and len(calls)==1 and len(audit)==1
    assert audit[0]['categoria']=='RECUSA_DO_MODELO'

def test_malformed_review_retries_same_clip_without_new_design(monkeypatch):
    _,n,u=fixture();calls=[]
    def review(n,u,video,frames,ask):
        calls.append((video,frames))
        if len(calls)==1:raise ValueError('E405-NATIVE-REVIEW-FORMAT')
        return {'status':'PASS'}
    monkeypatch.setattr(A,'review_pixels',review)
    assert A.review_pixels_retry(n,u,'same.mp4',120,None)=={'status':'PASS'}
    assert calls==[('same.mp4',120),('same.mp4',120)]

def test_provider_unavailable_not_artistic_rejection():
    assert A.categoria_falha('RuntimeError: Gemini: 503 UNAVAILABLE')=='RECURSO_PROVEDOR'
    assert A.categoria_falha('ValueError: E405-NATIVE-DECLINED')=='RECUSA_DO_MODELO'


def test_prompt_receives_real_icon_keys(monkeypatch):
    from src.v4.formatos import formas_e202 as F
    monkeypatch.setattr(F,'_icones',lambda:{'whale':[],'water-wave':[],'apple':[]})
    _,n,u=fixture()
    n['pesquisa']={'consultas_en':['whale water wave']}
    p=A.request(n,u)
    assert 'Identificadores reais disponíveis' in p and 'water-wave' in p and 'whale' in p
    assert 'svg_ia' in p


def test_physical_action_rejects_generic_protagonist_before_render(monkeypatch):
    _,n,u=fixture()
    n['reconstrucao_explicativa']=True
    scene={'id':'n','modalidade':'cena_declarativa','atores':[
        {'id':'agent','papel':'protagonista','forma':{'tipo':'primitiva','nome':'recipiente'}},
        {'id':'decor','papel':'contexto','forma':{'tipo':'icone','termos_en':['fish']}}], 
        'beats':[{'fatos':['f'],'acoes':[{'verbo':'mover','alvo':'agent'}]}]}
    answer={'scene':scene,'reason':'Demonstração conceitual da ação física com base na fonte.'}
    with pytest.raises(ValueError,match='E407-NATIVE-UNRECOGNIZABLE'):
        A.proposal(n,u,answer)
    scene['atores'][0]['forma']={'tipo':'icone','termos_en':['physical-agent'],'alternativa':'recipiente'}
    from src.v4.formatos import formas_e202 as F
    monkeypatch.setattr(F,'resolver',lambda f:({'origem':'primitiva'},'icone_ausente_usou_primitiva_declarada'))
    with pytest.raises(ValueError,match='E407-NATIVE-UNRECOGNIZABLE'):
        A.proposal(n,u,answer)
    monkeypatch.setattr(F,'resolver',lambda f:({'origem':'icone'},'ok'))
    assert A.proposal(n,u,answer)[0]['scene']==scene
    scene['beats'][0]['acoes']=[{'verbo':'mover','alvo':'decor'}]
    with pytest.raises(ValueError,match='E407-NATIVE-UNRECOGNIZABLE'):
        A.proposal(n,u,answer)
    n.pop('reconstrucao_explicativa')
    assert A.proposal(n,u,answer)[0]['scene']==scene


def test_bloqueio_anterior_mesmas_entradas_reutilizado_sem_chamada(tmp_path,monkeypatch,mecanica_nativa):
    import json as _j
    r,_,_=fixture()
    for k,v in (('CORINGA_E405_CANONICAL','1'),('CORINGA_SEM_COTA_DOCUMENTAL','1'),('CAIXA_TETO_USD','0'),('GITHUB_RUN_ID','1')):monkeypatch.setenv(k,v)
    calls=[]
    def ask(*args):
        calls.append(1);return {'scene':None,'reason':'Não há representação fiel no catálogo atual.'}
    A.produce(r,{},tmp_path,ask=ask)
    assert len(calls)==1
    for b in (tmp_path/'complementos-autonomos').glob('*/blocked.json'):
        (b.parent/'bloqueio-anterior.json').write_text(b.read_text());b.unlink()
    results,audit=A.produce(r,{},tmp_path,ask=ask)
    assert len(calls)==1 and audit[0].get('reutilizado') is True and not results
    # a changed native engine invalidates the cached decision
    for b in (tmp_path/'complementos-autonomos').glob('*/bloqueio-anterior.json'):
        d=_j.loads(b.read_text());d['versao_nativa']='outra';b.write_text(_j.dumps(d))
    A.produce(r,{},tmp_path,ask=ask)
    assert len(calls)==2
