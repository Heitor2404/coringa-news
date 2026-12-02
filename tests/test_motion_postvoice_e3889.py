import copy,hashlib
from src.v4.formatos.motion_postvoice_e3889 import preparar_alternativa,measured_anchor
from src.v4.formatos.motion_intake_e3888 import integrar
import json
from pathlib import Path
E342=json.loads(Path('benchmarks/e342/dados.json').read_text())['entries']
def sample():
    r=E342[0]
    f={'id':'f','fonte':r['source_url'],'quantitative_review':{'schema':'coringa.fact.quantity.review.private.v1','publish':False,'reviewed':True,'fact_id':'f','relevance':'central','source_url':r['source_url'],'source_sha256':r['sha256'],'source_date':r['source_date'],'statement':r['source_statement'],'review_id':'benchmarks/e342/dados.json#c3-2','measurement':{'kind':'range','title':'VELOCIDADE DA LAVA','scope':r['scope'],'unit':'km/h','qualifier':'approx','values':[{'label':'mínimo','value':21},{'label':'máximo','value':26}]}}}
    n={'id':'n','fatos':['f'],'necessidade':'explicacao_quantitativa','papel_visual':'quantificacao','exigir_evidencia_direta':False,'evidencia_visual':'estatica','mostrar':'explicar magnitude'}
    plan={'publicar':False,'shots':[{'id':'n','start':0,'end':4,'type':'video'}],'necessidades_direcao':[{'id':'n','fatos':['f'],'mostrar':'explicar magnitude','papel_visual':'quantificacao','evidencia_visual':'estatica'}]}
    return {'fatos':[f],'necessidades':[n]},plan



def fixture(tmp):
    # Explicit synthetic bytes and timing for contract testing, not media proof.
    def asset(folder,ext,data):
        h=hashlib.sha256(data).hexdigest();p=tmp/folder/(h+ext);p.parent.mkdir(exist_ok=True);p.write_bytes(data)
        return str(p.relative_to(tmp)),h
    v,h=asset('film_editorial','.mp4',b'synthetic contextual fixture')
    audio,_=asset('e202','.wav',b'synthetic measured timing fixture')
    c,p=sample();c['motion_private_alternatives']=True
    r=c['fatos'][0]['quantitative_review'];r.update(source_sha256=h,review_id='SYNTHETIC_CONTRACT_ONLY',anchor_phrase=['VINTE','QUILOMETROS'],anchor_word_index=0)
    p['shots'][0].update(evidence='representative')
    p=integrar(c,p)
    s={**p['shots'][0],'asset':v,'source_display':'Fixture','source_in_seconds':0,'source_dimensions':[3300,2550]}
    words=[{'w':'VINTE','s':.7,'e':.9},{'w':'QUILOMETROS','s':.9,'e':1.2}]
    props={'preview':True,'private_review_only':True,'documentary_media_preview':True,'documentary_caption_origin':'PALAVRAS_MEDIDAS','scene_narration_asset':audio,'duracao':4,'shots':[s],'documentary_captions':[{'start':.7,'end':1.2,'words':[{'w':'VINTE'},{'w':'QUILOMETROS'}]}]}
    return c,p,props,words

def test_measured_private_alternative_keeps_canonical(tmp_path):
    c,p,props,w=fixture(tmp_path);before=copy.deepcopy(props)
    alt,report=preparar_alternativa(c,p,props,w,{'ok':True},tmp_path)
    assert props==before and alt['documentary_captions']==before['documentary_captions'] and alt['scene_narration_asset']==before['scene_narration_asset']
    s=alt['shots'][0];assert s['documentary_chart_trial']['shape']=='interval' and s['documentary_chart_anchor']['at']==.7
    assert s['documentary_chart_context']['asset']==before['shots'][0]['asset']
    assert report['render_authorized'] is False and report['semantic_review_reperformed'] is False
def test_no_audio_sync_or_permission_no_alternative(tmp_path):
    c,p,props,w=fixture(tmp_path)
    assert preparar_alternativa(c,p,props,w,{'ok':False},tmp_path)[0] is None
    c['motion_private_alternatives']=False
    assert preparar_alternativa(c,p,props,w,{'ok':True},tmp_path)[0] is None
def test_protected_literal_or_existing_lane(tmp_path):
    c,p,props,w=fixture(tmp_path)
    props['shots'][0]['evidence']='literal'
    assert preparar_alternativa(c,p,props,w,{'ok':True},tmp_path)[0] is None
    props['shots'][0].update(evidence='representative',documentary_reported_fact={})
    assert preparar_alternativa(c,p,props,w,{'ok':True},tmp_path)[0] is None
