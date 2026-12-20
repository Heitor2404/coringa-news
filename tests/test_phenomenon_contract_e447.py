"""Propagation is a visual obligation, not camera motion or a map credit."""
import hashlib,json
from pathlib import Path
import pytest
from src.v4.formatos import direcao_visual_e422 as D

def test_generic_physical_actions_differ_from_geographic_context():
    examples=('Mostrar a propagação da onda de choque',
              'O tsunami cruzou o oceano até as costas',
              'The tsunami travelled across the ocean',
              'A mancha de óleo se espalhou pela costa',
              'O incêndio avançou pela floresta',
              'A fumaça se dispersou pelo vale',
              'O estrondo foi ouvido até no Alasca')
    assert all(D.map_intent(s)=='PROPAGATION' for s in examples)
    assert D.map_intent('Localizar as estações de registro do tsunami')=='LOCATE'
    assert D.map_intent('Relação entre as estações de registro do tsunami')=='RELATION'
    assert D.map_intent('Localizar os rios Amu Dária e Sir Dária chegando ao Mar de Aral')=='GEOMETRY'
    assert D.map_intent('Relevo e altitude')=='RELIEF'
    assert D.map_intent('Mostrar o trajeto do rio')=='GEOMETRY'

def test_actual_brief_fact_binding_catches_both_physical_lessons_not_simple_locator():
    case=json.loads(Path('benchmarks/e409/hunga_tonga_2022_brief.json').read_text())['caso']
    needs={n['id']:n for n in case['necessidades']}
    # These two action strings only request location/relations. Their factual
    # claims instead describe sound/tsunami propagation, so location cannot
    # be credited as the complete physical lesson.
    assert D.map_intent(needs['n10_1']['mostrar'])=='RELATION'
    assert D.propagation_requirement(needs['n10_1'],case)
    assert D.propagation_requirement(needs['n5_1'],case)
    assert not D.propagation_requirement(needs['n2_1'],case)
    assert not D.propagation_requirement({'id':'x','mostrar':'Localizar Tonga','fatos':['f2']},case)

def test_claim_needle_and_explicit_objective_do_not_require_event_name():
    need={'id':'x','fatos':['a'],'mostrar':'Relação entre os lugares'}
    case={'fatos':[{'id':'a','descricao':'Posição das estações'}],
          'chapters':[{'claims':[{'needs':['x'],'text':'A lava avançou pela encosta'},
                                {'needs':['y'],'text':'O rio passa na cidade'}]}]}
    assert D.propagation_requirement(need,case)
    assert not D.propagation_requirement({**need,'id':'z'},case)
    assert D.propagation_requirement({'solicitacao_atlas':{'objetivo':'propagação'}})

def test_direction_refuses_forged_propagation_claim_even_with_declared_action():
    def shot(headline,action,**k):
        return {'id':'map','type':'atlas_map','start':0,'end':5,'headline':headline,
                'atlas_direcao':{'visual_action':action,**k}}
    assert D.sequence_findings([shot('Relação entre as estações','RELATION')])==[]
    assert D.sequence_findings([shot('Tsunami cruzou o Pacífico','RELATION')])[0]['codigo']==D.PROPAGATION_ERROR
    assert D.sequence_findings([shot('Relação entre as estações','PROPAGATION')])[0]['codigo']==D.PROPAGATION_ERROR
    assert D.sequence_findings([shot('Relação entre as estações','RELATION',required_action='PROPAGATION')])[0]['action']==D.PROPAGATION_ROUTE
    assert D.map_action({'relation_context':{'points':[]},'phenomenon_proof':{'verified':True}})=='RELATION'

def test_cache_intake_rejects_metadata_only_propagation_claim(tmp_path,monkeypatch):
    from src.v4.formatos import ponte_mapa_atlas as B
    monkeypatch.chdir(tmp_path)
    stage=Path('stage_atlas');stage.mkdir()
    clip=stage/'map.mp4';clip.write_bytes(b'fixture only')
    sha=hashlib.sha256(clip.read_bytes()).hexdigest()
    proof=stage/'proof.json'
    q={'renderer':'ATLAS/Formato/PalcoMapa/MapLibre','status':'PRONTO_PARA_REVISAO_HUMANA',
       'aprovacao_humana':'PENDENTE','publicado':False,'video_sha256':sha,
       'mapeamento':{'rasters_ativos':[{'nome':'fixture'}]},'quadros_reais':[{'t':1}]}
    proof.write_text(json.dumps(q))
    media={'local_source':str(clip),'atlas_proof':str(proof),'expected_sha256':sha,'mostrar':'Localizar o vulcão'}
    assert B.validar_comprovante(media)==[]
    assert D.PROPAGATION_ERROR in B.validar_comprovante({**media,'mostrar':'O tsunami cruzou o oceano'})
    proof.write_text(json.dumps({**q,'phenomenon_proof':{'verified':True}}))
    assert D.PROPAGATION_ERROR in B.validar_comprovante(media)

def test_propagation_is_blocked_before_any_geographic_producer(monkeypatch,tmp_path):
    from scripts import entregas_integral_e405 as E
    case={'id':'x','fatos':[{'id':'f','descricao':'O tsunami cruzou o oceano'}]}
    n={'id':'n','fatos':['f'],'necessidade':'territorio','mostrar':'Localizar A em relação a B'}
    report={'publish':False,'case':case,'triagem':[n],'cobertura':[{'necessidade_id':'n','estado':'DELEGAR_ATLAS'}]}
    operation={'publish':False,'case_id':'x','authorization':{'mode':'private_validation'}}
    monkeypatch.setattr(E,'registered_sources',lambda *a:({},[]))
    monkeypatch.setattr(E.E,'selecionar_registrados',lambda *a:({},[]))
    def forbidden(*a):pytest.fail('point-map producer used for propagation')
    result,audit=E.prepare(report,operation,tmp_path,map_producer=forbidden,fetch=None,geography_resolver=forbidden)
    assert result['atlas']=={}
    assert audit['atlas']==[{'id':'n','status':'ATLAS_BLOQUEADO','reason':D.PROPAGATION_ERROR,
                             'required':'PROPAGATION','next':D.PROPAGATION_ROUTE,'coverage_credit':False}]
