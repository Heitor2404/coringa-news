import copy
from src.v4.formatos import asset_first_e405 as A

def case():
    return {'id':'x','tema':'Ação documentada','fatos':[{'id':'f','descricao':'O animal emerge para respirar.','fonte':'https://example.org/source'}],
            'necessidades':[{'id':'old','fatos':['f']}],'chapters':[{'title':'Ação','needs':['old']}],
            # toy one-sentence fixtures keep the legacy speech rate; the measured
            # documentary rate (E406) is tested in test_planejamento_real_jubartes_e406
            'editorial_asset_first':{'schema':A.VERSION,'core_units':['f:1'],'motion_units':['f:1'],'subject_queries':['animal surfacing'],'taxa_fala_medida':1.85}}

def test_metadata_proposals_cannot_grant_coverage_or_invent_fact():
    c=case();v={'tipo':'video','pagina':'https://example.org/v','titulo':'Animal surfacing'}
    pool=A.inventory([v,{**v,'fonte':'biblioteca_v3'}]);i=next(iter(pool))
    p={'asset':i,'unit':'f:1','subject':'Animal','show':'Mostrar animal emergindo para respirar','evidence':'movimento','role':'acao'}
    items=A.proposals(c,pool,{'options':[p,p,{**p,'unit':'invented'},{**p,'role':'contexto'},{**p,'asset':'invented'}]})
    assert len(items)==1 and items[0]['candidate']['fonte']=='biblioteca_v3'
    assert 'O animal emerge para respirar.' in items[0]['need']['mostrar']
    assert A.proposals(c,{i:{**v,'tipo':'foto'}},{'options':[p]})==[]

def fixture():
    c=case();p={'tipo':'video','pagina':'https://example.org/v','fonte':'commons_video','source_id':'x'}
    ident='af-test';n={'id':ident,'necessidade':'registro','fatos':['f'],'mostrar':'O animal emerge para respirar.','sujeito':'Animal','evidencia_visual':'movimento','papel_visual':'acao','exigir_evidencia_direta':True}
    row={'necessidade_id':ident,'estado':'CANDIDATO_PRIVADO_REVISADO','selecionado':['commons_video','x'],'rodadas':[{'pesquisa':{'candidatos':[p]}}]}
    return c,{'publish':False,'case':c,'triagem':[n],'cobertura':[row],'asset_first':{'schema':A.VERSION,'publish':False,'options':[{'id':ident,'unit':'f:1','page':p['pagina']}]}}

def test_bridge_and_source_sentence_required():
    c,r=fixture()
    def bridge(r,c):return {'af-test':{'kind':'video','cap':3.8,'min':1.4}},{'pronto_para_tts':True,'capacidade_s':3.8,'diagnostico_direcao':{}}
    _,new,_,gate,a=A.choose(r,c,bridge,minimum=2)
    assert a['applied'] and gate['pronto_para_tts'] and new['chapters'][0]['speech']==c['fatos'][0]['descricao']
    assert not A.choose(r,c,bridge,minimum=60)[3]['pronto_para_tts']
    assert c['chapters'][0]['needs']==['old']
    r['cobertura'][0]['estado']='LACUNA_PENDENTE'
    assert not A.choose(r,c,bridge,minimum=2)[3]['pronto_para_tts']

def test_wrong_source_and_core_context_rejected():
    import pytest
    c,r=fixture();r['asset_first']['options'][0]['page']='https://example.org/other'
    with pytest.raises(ValueError,match='ASSET'):A.binding(c,r)
    c,r=fixture();r['triagem'][0]['evidencia_visual']='contexto'
    with pytest.raises(ValueError,match='MOTION'):A.binding(c,r)

def test_real_capacity_combinations_not_fixed_count():
    ch={'a':{'kind':'video','min':3.2,'cap':3.8},'b':{'kind':'video','min':4,'cap':6},'c':{'kind':'photo','min':1.4,'cap':3.8}}
    selected=A.combinations(list(ch),ch,20)
    assert selected and len(selected[3])>=2
    assert A.combinations(['b'],ch,2) is None