def test_source_changed_or_phrase_ambiguous(tmp_path):
    c,p,props,w=fixture(tmp_path)
    dup=w+[{'w':'VINTE','s':1.5,'e':1.7},{'w':'QUILOMETROS','s':1.7,'e':2}]
    assert preparar_alternativa(c,p,props,dup,{'ok':True},tmp_path)[0] is None
    (tmp_path/props['shots'][0]['asset']).write_bytes(b'changed')
    assert preparar_alternativa(c,p,props,w,{'ok':True},tmp_path)[0] is None
def test_timing_guard(tmp_path):
    c,p,props,w=fixture(tmp_path)
    w=[{'w':'VINTE','s':.1,'e':.2},{'w':'QUILOMETROS','s':.2,'e':.3}]
    assert preparar_alternativa(c,p,props,w,{'ok':True},tmp_path)[0] is None


def test_canonical_taiwan_style_does_not_block_contextual_chart(tmp_path):
    c,p,props,w=fixture(tmp_path)
    s=props['shots'][0]
    s.update(documentary_taiwan_typography_trial=True,documentary_clean_credit={'placement':'POST_DESCRIPTION'},documentary_overlay_trial=60)
    c.pop('motion_private_alternatives')
    assert preparar_alternativa(c,p,props,w,{'ok':True},tmp_path)[0] is not None
    s['documentary_roi_points']=[{'at':0,'bbox':[0,0,1,1]}]
    assert preparar_alternativa(c,p,props,w,{'ok':True},tmp_path)[0] is None


def test_motion_candidate_has_separate_source_bound_manifest(tmp_path):
    import pytest
    from src.v4.formatos.aderencia_motor_e405 import VERSION
    from src.v4.formatos.motion_postvoice_e3889 import identidade_alternativa
    c,p,props,w=fixture(tmp_path)
    props['documentary_contract_version']=VERSION
    identity={'publish':False,'routes':[{'id':'n','type':'video','route':'TAIWAN_MEDIA',
        'placement':'POST_DESCRIPTION','credit':'Fixture','page':'https://example.org/context'}]}
    alt,report=preparar_alternativa(c,p,props,w,{'ok':True},tmp_path)
    original=copy.deepcopy(identity);before=copy.deepcopy(props)
    manifest=identidade_alternativa(props,alt,identity,report)
    row=manifest['routes'][0]
    assert row['route']=='NATIVE_CHART_ALTERNATIVE' and row['type']=='photo'
    assert row['context_sha256']==alt['shots'][0]['documentary_chart_context']['sha256']
    assert row['quantitative_source']==alt['shots'][0]['documentary_chart_trial']['source']['url']
    assert not manifest['render_authorized'] and identity==original and props==before
    bad=copy.deepcopy(alt);bad['shots'][0]['end']=3.9
    with pytest.raises(ValueError,match='SOURCE-OR-TIMING'):identidade_alternativa(props,bad,identity,report)
    bad=copy.deepcopy(alt);bad['documentary_captions']=[]
    with pytest.raises(ValueError,match='FILM-DIVERGENCE'):identidade_alternativa(props,bad,identity,report)
    identity['routes'][0]['placement']='ON_SCREEN'
    with pytest.raises(ValueError,match='SOURCE-OR-TIMING'):identidade_alternativa(props,alt,identity,report)


def test_motion_alternative_requires_measured_chart_and_context(tmp_path):
    from src.v4.formatos.aderencia_motor_e405 import VERSION,fiscalizar_cenas
    from src.v4.formatos.motion_postvoice_e3889 import identidade_alternativa
    c,p,props,w=fixture(tmp_path)
    props['documentary_contract_version']=VERSION
    identity={'publish':False,'routes':[{'id':'n','type':'video','route':'TAIWAN_MEDIA',
        'placement':'POST_DESCRIPTION','credit':'Fixture','page':'https://example.org/context'}]}
    alt,report=preparar_alternativa(c,p,props,w,{'ok':True},tmp_path)
    manifest=identidade_alternativa(props,alt,identity,report)
    s=alt['shots'][0];context=s['documentary_chart_context']
    q=[{'shot':'n','role':'subtitle','safeTrialStatus':'E3885_TAIWAN_CHART_PENDING','fits':True,'font':60}]
    chart={'shot':'n','at':1.1,'claim':s['documentary_chart_trial'],'relation':None,'fit':True,'rect':[36,450,1044,1248],'opacity':1,'progress':1,'ink':[.04,.04,.92,.9]}
    ctx={'shot':'n','at':.2,'asset':context['asset'],'kind':context['kind'],'opacity':1,'media':[0,450,1080,450+1080*2550/3300]}
    def check(charts,contexts):
        return fiscalizar_cenas(alt,manifest,q,[],([{**chart,'at':.95,'progress':.1}]+charts) if charts else [],contexts)['status']
    assert check([chart],[ctx])=='PENDING'
    assert check([],[ctx])=='FAIL'
    assert check([chart],[])=='FAIL'
    for delta in ({'at':.1},{'fit':False},{'claim':{}},{'opacity':.1},{'shot':'unknown'}):
        assert check([{**chart,**delta}],[ctx])=='FAIL'
    assert check([chart],[{**ctx,'asset':'other'}])=='FAIL'
    assert check([chart],[{**ctx,'at':1.0}])=='FAIL'
    assert check([chart],[{**ctx,'media':[110,505,970,1170]}])=='FAIL'
    assert check([{**chart,'rect':[66,505,905,1170]}],[ctx])=='FAIL'
    for delta in ({'ink':[.2,.2,.2,.2]},{'ink':[.5,0,.9,.8]},{'ink':None},{'progress':.5}):
        assert check([{**chart,**delta}],[ctx])=='FAIL'

