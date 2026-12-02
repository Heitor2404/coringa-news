import json,copy
from pathlib import Path
import pytest
from scripts.entregas_integral_e405 import review_scope,prepare
from scripts import formatos_raster as R

def fixture():
    case=next(c for c in json.loads(Path('benchmarks/e405/validacao_integral_nova.json').read_text())['cases'] if c['id']=='estuario')
    from src.v4.formatos.diretor_visual_e202 import triagem_documental
    tri=triagem_documental(case['necessidades'],case['fatos'],progressivo=True)
    report={'publish':False,'case':case,'triagem':tri,'cobertura':[{'necessidade_id':n['id'],'estado':'DELEGAR_ATLAS' if n['necessidade']=='territorio' else 'LACUNA_PENDENTE'} for n in tri]}
    return case,report

def test_scoped_map_intake_and_unmatched_animations(tmp_path):
    case,report=fixture();calls=[]
    def map_producer(n,m,root,op):calls.append(n['id']);return {'fixture':True}
    def no_fetch(*a):pytest.fail('unreviewed animation must not download')
    deliveries,audit=prepare(report,{'publish':False,'case_id':'estuario','authorization':{'mode':'private_validation'}},tmp_path,map_producer=map_producer,fetch=no_fetch)
    assert calls==['n1_2','n4_1','n6_3']
    assert set(deliveries['atlas'])==set(calls)
    assert deliveries['complementos_revisados']==[] and not audit['render_authorized']
    assert all(x['status']=='SEM_ACAO_REGISTRADA' for x in audit['restauracao_complementos'])

def test_wrong_objective_or_fact_refused():
    case,report=fixture();m=case['atlas_reviews'][0];n=next(n for n in report['triagem'] if n['id']==m['need_id'])
    review_scope(n,m,case['id'])
    for patch in ({'fatos':['wrong']},{'publish':True},{'case_id':'wrong'},{'objective':'relevo'}):
        with pytest.raises(ValueError):review_scope(n,{**m,**patch},case['id'])
    with pytest.raises(ValueError):review_scope({**n,'solicitacao_atlas':{'objetivo':'relevo'}},m,case['id'])

def test_scoped_raster_cannot_fall_back_to_unmetered(monkeypatch):
    from PIL import Image
    import io
    raw=io.BytesIO();Image.new('RGB',(256,256)).save(raw,format='PNG')
    class Transport:
        def __init__(self):self.calls=[]
        def get(self,url,hosts,lim):self.calls.append((url,hosts,lim));return raw.getvalue()
    t=Transport()
    monkeypatch.setattr(R.requests,'get',lambda *a,**k:pytest.fail('unmetered GET'))
    with R.transporte_documental(t):
        assert R.baixar('https://tiles.maps.eox.at/test.jpg').size==(256,256)
        assert len(t.calls)==1 and 'tiles.maps.eox.at' in t.calls[0][1]
    assert R._documentary_transport.get() is None