def test_all_benchmark_policies_reference_real_source_sentences():
    import json
    from pathlib import Path
    for c in json.loads(Path('benchmarks/e405/validacao_integral_nova.json').read_text())['cases']:
        u=A.units(c);p=c['editorial_asset_first'];n={x['id']:x for x in c['necessidades']}
        for i,k in p['complement_units'].items():
            assert n[i]['fatos']==[u[k]['fact']]


def test_proposal_array_normalized_without_weakening_claim_checks():
    c=case();pool=A.inventory([{'tipo':'video','pagina':'https://example.org/v'}]);i=next(iter(pool))
    p={'asset':i,'unit':'f:1','subject':'Animal','show':'Mostrar animal emergindo para respirar','evidence':'movimento','role':'acao'}
    assert A.proposals(c,pool,[p])==A.proposals(c,pool,{'options':[p]})
    assert A.proposals(c,pool,[{**p,'unit':'invented'}])==[]
    assert A.proposals(c,pool,[])==[]
    import pytest
    with pytest.raises(ValueError,match='E405-AF-JSON'):A.proposals(c,pool,{'unrelated':[]})


def test_identical_invalid_proposal_batches_do_not_repeat():
    c=case();n={'id':'old','necessidade':'registro','fatos':['f'],'pesquisa':{}}
    v={'tipo':'video','pagina':'https://example.org/v'};calls=[]
    def malformed(prompt,images):
        calls.append(prompt);return {'wrong':[]}
    def forbidden(*args):raise AssertionError('unvalidated option')
    r=A.run(c,[n],local=lambda n:[v],search=lambda n:[v],reference=lambda n:[],propose=malformed,inspect=forbidden,prepare=forbidden,can_continue=lambda:True,register_order=forbidden)
    assert len(calls)==1
    assert r['cobertura']==[] and r['asset_first']['options']==[]
    assert r['asset_first']['events'][0]['status']=='PROPOSAL_SCHEMA_FAILED'
    assert r['asset_first']['events'][0]['response_keys']==['wrong']


def test_alternative_title_only_after_real_gate_and_explicit_authorization():
    c,r=fixture()
    c['fatos'].append({'id':'missing','descricao':'O animal caça peixes.','fonte':'https://example.org/source'})
    c['editorial_asset_first']['core_units']=['missing:1']
    c['editorial_asset_first']['authorized_angles']=[{'title':'Como o animal respira?','core_units':['f:1'],'allowed_units':['f:1']}]
    def bridge(r,c):return {'af-test':{'kind':'video','cap':3.8,'min':1.4}},{'pronto_para_tts':True,'capacidade_s':3.8,'diagnostico_direcao':{}}
    assert not A.choose(r,c,bridge,minimum=2,allow_alternative=False)[4]['applied']
    _,new,_,gate,a=A.choose(r,c,bridge,minimum=2)
    assert gate['pronto_para_tts'] and a['angle_selected'] and new['tema']=='Como o animal respira?'
    assert c['tema']=='Ação documentada' and r['case']['tema']=='Ação documentada'
    assert not A.choose(r,c,bridge,minimum=60)[4]['applied']
    c['editorial_asset_first'].pop('authorized_angles')
    assert not A.choose(r,c,bridge,minimum=2)[4]['applied']


