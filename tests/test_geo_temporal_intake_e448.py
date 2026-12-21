"""Unit tests exercise the typed intake, not claims about synthetic fixture data.

Actual WMS/source bytes and pixel reconstruction are independently exercised by
scripts.geo_temporal_e448/verify_package in the real render diagnostic.
"""
import copy,json
from pathlib import Path
import pytest
from src.v4.formatos import geo_temporal_intake_e448 as G

def write(p,x):
    p.write_text(json.dumps(x,sort_keys=True),encoding='utf8')
    return {'path':p.name,'sha256':G.sha(p)}

@pytest.fixture
def packet(tmp_path,monkeypatch):
    from scripts import geo_temporal_e448 as R
    from src.v4.formatos import politica_animacao as PA,ponte_animacao_editorial as B
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(PA,'POLICY',copy.deepcopy(PA.POLICY))
    monkeypatch.setattr(PA,'ROOT',tmp_path)
    pol=tmp_path/'motor4/remotion/src/formatos/animation-policy.json'
    pol.parent.mkdir(parents=True);write(pol,PA.POLICY)
    root=Path('stage_documental/geo');root.mkdir(parents=True)
    # Mock only the source adapter/decoded clip bridge in this UNIT fixture.
    # Hashing, scope, policy, independent review and packet handoffs are real.
    calls=[]
    def adapter(root,q):calls.append((str(root),q['kind']));return True
    monkeypatch.setattr(R,'verify_package',adapter)
    def registered(renderer,src):
        entry=PA.POLICY['external_candidates'][renderer]
        assert G.sha(src)==entry['reference_sha256']
        return {'schema':B.SCHEMA,'renderer':renderer,'sha256':entry['reference_sha256'],'run':0,
                'frames':entry['frames'],'fps':30.,'dimensions':[1080,1920],'duration_s':entry['frames']/30,
                'status':'CANDIDATO','publish':False,'viewport':'INTEGRAL_SEM_CROP','geometry_approval':'PENDENTE',
                'source':entry['source'],'clean_layout':entry['clean_layout']}
    monkeypatch.setattr(B,'verificar',registered)
    case={'id':'generic','fatos':[{'id':'f','descricao':'O incêndio avançou pela floresta.','fonte':'https://example.org/fact'}]}
    need={'id':'n','necessidade':'territorio','fatos':['f'],'mostrar':'Relação entre os lugares','sujeito':'Places'}
    row={'necessidade_id':'n','estado':'DELEGAR_ATLAS'}
    q={'schema':G.SCHEMA,'kind':'OBSERVED_FIELD','publish':False,'coverage_credit':False,'human_approval':'PENDING','semantic_approval':False,
       'source':{**write(root/'source.json',{'fixture':'dataset manifest'}),'url':'https://example.org/dataset',
                 'license':'CC0-1.0','license_url':'https://example.org/license','credit':'Verified source fixture'},
       'timeline':write(root/'timeline.json',{'fixture':'normalized temporal frames'}),
       'render':write(root/'render.json',{'fixture':'renderer receipt'})}
    v=root/'portrait.mp4';v.write_bytes(b'fixture bytes not a video')
    q['output']={'path':v.name,'sha256':G.sha(v),'fps':30,'frames':120,'dimensions':[1080,1920]}
    scope=G.obligation(need,case)
    review={'schema':G.REVIEW_SCHEMA,'origin':'CURADORIA_HUMANA','decision':'PASS','publish':False,
            'case_id':case['id'],'need_id':need['id'],'action':need['mostrar'],'facts':scope['facts'],'kind':q['kind'],
            'dataset_sha256':q['source']['sha256'],'timeline_sha256':q['timeline']['sha256'],'render_sha256':q['render']['sha256'],
            'output_sha256':q['output']['sha256'],'interpretation_scope':'Fixture review, never a real source claim.',
            'limitations':['Test fixture only'], 'observation':'Fixture review of location, temporal field and visible data, not a real independent review.',
            'rules':{k:'PASS' for k in G.REVIEW_RULES}}
    q['review']=write(root/'review.json',review)
    def envelope(q):
        e=write(root/'proof.json',q)
        return {'kind':G.KIND,'publish':False,'proof':str(root/e['path']),'proof_sha256':e['sha256']}
    return case,need,row,root,q,review,envelope,calls

def test_admit_typed_package_and_e314_copy(packet,tmp_path):
    from src.v4.formatos import complemento_integral_e314 as E,politica_animacao as PA
    case,n,row,root,q,review,envelope,calls=packet
    shot=G.admit(n,row,case,envelope(q))
    assert shot['type']=='animation_clip' and shot['animation_proof']['renderer'].startswith(G.PREFIX)
    assert shot['evidence']=='explainer' and shot['animation_review']['fatos']==n['fatos']
    assert E.validar(shot)['sha256']==q['output']['sha256']
    out=E.preparar(shot,tmp_path/'public')
    assert out==shot and G.sha(tmp_path/'public'/shot['asset'])==q['output']['sha256']
    assert PA.avaliar([out],privado=True)['permitido']
    assert not PA.avaliar([out],privado=False)['permitido']
    assert len(calls)>=4
    assert not PA.avaliar([{**out,'animation_review':{}}],privado=True)['permitido']

def test_diagnostic_no_review_no_credit_and_file_tamper(packet):
    case,n,row,root,q,review,envelope,calls=packet
    no_review={k:v for k,v in q.items() if k!='review'}
    with pytest.raises(ValueError,match='REVIEW-REQUIRED'):G.admit(n,row,case,envelope(no_review))
    assert calls==[] # no redundant decoder work for diagnostics
    e=envelope(q);(root/q['timeline']['path']).write_text('tampered')
    with pytest.raises(ValueError,match='PACKAGE-HASH'):G.admit(n,row,case,e)