def test_portrait_context_is_preserved_and_undersized_probe_rejected(tmp_path):
    from src.v4.formatos.aderencia_motor_e405 import VERSION,maximum_integral_rect
    c,p,props,w=fixture(tmp_path);props['documentary_contract_version']=VERSION
    props['shots'][0]['source_dimensions']=[720,1280]
    alt,report=preparar_alternativa(c,p,props,w,{'ok':True},tmp_path)
    assert alt is None and report['rows'][0]['reason']=='PRESERVE_PORTRAIT_OR_UNKNOWN_CONTEXT'
    for dims in ([1920,1080],[3300,2550],[1500,1500],[4000,1000]):
        a=maximum_integral_rect(dims)
        assert abs((a[2]-a[0])/(a[3]-a[1])-dims[0]/dims[1])<1e-8
        assert a[2]-a[0]>=1079.99 or a[3]-a[1]>=897.99
        assert a[3]<=1348.001


def test_contextual_transition_preserves_reviewed_progression_and_requires_real_alternative():
    import pytest
    from src.v4.formatos.motion_postvoice_e3889 import contexto_de_revelacao,confirmar_marco_alternativo
    from src.v4.formatos.fiscal_progressao import verificar
    h='a'*64
    media={'expected_sha256':h,'width':3300,'height':2550}
    shot={'id':'n','type':'photo','asset':'m','start':0.,'end':3.8,'photo_framing':'integral','lead':'CONTEXTO',
          'cues':[{'at':.2,'label':'CONTEXTO'},{'at':1.6,'label':'ÁREA MEDIDA'}],
          'static_fact_reveal':{'schema':'coringa.static.reveal.private.v1','publicar':False,'shot':'n','sha256':h,
              'review_ref':'fixture-reviewed','observation':'Synthetic fixture for verifying a reviewed factual milestone only.',
              'at':1.6,'label':'ÁREA MEDIDA','bbox':[.2,.2,.5,.5]}}
    before=copy.deepcopy(shot)
    context,old=contexto_de_revelacao(shot,media)
    assert shot==before and 'static_fact_reveal' not in context and context['cues']==before['cues']
    assert verificar([context],{'m':media})==[]
    bad=copy.deepcopy(context);bad['cues']=bad['cues'][:1]
    assert verificar([bad],{'m':media})[0]['codigo']=='F-SEM-PROGRESSAO-INFORMACIONAL'
    alt={'shots':[{'id':'n','start':0.,'end':3.8,'graphic_original':True,'documentary_chart_trial':{'shape':'area'},
                   'documentary_chart_anchor':{'at':1.57},'documentary_chart_context':{'sha256':h}}]}
    report={'alternative_scenes':['n']}
    assert confirmar_marco_alternativo(context,old,alt,report)['status']=='BOUND_NOT_RENDERED'
    with pytest.raises(ValueError,match='MARCO-AUSENTE'):confirmar_marco_alternativo(context,old,alt,{'alternative_scenes':[]})
    with pytest.raises(ValueError,match='MARCO-DIVERGENTE'):confirmar_marco_alternativo(bad,old,alt,report)
    alt['shots'][0]['documentary_chart_anchor']['at']=.4
    with pytest.raises(ValueError,match='MARCO-DIVERGENTE'):confirmar_marco_alternativo(context,old,alt,report)