def test_core_temporal_refinement_revisits_only_new_observations(monkeypatch):
    from src.v4.formatos import diretor_visual_e202 as D
    monkeypatch.setattr(D,'triagem_documental',lambda needs,*args,**kwargs:needs)
    c=case();n={'id':'old','necessidade':'registro','fatos':['f'],'pesquisa':{}}
    v={'tipo':'video','pagina':'https://example.org/v','fonte':'commons_video','source_id':'x'};i=next(iter(A.inventory([v])))
    option={'asset':i,'unit':'f:1','subject':'Animal','show':'Mostrar animal emergindo para respirar','evidence':'movimento','role':'acao'}
    calls=[]
    def inspect(c,n):
        calls.append(n['id']);c['revisao_adicional_possivel']=True
        c['janelas']=[{'pacote':{'revisao_id':'only-window'},'decisao':{'estado':'INSUFICIENTE'}}]
        return {'estado':'INSUFICIENTE'}
    r=A.run(c,[n],local=lambda n:[v],search=lambda n:[v],reference=lambda n:[],propose=lambda *args:{'options':[option]},inspect=inspect,prepare=lambda *args:({},{}),can_continue=lambda:True,register_order=lambda *args:None)
    assert len(calls)==2 and r['cobertura'][0]['tentativas']==2
    assert r['cobertura'][0]['estado']=='LACUNA_PENDENTE'
    assert r['asset_first']['events'][-1]['new_observations']==0


def test_unproposed_video_reaches_real_inspector_without_fake_approval(monkeypatch):
    from src.v4.formatos import diretor_visual_e202 as D
    monkeypatch.setattr(D,'triagem_documental',lambda needs,*args,**kwargs:needs)
    c=case();n={'id':'old','necessidade':'registro','fatos':['f'],'sujeito':'Animal','mostrar':'Mostrar animal emergindo para respirar','evidencia_visual':'movimento','papel_visual':'acao','pesquisa':{'consultas_en':['animal surfacing']}}
    v={'tipo':'video','pagina':'https://example.org/v','titulo':'Animal surfacing','fonte':'commons_video','source_id':1}
    calls=[]
    def inspect(c,n):
        calls.append(n['mostrar']);return {'estado':'INSUFICIENTE'}
    r=A.run(c,[n],local=lambda n:[v],search=lambda n:[v],reference=lambda n:[],propose=lambda *args:{'options':[]},inspect=inspect,prepare=lambda *args:({},{}),can_continue=lambda:True,register_order=lambda *args:None)
    assert len(calls)==1 and 'O animal emerge para respirar.' in calls[0]
    assert r['asset_first']['inspected_assets']==1 and r['cobertura'][0]['estado']=='LACUNA_PENDENTE'
    assert not A.choose(r,c,lambda *args:({},{}))[4]['applied']
    assert A.review_hypotheses(c,[n],A.inventory([{**v,'tipo':'foto'}]))==[]



def test_query_echo_does_not_create_relevance_or_action():
    c=case()
    n={'id':'old','necessidade':'registro','fatos':['f'],'sujeito':'Animal','mostrar':'Mostrar animal emergindo para respirar','evidencia_visual':'movimento','papel_visual':'acao','pesquisa':{'consultas_en':['animal surfacing']}}
    v={'tipo':'video','pagina':'https://example.org/v','titulo':'Notre Dame Football','consulta_origem':'animal surfacing'}
    assert not A.metadata_match(c,[n],v)
    assert A.review_hypotheses(c,[n],A.inventory([v]))==[]
    assert A.review_hypotheses(c,[n],A.inventory([{**v,'titulo':'Animal swimming','categories':'Animal surfacing'}]))==[]