def test_observation_tracks_and_sample_detections_cannot_claim_propagation(packet):
    case,n,row,root,q,review,envelope,_=packet
    for k in ('OBSERVED_TRACK','OBSERVED_SAMPLES'):
        with pytest.raises(ValueError,match='REQUIRES-FIELD'):G.admit(n,row,case,envelope({**q,'kind':k}))

def test_scope_and_review_bound_to_actual_fact_and_action(packet):
    case,n,row,root,q,review,envelope,_=packet
    with pytest.raises(ValueError,match='INDEPENDENT-REVIEW'):
        G.admit({**n,'mostrar':'A propagação da frente de chama'},row,case,envelope(q))
    other=copy.deepcopy(case);other['fatos'][0]['descricao']='A fumaça se espalhou pela região.'
    with pytest.raises(ValueError,match='INDEPENDENT-REVIEW'):G.admit(n,row,other,envelope(q))
    # Even an altered review with correct file hash fails if its factual
    # scope diverges or its review is incomplete.
    v={**review,'rules':{'factual_scope':'PASS'}};q['review']=write(root/'review.json',v)
    with pytest.raises(ValueError,match='INDEPENDENT-REVIEW'):G.admit(n,row,case,envelope(q))

def test_point_locator_remains_point_unless_explicit_typed_request(packet):
    case,n,row,root,q,review,envelope,_=packet
    static=copy.deepcopy(case);static['fatos'][0]['descricao']='A floresta fica nesta região.'
    assert not G.needs_temporal(n,static)
    with pytest.raises(ValueError,match='NO-TEMPORAL-OBLIGATION'):G.admit(n,row,static,envelope(q))
    requested={**n,'geo_temporal_kind':'OBSERVED_SAMPLES'}
    assert G.needs_temporal(requested,static)
    with pytest.raises(ValueError,match='NEED-KIND'):G.admit(requested,row,static,envelope(q))

def test_e405_private_index_enters_existing_geographic_delivery_handoff(packet,monkeypatch):
    from scripts import entregas_integral_e405 as E
    case,n,row,root,q,review,envelope,_=packet
    e=envelope(q);write(root/'geo-temporal-e448.json',{'schema':'coringa.geo.temporal.index.e448.v1','publish':False,'case_id':case['id'],'items':{n['id']:e}})
    report={'publish':False,'case':case,'triagem':[n],'cobertura':[row]}
    operation={'publish':False,'case_id':case['id'],'authorization':{'mode':'private_validation'}}
    monkeypatch.setattr(E,'registered_sources',lambda *a:({},[]))
    monkeypatch.setattr(E.E,'selecionar_registrados',lambda *a:({},[]))
    def forbidden(*a):pytest.fail('a verified temporal packet must not call a point-map producer')
    result,audit=E.prepare(report,operation,root,map_producer=forbidden,fetch=None,geography_resolver=forbidden)
    assert result['atlas']=={'n':e}
    assert audit['atlas'][0]['status']=='E448_TEMPORAL_PRIVATE_CANDIDATE' and audit['atlas'][0]['coverage_credit'] is False

def test_canonical_delivery_rechecks_the_package_even_when_all_other_receipts_pass(packet,tmp_path):
    from scripts import e415_delivery as D
    case,n,row,root,q,review,envelope,_=packet
    s=G.admit(n,row,case,envelope(q))
    delivery=tmp_path/'delivery';delivery.mkdir()
    video=delivery/'filme.mp4';video.write_bytes(b'fake delivery fixture only')
    props=write(delivery/'props.json',{'private_review_only':True,'preview':True,'shots':[s]})
    vsha=G.sha(video);psha=props['sha256']
    screen=write(delivery/'qa-tela-e414.json',{'publicar':False,'video_sha256':vsha,'props_sha256':psha,'aprovada':True})
    nar=write(delivery/'narracao.json',{'audio_sha256':'1'*64})
    sync=write(delivery/'sincronia-final-e428.json',{'status':'PASS','publish':False,'video_sha256':vsha,'narration_sha256':nar['sha256'],
               'audio_sha256':'1'*64,'max_offset_ms':0,'min_correlation':1,'active_windows':2})
    write(delivery/'qa.json',{'publish':False,'video_sha256':vsha,'props_sha256':psha,'width':1080,'height':1920,'duration':61.,
          'deterministic_status':'PASS','pixel_review_status':'PASS','audio_status':'MEASURED_PASS','screen_sha256':screen['sha256'],
          'final_sync_status':'PASS','final_sync_sha256':sync['sha256']})
    assert D.gate(delivery)=='READY_PRIVATE_CANONICAL' # unit fixture, not a real film
    (root/q['review']['path']).write_text('tampered review')
    assert D.gate(delivery)=='BLOCKED_GEO_TEMPORAL_PROOF'

def test_assisted_review_requires_external_signature_verification(packet,monkeypatch):
    from scripts import geo_temporal_review_e448 as S
    case,n,row,root,q,review,envelope,_=packet
    v={**review,'origin':'INSPECAO_ASSISTIDA_PRIVADA'}
    q['review']=write(root/'review.json',v)
    called=[]
    def refuse(r):called.append(r);raise ValueError('E448-SIGNATURE')
    monkeypatch.setattr(S,'verify_signature',refuse)
    with pytest.raises(ValueError,match='E448-SIGNATURE'):G.admit(n,row,case,envelope(q))
    assert called==[v]
