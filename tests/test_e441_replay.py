import json
import pytest
from scripts import e440_source_preflight as S,animacoes_externas_e406 as A,e415_selected_wan as W
from src.v4.formatos.asset_first_e405 import opening_ids,opening_diagnostic

def test_opening_preserves_real_motion_first_and_rejects_animation():
    tri={'a':{'evidencia_visual':'movimento'},'b':{'evidencia_visual':'movimento'},'c':{'evidencia_visual':'estatica'}}
    chosen={'a':{'kind':'animation_clip','cap':5.6},'b':{'kind':'video','cap':3.8},'c':{'kind':'video','cap':3.8}}
    assert opening_ids(['a','c','b'],{i:{**x,'need':tri[i]} for i,x in chosen.items()})==['b','a','c']
    assert opening_ids(['a','c'],{i:{**x,'need':tri[i]} for i,x in chosen.items()}) is None
    ids={'f1':['a','c'],'f2':['b'],'f3':['b'],'f4':['b']}
    dep={'f1':[],'f2':['f1'],'f3':[],'f4':[]}
    diag=opening_diagnostic(ids,ids,chosen,tri,dep,lambda k,o: object() if k=='f4' else None)
    assert [r['status'] for r in diag['rows']]==['NO_REVIEWED_FILMED_MOTION','SEMANTIC_DEPENDENCY','TIMING_OR_REQUIRED_PROOF','ELIGIBLE']

def test_replay_requires_exact_sample_and_scope(tmp_path,monkeypatch):
    from scripts.media_contract_e418 import digest
    v=tmp_path/'a.mp4';v.write_bytes(b'fixture')
    n={'id':'n'};u={};c={'pagina':'https://example.org'}
    old={'need_id':'n','sha256':digest(v),'external_page':c['pagina'],'focus':None,'rules':{},'observation':'observed','samples':[{'sha256':'a'}]}
    archive={'scopes':{'n':{'unit':'f1:1'}},'reviews':[{'unit':'f1:1','review':old}]}
    monkeypatch.setattr(A,'inspect',lambda *a:dict(old))
    assert S.replay_review(archive,n,u,c,v,168)==old
    monkeypatch.setattr(A,'inspect',lambda *a:{**old,'samples':[{'sha256':'b'}]})
    with pytest.raises(ValueError,match='SAMPLE_DIVERGENCE'):S.replay_review(archive,n,u,c,v,168)
    v.write_bytes(b'changed')
    with pytest.raises(ValueError,match='REVIEW_MISSING'):S.replay_review(archive,n,u,c,v,168)

def test_wan_blocked_preflight_cannot_probe_provider(tmp_path,monkeypatch):
    from scripts.media_contract_e418 import digest
    p=tmp_path/'source.mp4';p.write_bytes(b'fixture')
    e={'kind':'video','cap':3.,'min':1.4,'window':{'source_in_seconds':0.},
       'need':{'id':'n','necessidade':'registro','mostrar':'Mostrar barcos','papel_visual':'acao','fatos':['f1']},
       'candidate':{'titulo':'Fishing boats','local_source':str(p),'licenca':'PD',
                    'aquisicao':{'width':1280,'height':720,'duration_s':9.,'sha256':digest(p)}},
       'framing':{'pontos':[{'at':0.,'area_essencial':[0,0,1,1]}]}}
    monkeypatch.setenv('CORINGA_RECUPERACAO_STORE',str(tmp_path/'cache'))
    monkeypatch.setenv('CORINGA_E415_WAN_FREE','1')
    monkeypatch.setattr(W.J,'Kaggle',lambda:pytest.fail('unexpected GPU'))
    assert W.audit_only({'a':e})['rows'][0]['status']=='ELIGIBLE_NO_GENERATION'
    report=W.from_environment({'a':e},allow_new=False)
    assert report['new_attempts']==0 and report['rows'][0]['status']=='QUEUED_NO_NEW_GPU'
