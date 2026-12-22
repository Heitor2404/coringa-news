from pathlib import Path
from unittest.mock import patch
import json,pytest
from scripts import visual_recovery_jobs as J,e415_selected_wan as W
from src.v4.formatos import expansao_e413 as X

def test_ambiguous_push_is_never_retried(tmp_path,monkeypatch):
    store=J.Store(tmp_path/'store')
    k=J.Kaggle(user='u');key='a'*32;req={'source_sha256':'b'*64}
    monkeypatch.setenv('KAGGLE_API_TOKEN','fixture')
    monkeypatch.setattr(k,'package',lambda *a:'u/test')
    monkeypatch.setattr(k,'remaining',lambda:25)
    monkeypatch.setattr(k,'status',lambda *a:None)
    calls=[]
    monkeypatch.setattr(k,'call',lambda *a: calls.append(a) or (1,'connection reset'))
    for _ in range(2):
        with pytest.raises(J.Paused):k.produce(store,key,req,None,tmp_path)
    assert len(calls)==1 and store.state(key)['kaggle_submitted']=='u/test'
    assert json.loads((store.root/'ledger.json').read_text())[0]['state']=='reserved'

def test_invalid_master_cannot_be_reused(tmp_path):
    d=tmp_path/'cache'/'k';d.mkdir(parents=True)
    f=d/'master.mp4';f.write_bytes(b'fixture')
    r={'schema':'coringa.master.v1','publish':False,'coverage_credit':False,'cost_usd':0,'crop':None,
       'dimensions':[1080,1920],'fps':30,'frames':60,'duration_s':2.,'start_s':4.,
       'source_sha256':'a'*64,'sha256':J.digest(f)}
    (d/'master.json').write_text(json.dumps(r))
    assert X.Indice(tmp_path).buscar_tecnico('a'*64,4.,2.)
    assert not X.Indice(tmp_path).buscar('a'*64,4.,2.)
    for bad in ({'coverage_credit':True},{'cost_usd':1},{'fps':16},{'frames':30},{'crop':[1,1,0,0]}):
        (d/'master.json').write_text(json.dumps({**r,**bad}))
        assert not X.Indice(tmp_path).buscar_tecnico('a'*64,4.,2.)

def test_failed_coordination_defers_without_gpu(tmp_path,monkeypatch):
    monkeypatch.setenv('CORINGA_RECUPERACAO_STORE',str(tmp_path))
    monkeypatch.setenv('CORINGA_E415_WAN_FREE','1')
    monkeypatch.setenv('CAIXA_TETO_USD','0')
    from scripts import e412_gpu_voice as V
    def fail():raise RuntimeError('unconfirmed')
    monkeypatch.setattr(V,'other_gpu_active',fail)
    monkeypatch.setattr(J,'Kaggle',lambda:pytest.fail('GPU not authorized'))
    monkeypatch.setattr(W,'tasks',lambda *a:[{'shot':'n','key':'k','benefit_s':1,'source':'x','request':{'start':0,'source_sha256':'a','cap_s':2}}])
    monkeypatch.setattr(W.S,'reviewer_available',lambda:True)
    got=W.from_environment({})
    assert got['coordination']==['GPU_COORDINATION_UNCONFIRMED'] and got['new_attempts']==0