def test_pixel_observer_selects_registered_second_sentence_and_never_approves(monkeypatch):
    from src.v4.formatos import diretor_visual_e202 as D
    monkeypatch.setattr(D,'triagem_documental',lambda needs,*args,**kwargs:needs)
    c=case();c['fatos'][0]['descricao']='O animal emerge para respirar. Depois o animal nada.'
    c['editorial_asset_first']['review_units']={'old':'f:2'}
    n={'id':'old','necessidade':'registro','fatos':['f'],'sujeito':'Animal','mostrar':'Mostrar o animal nadando','evidencia_visual':'movimento','papel_visual':'acao','pesquisa':{'consultas_en':['animal swimming']}}
    v={'tipo':'video','pagina':'https://example.org/v','titulo':'Animal swimming','fonte':'commons_video','source_id':1}
    other={**v,'pagina':'https://example.org/other','titulo':'Notre Dame Football','consulta_origem':'animal swimming'}
    calls=[]
    def inspect(c,n):calls.append(n['mostrar']);return {'estado':'INSUFICIENTE'}
    r=A.run(c,[n],local=lambda n:[v,other],search=lambda n:[v,other],reference=lambda n:[],propose=lambda *args:{'options':[]},observe=lambda *args:{'needs':['invented','old']},inspect=inspect,prepare=lambda *args:({},{}),can_continue=lambda:True,register_order=lambda *args:None)
    assert len(calls)==1 and 'Depois o animal nada.' in calls[0] and 'O animal emerge' not in calls[0]
    assert r['asset_first']['pixel_observed_assets']==1 and r['asset_first']['metadata_rejected_assets']==1
    assert r['cobertura'][0]['estado']=='LACUNA_PENDENTE'
    assert not A.choose(r,c,lambda *args:({},{}))[4]['applied']


def test_observer_exact_times_are_hints_bound_to_bytes_and_need():
    c=case();n={'id':'old','necessidade':'registro','fatos':['f'],'sujeito':'Animal','mostrar':'Mostrar animal emergindo para respirar','evidencia_visual':'movimento','papel_visual':'acao','pesquisa':{'consultas_en':['animal surfacing']}}
    v={'tipo':'video','pagina':'https://example.org/v','titulo':'Animal surfacing'}
    aid=next(iter(A.inventory([v])))
    response={'response':{'observations':[{'need':'old','windows':[1]},{'need':'invented','windows':[0]}]},'sha256':'a'*64,'starts_s':[1.,12.,23.],'duration_s':30.}
    items=A.observed_items(c,[n],aid,v,response)
    assert len(items)==1
    x=items[0];meta={'sha256':'a'*64,'duration_s':30.}
    assert A.observation_starts(x['candidate'],x['need'],meta)==[12.]
    assert A.observation_starts(x['candidate'],x['need'],{**meta,'sha256':'b'*64})==[]
    assert A.observation_starts(x['candidate'],{**x['need'],'id':'other'},meta)==[]
    assert A.observed_items(c,[n],aid,v,{**response,'response':{'observations':[{'need':'old','windows':[99]}]}})==[]
    assert A.observed_items(c,[n],aid,v,{**response,'starts_s':[1.,99.,23.]})==[]

def test_native_gap_does_not_count_as_footage():
    c=case();c['editorial_asset_first']['complement_units']={'native':'f:1'}
    tri=[{'id':'native','necessidade':'lacuna_explicativa','mostrar':'Demonstracao conceitual'}]
    result=A.gap_plan(c,tri,{'missing_core_units':['f:1','f:2']})
    assert [r['route'] for r in result]==['NATIVE_PROOF_PENDING','REAL_MEDIA_PENDING']
    assert all(r['coverage_credit'] is False for r in result)


def test_single_director_registered_portfolio_adapts_without_second_acquisition():
    c,r=fixture()
    n=r['triagem'][0];n['id']='old';n['mostrar']='Mostrar o animal emergindo'
    row=r['cobertura'][0];row['necessidade_id']='old'
    c['editorial_asset_first']['review_units']={'old':'f:1'}
    assert A.director_portfolio(c,[n],[row])['options']==[]
    A.bind_director_scope(c,[n])
    r['asset_first']=A.director_portfolio(c,[n],[row])
    assert A.binding(c,r)[3]=={'old':'f:1'}
    def bridge(r,c):return {'old':{'kind':'video','cap':3.8,'min':1.4}},{'pronto_para_tts':True,'capacidade_s':3.8,'diagnostico_direcao':{}}
    _,adapted,_,gate,audit=A.choose(r,c,bridge,minimum=2)
    assert audit['applied'] and gate['pronto_para_tts']
    assert adapted['chapters'][0]['speech']==c['fatos'][0]['descricao']
    row['estado']='LACUNA_PENDENTE'
    r['asset_first']=A.director_portfolio(c,[n],[row])
    assert not A.choose(r,c,bridge,minimum=2)[3]['pronto_para_tts']