def test_adjacent_quantity_bound_to_preserved_full_context(tmp_path):
    from src.v4.formatos.aderencia_motor_e405 import VERSION,contextual_fact_rect,fiscalizar_cenas,maximum_integral_rect
    from src.v4.formatos.motion_postvoice_e3889 import identidade_alternativa
    c,p,props,w=fixture(tmp_path)
    props['documentary_contract_version']=VERSION
    props['shots'][0]['source_dimensions']=[1920,1080]
    identity={'publish':False,'routes':[{'id':'n','type':'video','route':'TAIWAN_MEDIA','placement':'POST_DESCRIPTION','credit':'Fixture','page':'https://example.org/context'}]}
    alt,report=preparar_alternativa(c,p,props,w,{'ok':True},tmp_path)
    m=identidade_alternativa(props,alt,identity,report)
    s=alt['shots'][0];ctx=s['documentary_chart_context'];claim=s['documentary_chart_trial']
    rect=contextual_fact_rect([1920,1080],claim)
    assert rect==[576,1065,996,1245] and ctx['presentation']=={'mode':'ADJACENT','rect':rect}
    assert contextual_fact_rect([3300,2550],claim) is None
    assert contextual_fact_rect([1920,1080],claim,{'role':'total'}) is None
    q=[{'shot':'n','role':'subtitle','safeTrialStatus':'E3885_TAIWAN_CHART_PENDING','fits':True,'font':60}]
    chart={'shot':'n','at':1.6,'claim':claim,'relation':None,'fit':True,'rect':rect,'opacity':1,'progress':1,'ink':[.04,.04,.92,.8],'presentation':'ADJACENT','value_font':50,'scope_font':24}
    start={'shot':'n','at':.2,'asset':ctx['asset'],'kind':ctx['kind'],'opacity':1,'media':maximum_integral_rect([1920,1080])}
    end={**start,'at':3.97}
    def check(last,contexts):return fiscalizar_cenas(alt,m,q,[],[{**chart,'at':.8,'progress':.1},last],contexts)['status']
    assert check(chart,[start,end])=='PENDING'
    assert check(chart,[start])=='FAIL'
    assert check(chart,[start,{**end,'opacity':.2}])=='FAIL'
    assert check({**chart,'rect':[36,450,456,630]},[start,end])=='FAIL'
    assert check({**chart,'value_font':30},[start,end])=='FAIL'
    from src.v4.formatos.direcao_short_e306 import direcao_integral
    assert direcao_integral({'duracao':60,'shots':alt['shots']},identity=m,chart_probes=[{**chart,'progress':.1},chart])['status']=='FAIL'

def test_attached_geometry_requires_source_bound_review_and_preserves_crop():
    from src.v4.formatos.aderencia_motor_e405 import attached_quantity_layout
    h='a'*64
    claim={'fixture':False,'shape':'interval'}
    review={'schema':'coringa.motion.attached.review.v1','publish':False,'sha256':h,'review_ref':'fixture',
        'crop':[0,0,.5625,1],'target':[.27,.32,.47,.61],'slot':[.035,.17,.24,.31],
        'protected':[[.05,.88,.13,.96],[.24,.32,.54,1]],'label':'Dado documentado'}
    out=attached_quantity_layout([1920,1080],review,h,claim)
    assert out['mode']=='OVER_MEDIA_ATTACHED' and out['media']==[0,280,1080,1360]
    assert attached_quantity_layout([1920,1080],review,'b'*64,claim) is None
    assert attached_quantity_layout([1920,1080],{**review,'slot':[.3,.4,.5,.6]},h,claim) is None
    assert attached_quantity_layout([1920,1080],{**review,'crop':[.2,0,.7625,1]},h,claim) is None
    assert attached_quantity_layout([1920,1080],{**review,'target':None},h,claim) is None
    assert attached_quantity_layout([1920,1080],review,h,claim,{'role':'total'}) is None

def test_balanced_trial_allows_caption_overlay_but_protects_target_and_source_crop():
    from src.v4.formatos.aderencia_motor_e405 import attached_quantity_layout
    h='a'*64
    claim={'fixture':False,'shape':'interval'}
    review={'schema':'coringa.motion.attached.review.v1','publish':False,'sha256':h,'review_ref':'fixture',
        'composition':'BALANCED_PRIVATE_CANDIDATE','crop':[.135,0,.51,1],'target':[.27,.32,.47,.61],
        'slot':[.14,.54,.265,.67],'protected':[[.27,.32,.47,.61]],'crop_only':[[.24,.32,.50,1]],'label':'Dado documentado'}
    out=attached_quantity_layout([1920,1080],review,h,claim)
    assert out['composition']=='BALANCED_PRIVATE_CANDIDATE'
    assert out['media']==[0,100,1080,1720]
    assert out['rect'][2]-out['rect'][0]>=320
    assert attached_quantity_layout([1920,1080],{**review,'crop_only':[[0,0,.1,1]]},h,claim) is None
    assert attached_quantity_layout([1920,1080],{**review,'slot':[.14,.17,.265,.30]},h,claim) is None
    assert attached_quantity_layout([1920,1080],{**review,'slot':[.14,.85,.265,.97]},h,claim) is None


