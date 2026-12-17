import copy
import pytest
from src.v4.formatos import politica_animacao as PA
from src.v4.formatos import direcao_visual_e422 as D

def test_native_quarantine_cannot_be_cleared_by_old_candidate_pass(monkeypatch):
    k='native_e405_'+'a'*24
    entry={'status':'CANDIDATO','reference_sha256':'a'*64,'clean_layout':'E402_EXPANDED_TAIWAN_PRIVATE','allowed_actions':['act'],'routing_actions':['act']}
    monkeypatch.setitem(PA.POLICY['external_candidates'],k,entry)
    assert PA.quarantined(k,entry['reference_sha256'])
    assert not PA.native_generation_allowed()
    with pytest.raises(ValueError,match='E422-QUARENTENA'):PA.exigir_acao_canonica(k,'act')
    shot={'id':'x','type':'animation_clip','animation_proof':{'renderer':k,'sha256':'a'*64}}
    assert any(e['codigo']=='E422-QUARENTENA-ARTISTICA' for e in PA.avaliar([shot],privado=True)['bloqueios'])
    assert PA.quarantined('external_e406_new_alias',PA.POLICY['editorial_quarantine']['blocked_sha256'][0])
    assert not PA.quarantined('external_e406_verified','b'*64)
    assert not PA.quarantined('dados_e409_verified','c'*64)

def test_historical_registration_cannot_reintroduce_native():
    from src.v4 import reuso_nativos_e406 as NR
    p={'renderer':'native_e405_test','sha256':'a'*64}
    assert NR.registrar({'itens':[{'packet':p,'entry':{'status':'CANDIDATO'}}]})==[]

def mapshot(i,headline='Localizar no mapa',action='LOCATE'):
    return {'id':str(i),'type':'atlas_map','start':i*5.,'end':i*5.+5.,'headline':headline,'atlas_direcao':{'visual_action':action}}

def test_repetitive_maps_and_required_action():
    assert D.sequence_findings([mapshot(0),mapshot(1)])==[]
    assert D.sequence_findings([mapshot(0),mapshot(1),mapshot(2)])[0]['codigo']=='E422-MAPAS-REPETITIVOS'
    assert D.sequence_findings([mapshot(0),mapshot(1,'Percurso do rio','GEOMETRY'),mapshot(2,'Relevo','RELIEF')])==[]
    assert D.sequence_findings([mapshot(0,'Mostrar o trajeto do rio')])[0]['required']=='GEOMETRY'
    assert D.sequence_findings([mapshot(0,'Relação entre os pontos')])[0]['required']=='RELATION'
    assert D.sequence_findings([mapshot(0,'Relação entre os pontos','RELATION')])==[]
    assert D.sequence_findings([mapshot(0),mapshot(1),{'id':'v','type':'video'},mapshot(2)])==[]

def test_geographic_connectors_bound_to_reviewed_points():
    pts=[{'name':'A','lon':1.,'lat':2.,'source':'https://example.org/a','scope':'point'},{'name':'B','lon':3.,'lat':4.,'source':'https://example.org/b','scope':'point'}]
    r=D.relation_context(pts)
    assert r['scope']=='GEOGRAPHIC_RELATION_NOT_MEASURED_PATH'
    assert D.relation_context([{**pts[0],'source':'http://example.org'},pts[1]]) is None
    props={'documentary_layout':True,'rotulos':[{'nome':'A','lonlat':[1.,2.]},{'nome':'B','lonlat':[3.,4.]}]}
    assert D.bind_relation(props,r)==r and props['e422_relation']=={'names':['A','B']}
    altered=copy.deepcopy(props);altered['rotulos'][1]['lonlat']=[3.,5.]
    with pytest.raises(ValueError,match='PINOS'):D.bind_relation(altered,r)

def test_colored_background_does_not_count_as_lateral_content():
    import numpy as np
    from scripts import e414_inspetor_tela as I
    f=np.full((I.H,I.W,3),90,np.uint8)
    assert I.laterais(f)==(0.,0.)
    assert I.laterais(f,(.2,.8))==(.2,.2)
    shot={'id':'n','type':'animation_clip','start':0,'end':3,'animation_proof':{'renderer':'native_e405_test'}}
    assert 'E422-QUARENTENA-ARTISTICA' in I.inspecionar({'shots':[shot]})['cenas'][0]['erros']
