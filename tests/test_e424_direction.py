import pytest
from src.v4.formatos import direcao_visual_e422 as D
from src.v4.formatos.animacoes_catalogo_e424 import titles,TITLE
def test_relation_requires_simultaneous_readable_labels():
    r={'points':[{'name':'A'},{'name':'B'}]}
    p={'rotulos':[{'nome':'A','t0':.35,'t1':1.8},{'nome':'B','t0':2.5,'t1':5}]}
    with pytest.raises(ValueError,match='SIMULTANEOUS'):D.relation_overlap(p,r)
    p['rotulos'][1]['t0']=.35
    assert D.relation_overlap(p,r)[0]>=1.1
def test_exact_source_hint_is_not_universal_evidence():
    assert titles('hydropower turbine animation')==[TITLE]
    assert titles('Hunga Tonga animation')==[]
    assert titles('pumped storage hydropower animation')==[]
def test_quarantined_generator_never_calls_provider(tmp_path):
    from scripts import complemento_autonomo_e405 as A
    def forbidden(*args,**kwargs):pytest.fail('old family or provider accessed')
    result,audit=A.produce({}, {}, tmp_path,ask=forbidden,renderer=forbidden)
    assert not result and audit[0]['status']=='E424_NATIVE_QUARANTINE_NO_GENERATION'
def test_metered_exact_title_uses_video_query(monkeypatch):
    import json
    from src import midia
    calls=[]
    class T:
        def get(self,url,hosts,limit):
            calls.append(url);return json.dumps({'query':{'pages':[]}}).encode()
    assert midia.candidatos_arquivo('hydro',titulos=[TITLE],estrito=True,transport=T())==[]
    assert len(calls)==1 and 'titles=File' in calls[0] and 'generator=' not in calls[0]