def test_approved_composition_selects_largest_safe_reviewed_geometry_across_topics():
    from src.v4.formatos.aderencia_motor_e405 import select_attached_quantity_layout,attached_reveal_at
    h='a'*64
    claim={'fixture':False,'shape':'interval'}
    review={'schema':'coringa.motion.attached.review.v1','publish':False,'sha256':h,'review_ref':'fixture',
        'crop_candidates':[[0,0,1,1],[.135,0,.51,1],[.2,0,.51640625,1]],
        'target':[.27,.32,.47,.61],'slot_candidates':[[.14,.54,.265,.67],[.3,.4,.5,.6],[.14,.17,.265,.30]],
        'protected':[[.27,.32,.47,.61]],'crop_only':[[.24,.32,.50,1]],'label':'Dado documentado'}
    result=select_attached_quantity_layout([1920,1080],review,h,claim)
    assert result['media']==[0,100,1080,1720]
    assert result['crop']==[.135,0,.51,1]
    assert result['composition']=='BALANCED_PRIVATE_CANDIDATE'
    assert abs(attached_reveal_at({'at':1.6},result)-.95)<1e-8
    assert attached_reveal_at({'at':.4},result)==.35
    assert attached_reveal_at({'at':1.6},None)==1.6
    assert select_attached_quantity_layout([1920,1080],review,'b'*64,claim) is None
    # Synthetic vertical geometry applicable to biological or engineering footage:
    # same rules, no crop or topic dispatch.
    portrait={'schema':'coringa.motion.attached.review.v1','publish':False,'sha256':h,'review_ref':'synthetic geometry',
        'target':[.1,.35,.35,.48],'slot_candidates':[[.45,.43,.82,.54],[.15,.37,.5,.49]],
        'protected':[[.1,.35,.35,.48]],'label':'Medida documentada'}
    a=select_attached_quantity_layout([1080,1920],portrait,h,{'fixture':False,'shape':'scalar'})
    assert a['media']==[0,0,1080,1920] and a['crop']==[0,0,1,1]
    assert select_attached_quantity_layout([1080,1920],{**portrait,'slot_candidates':[[.15,.37,.5,.49]]},h,claim) is None


def test_director_generates_safe_positions_and_fiscal_rechecks_best_choice(tmp_path):
    from src.v4.formatos.aderencia_motor_e405 import VERSION,select_attached_quantity_layout,fiscalizar_cenas
    from src.v4.formatos.motion_postvoice_e3889 import identidade_alternativa,selecionar_ancorados_aprovados
    from src.v4.formatos.direcao_short_e306 import diagnosticar
    c,p,props,w=fixture(tmp_path)
    props['documentary_contract_version']=VERSION
    props['shots'][0]['source_dimensions']=[1080,1920]
    sha=c['fatos'][0]['quantitative_review']['source_sha256']
    review={'schema':'coringa.motion.attached.review.v1','publish':False,'sha256':sha,'review_ref':'synthetic geometry',
        'target':[.1,.35,.35,.48],'protected':[[.1,.35,.35,.48]],'overlay_safe_regions':[[.45,.43,.85,.56]],'label':'Medida documentada'}
    c['fatos'][0]['quantitative_review']['visual_attachment_review']=review
    p=integrar(c,p)
    task=diagnosticar(p)['motion_attachment_tasks'][0]
    assert task['id']=='n' and task['authorize_vision'] is False
    alt,report=preparar_alternativa(c,p,props,w,{'ok':True},tmp_path)
    identity={'publish':False,'routes':[{'id':'n','type':'video','route':'TAIWAN_MEDIA','placement':'POST_DESCRIPTION','credit':'Fixture','page':'https://example.org/context'}]}
    selected,manifest=selecionar_ancorados_aprovados(props,alt,identity,report)
    shot=selected['shots'][0];ctx=shot['documentary_chart_context'];claim=shot['documentary_chart_trial'];layout=ctx['presentation']
    assert layout['media']==[0,0,1080,1920] and layout['selection_count']>1
    assert select_attached_quantity_layout([1080,1920],{**review,'overlay_safe_regions':[[.12,.36,.3,.45]]},sha,claim) is None
    q=[{'shot':'n','role':'subtitle','safeTrialStatus':'E3885_TAIWAN_CHART_PENDING','fits':True,'font':60}]
    chart={'shot':'n','at':.35,'claim':claim,'relation':None,'fit':True,'rect':layout['rect'],'opacity':1,'progress':0,'ink':[.04,.04,.92,.8],'presentation':'OVER_MEDIA_ATTACHED','target':layout['target'],'leader':True,'value_font':50,'scope_font':24}
    start={'shot':'n','at':.2,'asset':ctx['asset'],'kind':ctx['kind'],'opacity':1,'media':layout['media']}
    end={**start,'at':3.97}
    def check(first,last,contexts):return fiscalizar_cenas(selected,manifest,q,[],[first,last],contexts)
    final={**chart,'at':1.1,'progress':1}
    result=check(chart,final,[start,end])
    assert result['status']=='PENDING'
    from src.v4.formatos.direcao_short_e306 import direcao_integral
    full={**selected,'duracao':60}
    assert direcao_integral(full,identity=manifest,chart_probes=[chart,final],context_probes=[start,end])['status']=='PENDING'
    assert direcao_integral(full,identity=manifest,chart_probes=[chart,final],context_probes=[start])['status']=='FAIL'

    assert result['scenes'][0]['rules']['ATTACHED_OCCUPATION']['status']=='PASS'
    assert check({**chart,'at':.6},final,[start,end])['status']=='FAIL'
    assert check(chart,final,[start,{**end,'media':[0,0,1080,1000]}])['status']=='FAIL'
    layout['selection_count']+=1
    manifest['routes'][0]['chart_context']['presentation']['selection_count']+=1
    assert check(chart,final,[start,end])['status']=='FAIL'