def test_single_director_portfolio_cannot_restore_unverified_fact():
    from src.v4 import verificacao_factual_e405 as VF
    from src.v4 import contratos_editoriais_e405 as CE
    c,r=fixture()
    c['chapters']=[{'title':'A','speech':c['fatos'][0]['descricao'],'needs':['af-test']}]
    filtered,_,diag=VF.restringir_relatorio(r,{'afirmacoes':[{'id':'f','estado_verificacao':'EVIDENCIA_INSUFICIENTE'}]})
    assert not filtered['asset_first']['options'] and diag['roteiro_vazio']
    filtered,_,diag=VF.restringir_relatorio(r,{'afirmacoes':[{'id':'f','estado_verificacao':CE.VERIFICADA}]})
    assert len(filtered['asset_first']['options'])==1 and not diag['roteiro_vazio']


def test_director_policy_incomplete_is_rejected_before_acquisition():
    import pytest
    c=case()
    c['editorial_asset_first']={'schema':A.VERSION,'core_units':[],'subject_queries':[]}
    with pytest.raises(ValueError,match='E405-AF-UNITS'):
        A.bind_director_scope(c,[])


def test_independent_later_video_hook_preserves_earlier_core_fact():
    c,r=fixture()
    c['fatos'].insert(0,{'id':'first','descricao':'O animal vive em águas costeiras.','fonte':'https://example.org/source'})
    c['editorial_asset_first']['core_units']=['first:1','f:1']
    c['editorial_asset_first']['complement_units']={'map':'first:1'}
    n={'id':'map','necessidade':'territorio','fatos':['first'],'mostrar':'Localizar águas costeiras','evidencia_visual':'contexto','papel_visual':'localizacao','exigir_evidencia_direta':True}
    r['triagem'].insert(0,n)
    r['cobertura'].insert(0,{'necessidade_id':'map','estado':'DELEGAR_ATLAS','rodadas':[]})
    r['asset_first']['options'].insert(0,{'id':'map','unit':'first:1','page':None})
    c['necessidades'].append(n)
    c['chapters'].insert(0,{'title':'Localização','needs':['map']})
    def bridge(rep,case):
        choices={'map':{'kind':'atlas_map','cap':2.5,'min':2.5},'af-test':{'kind':'video','cap':3.8,'min':1.4}}
        out={i:choices[i] for ch in case['chapters'] for i in ch['needs']}
        return out,{'pronto_para_tts':True,'capacidade_s':sum(x['cap'] for x in out.values()),'diagnostico_direcao':{}}
    _,new,_,gate,a=A.choose(r,c,bridge,minimum=2)
    assert gate['pronto_para_tts'] and a['opening_unit_reordered']=='f:1'
    assert [cl['unit'] for ch in new['chapters'] for cl in ch['claims']]==['f:1','first:1']
    assert a['missing_core_units']==[]


def test_e408_context_support_cannot_displace_independent_proof():
    ch={'context':{'kind':'video','cap':4,'min':1.4,'grau_evidencia':'contexto'},
        'proof':{'kind':'animation_clip','cap':3,'min':2,'grau_evidencia':'direta'}}
    assert A.combinations(['context'],ch,8,prova_ids={'proof'}) is None
    opt=A.combinations(['context','proof'],ch,12,prova_ids={'proof'})
    assert opt is not None and 'proof' in opt[3] and 'context' in opt[3]
    assert A.combinations(['context'],ch,8,prova_ids=None) is not None
