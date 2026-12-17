import json
from pathlib import Path
import pytest
from src.v4.formatos import geometria_registrada_e426 as G,direcao_visual_e422 as D

def obligation():
    r=json.loads(G.REGISTRY.read_text())['entries'][0]
    return r,{'necessidade':'territorio','id':r['need'],'fatos':r['facts'],'mostrar':r['show']},{'case_id':r['case'],'objective':'localizacao'}
def test_exact_geometry_obligation():
    r,n,m=obligation()
    assert G.match(n,m)==r
    assert D.map_intent(n['mostrar'])=='GEOMETRY'
    assert G.match({**n,'fatos':['other']},m) is None
    assert G.match({**n,'mostrar':'Localizar apenas a região'},m) is None
    assert G.match(n,{**m,'case_id':'other'}) is None
def test_no_fallback_to_generic_locator(tmp_path):
    r,n,m=obligation()
    with pytest.raises(ValueError,match='NAO-DISPONIVEL'):G.resolve(n,m,tmp_path)
def test_unproven_geometry_is_not_reused(tmp_path):
    r,n,m=obligation()
    out=tmp_path/r['key'];out.mkdir()
    (out/'mapa.mp4').write_bytes(b'video')
    (out/'comprovante_atlas.json').write_text(json.dumps({'river_context':{'names':r['names'],'source_sha256':r['geometry_sha256']}}))
    with pytest.raises(ValueError,match='RECIBO'):G.resolve(n,m,tmp_path)

def test_camera_territorio_sem_sobrepor_creditos():
    from src.v4.formatos import plano as A
    beat={'composicao':'atlas.abertura','camadas':[{'componente':'editorial.titleOrPayoff','slot':'pergunta'}]}
    plan={'formato':'atlas','beats':[beat],'documentary_map_only':True,'cta':False}
    x,y,w,h=A.composicao_geografica(plan,beat)['quadro']
    assert x+w<=A.layout.limite_direito(y,y+h) and y+h<A.layout.faixa_inferior()['creditos'][1]
    assert h>600 and y>=620
    assert A.composicao_geografica({},beat)['quadro']==A.layout.quadro([100,620,880,600])
    with pytest.raises(ValueError,match='MAP_ONLY_SCOPE'):
        A.composicao_geografica({**plan,'cta':True},beat)


def test_destination_is_registered_not_an_invented_river_endpoint():
    from src.v4.formatos import rio_documental_e409 as R
    labels=[{'nome':n} for n in R.NAMES]+[{'nome':'Mar de Aral','lonlat':[60,45],'t0':3.4,'t1':5.,'estilo':'ponto'}]
    assert R.destination_label(labels)==R.DESTINATION
    assert R.destination_label(labels[:2]) is None
    assert R.destination_label([*labels[:2],{**labels[-1],'lonlat':[61,45]}]) is None
    assert R.destination_label([*labels[:2],{**labels[-1],'t0':4.9}]) is None