def test_reuse_assisted_review_without_another_vision_request():
    from src.v4.formatos.revisao_documental import extrair_ancoragem
    from src.v4.formatos.motion_postvoice_e3889 import visual_review_for
    h='a'*64
    need={'id':'n','fatos':['f'],'mostrar':'Estrutura observada'}
    g={'referente':'Estrutura','target':[.1,.35,.35,.48],'protected':[[.1,.35,.35,.48]],'overlay_safe_regions':[[.45,.43,.85,.56]]}
    c={'tipo':'foto','aquisicao':{'sha256':h},'decisao':{'estado':'PERTINENTE_PRIVADO','necessidade_id':'n','revisao_id':'r'},'revisao':{'sha256_origem':h,'necessidade_id':'n','mostrar':need['mostrar'],'revisao_id':'r','pixels_sha256':'b'*64,'resposta':{'veredito':'pertinente','ancoragem_visual':g}}}
    a=extrair_ancoragem(need,c)
    assert a['target']==g['target'] and a['continuous_pixel_review'] is False
    plan={'motion_observed_reviews':{'n':a}}
    assert visual_review_for({},plan,'n','f',{}, {'type':'photo'})==a
    assert visual_review_for({},plan,'n','other',{}, {'type':'photo'}) is None
    assert visual_review_for({},plan,'n','f',{}, {'type':'video','start':0,'end':4}) is None
    c['revisao']['sha256_origem']='c'*64
    assert extrair_ancoragem(need,c) is None
    c['revisao']['sha256_origem']=h
    c['decisao']['evidencia_direta_normalizada']={'bbox':[.2,.2,.6,.6]}
    assert extrair_ancoragem(need,c) is None


def test_single_optional_motion_rollback_preserves_original_source_voice_and_other_scenes(tmp_path):
    from src.v4.formatos.aderencia_motor_e405 import VERSION
    from src.v4.formatos.motion_postvoice_e3889 import selecionar_ancorados_aprovados
    from src.v4.formatos.autocorrecao import restaurar_motion_documental
    c,p,props,w=fixture(tmp_path)
    props['documentary_contract_version']=VERSION
    props['shots'][0]['source_dimensions']=[1080,1920]
    h=c['fatos'][0]['quantitative_review']['source_sha256']
    c['motion_attached_reviews']={'n':{'schema':'coringa.motion.attached.review.v1','publish':False,'sha256':h,'review_ref':'fixture','target':[.1,.35,.35,.48],'protected':[[.1,.35,.35,.48]],'overlay_safe_regions':[[.45,.43,.85,.56]],'label':'Medida documentada'}}
    alt,report=preparar_alternativa(c,p,props,w,{'ok':True},tmp_path)
    identity={'publish':False,'routes':[{'id':'n','type':'video','route':'TAIWAN_MEDIA','placement':'POST_DESCRIPTION','credit':'Fixture','page':'https://example.org/context'}]}
    selected,manifest=selecionar_ancorados_aprovados(props,alt,identity,report)
    fiscal={'publish':False,'status':'FAIL','errors':[],'scenes':[{'id':'n','rules':{'CHART':{'status':'FAIL'}}}]}
    candidate,restored,receipt=restaurar_motion_documental(selected,manifest,props,identity,fiscal)
    assert candidate==props and restored['routes']==identity['routes'] and receipt['attempts']==1
    assert restaurar_motion_documental(selected,manifest,props,identity,{**fiscal,'errors':['UNBOUND_PROBE']})[0] is None
    assert restaurar_motion_documental(selected,manifest,{**props,'scene_narration_asset':'changed'},identity,fiscal)[0] is None
    assert restaurar_motion_documental(candidate,restored,props,identity,fiscal)[0] is None


def test_protected_direct_evidence_accepts_only_same_scene_supplement(tmp_path):
    from src.v4.formatos.aderencia_motor_e405 import VERSION,_supplement,supplement_geometry
    from src.v4.formatos.motion_postvoice_e3889 import preparar_suplementos
    from src.v4.formatos.autocorrecao import restaurar_motion_documental
    c,p,props,w=fixture(tmp_path)
    c['necessidades'][0]['exigir_evidencia_direta']=True
    props['documentary_contract_version']=VERSION
    shot=props['shots'][0]
    shot.update(source_dimensions=[1080,1920],documentary_clean_credit={'placement':'POST_DESCRIPTION'},evidence='literal')
    p['shots'][0]['evidence']='literal'
    h=c['fatos'][0]['quantitative_review']['source_sha256']
    review={'schema':'coringa.motion.attached.review.v1','publish':False,'sha256':h,'review_ref':'synthetic',
            'target':[.1,.35,.35,.48],'protected':[[.1,.35,.35,.48]],
            'overlay_safe_regions':[[.45,.43,.85,.56]],'source_in':0,'reviewed_span':4,'source_dimensions':[1080,1920]}
    c['motion_attached_reviews']={'n':review}
    p=integrar(c,p)
    assert not p['motion_claims'] and len(p['motion_supplement_claims'])==1
    identity={'publish':False,'routes':[{'id':'n','type':'video','route':'TAIWAN_MEDIA','placement':'POST_DESCRIPTION','credit':'Fixture','page':'https://example.org/context'}]}
    candidate,manifest,report=preparar_suplementos(c,p,props,identity,w,{'ok':True},tmp_path)
    assert report['applied_private_scenes']==['n']
    s=candidate['shots'][0];v=s['documentary_motion_supplement'];g=v['geometry']
    assert {k:x for k,x in s.items() if k!='documentary_motion_supplement'}==shot
    assert manifest['routes'][0]['route']=='TAIWAN_MEDIA'
    assert candidate['scene_narration_asset']==props['scene_narration_asset']
    cp={'shot':'n','at':.2,'asset':v['asset'],'kind':'video','opacity':1,'media':g['media']}
    mp={'shot':'n','at':.35,'claim':v['claim'],'rect':g['rect'],'target':g['target'],'fit':True,'leader':True,
        'progress':0,'ink':[.04,.04,.92,.8],'value_font':50,'scope_font':24}
    probes=[mp,{**mp,'at':1,'progress':1},{**mp,'at':3.97,'progress':1}];contexts=[cp,{**cp,'at':3.97}]
    text=[{'fits':True}]
    assert _supplement(s,manifest['routes'][0],probes,contexts,text,candidate)[0]=='PENDING'
    assert _supplement(s,manifest['routes'][0],probes,contexts[:1],text,candidate)[0]=='FAIL'
    assert _supplement(s,manifest['routes'][0],[{**mp,'leader':False},probes[-1]],contexts,text,candidate)[0]=='FAIL'
    assert supplement_geometry({**shot,'framing_positions':[{'at':0}]},review,h,v['claim']) is None
    fiscal={'publish':False,'status':'FAIL','errors':[],'scenes':[{'id':'n','rules':{'MOTION_SUPPLEMENT':{'status':'FAIL'}}}]}
    restored,im,receipt=restaurar_motion_documental(candidate,manifest,props,identity,fiscal)
    assert restored==props and im==identity and receipt['attempts']==1
    c['motion_attached_reviews']['n']={**review,'reviewed_span':2}
    assert preparar_suplementos(c,p,props,identity,w,{'ok':True},tmp_path)[2]['applied_private_scenes']==[]
    # A narrower explicitly observed window may end the overlay early,
    # but never shorten the underlying scene or move the factual anchor.
    c['motion_attached_reviews']['n']={**review,'reviewed_span':2.7}
    partial,pm,pr=preparar_suplementos(c,p,props,identity,w,{'ok':True},tmp_path)
    assert pr['applied_private_scenes']==['n']
    ps=partial['shots'][0];pv=ps['documentary_motion_supplement']
    assert pv['window']=={'from':.35,'until':2.7} and ps['end']==4
    assert {k:x for k,x in ps.items() if k!='documentary_motion_supplement'}==shot
    pp=[mp,{**mp,'at':1,'progress':1},{**mp,'at':2.67,'progress':1}]
    assert _supplement(ps,pm['routes'][0],pp,contexts,text,partial)[0]=='PENDING'
    assert _supplement(ps,pm['routes'][0],pp+[{**mp,'at':2.8,'progress':1}],contexts,text,partial)[0]=='FAIL'
    assert _supplement(ps,pm['routes'][0],pp[:2],contexts,text,partial)[0]=='FAIL'
    forged=copy.deepcopy(partial);fm=copy.deepcopy(pm)
    forged['shots'][0]['documentary_motion_supplement']['window']['until']=4
    fm['routes'][0]['motion_supplement']=copy.deepcopy(forged['shots'][0]['documentary_motion_supplement'])
    assert _supplement(forged['shots'][0],fm['routes'][0],pp,contexts,text,forged)[0]=='FAIL'
    c['motion_attached_reviews']['n']={**review,'source_in':.5,'reviewed_span':3}
    assert preparar_suplementos(c,p,props,identity,w,{'ok':True},tmp_path)[2]['applied_private_scenes']==[]
    # Native animation and map projection use the same source-bound layer,
    # preserve their native routes and require a reviewed exact portrait.
    native={'type':'animation_clip','animation_proof':{'clean_layout':'E402_REFERENCE_NATIVE_PRIVATE','dimensions':[1080,1920]}}
    assert supplement_geometry(native,review,h,v['claim']) is not None
    assert supplement_geometry(native,{**review,'source_dimensions':[1920,1080]},h,v['claim']) is None
    for dims in ([720,1280],[540,960],[2160,3840]):
        other={**native,'animation_proof':{**native['animation_proof'],'dimensions':dims}}
        assert supplement_geometry(other,{**review,'source_dimensions':dims},h,v['claim'])==supplement_geometry(native,review,h,v['claim'])
        assert supplement_geometry(other,review,h,v['claim']) is None
    other={**native,'animation_proof':{**native['animation_proof'],'dimensions':[720,1200]}}
    assert supplement_geometry(other,{**review,'source_dimensions':[720,1200]},h,v['claim']) is None
    atlas={'type':'atlas_map','documentary_atlas_taiwan':True}
    ar={**review,'target':[.1,.32,.25,.39],'protected':[[.1,.32,.25,.39]],'slot_candidates':[[.25,1040/1920,.65,1150/1920]]}
    ar.pop('overlay_safe_regions')
    assert supplement_geometry(atlas,ar,h,v['claim']) is None # unknown moving target
    ar['target_motion']='STATIC_SCREEN_TARGET_REVIEWED'
    assert supplement_geometry(atlas,ar,h,v['claim']) is not None
    assert supplement_geometry(atlas,{**ar,'slot_candidates':[[.2,.4,.7,.6]]},h,v['claim']) is None


def test_semantic_repetition_requests_distinct_observation_not_another_source():
    from src.v4.formatos.fiscal_progressao import revisar_ganho_semantico
    a={'id':'a','fatos':['f'],'mostrar':'Mostrar a estrutura','papel_visual':'estrutura','evidencia_visual':'estatica'}
    b={**a,'id':'b','mostrar':'MOSTRAR A ESTRUTURA!'}
    c={**a,'id':'c','mostrar':'Mostrar a transformação','papel_visual':'mecanismo'}
    plan={'shots':[{'id':i,'asset':i} for i in ('a','b','c')],'necessidades_direcao':[a,b,c]}
    rows=revisar_ganho_semantico(plan)
    assert [r['cena'] for r in rows]==['b'] and rows[0]['anterior']=='a'

def test_supplement_window_native_offsets_and_invalid_review():
    from src.v4.formatos.aderencia_motor_e405 import supplement_window
    shot={'type':'atlas_map','start':0,'end':8}
    review={'source_in':0,'reviewed_span':3.2}
    anchor={'at':1.2}
    g={'composition':'BALANCED_PRIVATE_CANDIDATE'}
    assert supplement_window(shot,review,anchor,g)=={'from':1.2-.65,'until':3.2}
    assert supplement_window({**shot,'type':'animation_clip','source_in_seconds':1},review,anchor,g) is None
    assert supplement_window(shot,{**review,'source_in':.8},anchor,g) is None
    assert supplement_window(shot,{**review,'reviewed_span':2.5},anchor,g) is None
    assert supplement_window({**shot,'start':.01},review,anchor,g) is None
    assert supplement_window(shot,{**review,'reviewed_span':float('nan')},anchor,g) is None
    assert supplement_window({**shot,'type':'photo'},{},anchor,g)=={'from':1.2-.65,'until':8}
