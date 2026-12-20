"""Synthetic regression of the safety contract, not a commercial or ML-quality claim."""
import json
from pathlib import Path
import pytest
from scripts import wan_semantic_e446 as S,e443_wan_review as E,e415_selected_wan as W
from src.v4.formatos import expansao_e413 as X

def fixture_store(tmp_path):
    folder=tmp_path/'cache'/'k';folder.mkdir(parents=True)
    source=tmp_path/'source.mp4';source.write_bytes(b'original fixture')
    f=folder/'master.mp4';f.write_bytes(b'expanded fixture')
    r={'schema':'coringa.master.v1','publish':False,'coverage_credit':False,'cost_usd':0,'crop':None,
       'dimensions':[1080,1920],'fps':30,'frames':60,'duration_s':2.,'start_s':4.,
       'source_sha256':S.sha(source),'sha256':S.sha(f),'candidate_sha256':'a'*64,
       'exact_core':[20,640,1040,640]}
    (folder/'master.json').write_text(json.dumps(r))
    return folder,source,r

def test_exact_signed_review_and_tampering(tmp_path,monkeypatch):
    folder,source,r=fixture_store(tmp_path)
    assert X.Indice(tmp_path).buscar_tecnico(r['source_sha256'],4,2)
    assert not X.Indice(tmp_path).buscar(r['source_sha256'],4,2)
    # Internal fixture only: no model is evaluated, no real material approved.
    monkeypatch.setattr(S,'frame',lambda *a:b'\xff\xd8fixture')
    monkeypatch.setattr(S,'marked',lambda *a:b'\xff\xd8marked')
    calls=[]
    def fake(images,prompt,schema):
        calls.append(images)
        return {**{a:'PASS' for a in S.AXES},'observation':'Fixture paths have matching boundaries'}
    assert S._review(folder,source,r,fake)=='PASS_PRIVATE_COMPOSITION'
    assert len(calls)==3
    assert X.Indice(tmp_path).buscar(r['source_sha256'],4,2)
    saved=json.loads((folder/S.NAME).read_text())
    changed={**saved,'binding':{**saved['binding'],'start_s':0.}}
    (folder/S.NAME).write_text(json.dumps(changed))
    assert not X.Indice(tmp_path).buscar(r['source_sha256'],4,2)
    (folder/S.NAME).write_text(json.dumps(saved))
    (tmp_path/'semantic-review-e446.key').unlink()
    assert not X.Indice(tmp_path).buscar(r['source_sha256'],4,2)

def test_uncertain_or_contradictory_generated_region_blocks(tmp_path,monkeypatch):
    folder,source,r=fixture_store(tmp_path)
    monkeypatch.setattr(S,'frame',lambda *a:b'\xff\xd8fixture')
    monkeypatch.setattr(S,'marked',lambda *a:b'\xff\xd8marked')
    def fake(*a):
        return {**{axis:'PASS' for axis in S.AXES},'events':'UNCERTAIN',
                'observation':'The new region may imply an unsupported flooding event'}
    assert S._review(folder,source,r,fake)=='SEMANTIC_REJECTED_OR_UNCERTAIN'
    assert not X.Indice(tmp_path).buscar(r['source_sha256'],4,2)
    assert S.review_local(folder,source,r)=='SEMANTIC_REJECTED_OR_UNCERTAIN'

def test_owner_quarantine_wins_before_archive_or_gpu(tmp_path,monkeypatch):
    assert S.blocked_request(E.SOURCE,4.,61/30)
    assert not S.blocked_request(E.SOURCE,30.,2.)
    with pytest.raises(ValueError,match='OWNER_REJECTED'):
        E.restore_reviewed_cache(tmp_path,lambda *a:pytest.fail('rejected archive restoration'))
    monkeypatch.setattr(W,'tasks',lambda *a:[{'shot':'n','key':E.KEY,'benefit_s':1,'source':'x','request':{'start':4.,'source_sha256':E.SOURCE,'cap_s':2.}}])
    report=W.process({},W.J.Store(tmp_path),allow_generation=True,provider_factory=lambda:pytest.fail('GPU called'))
    assert report['rows'][0]['status']=='OWNER_REJECTED_WINDOW' and report['new_attempts']==0

def test_no_model_no_new_gpu(tmp_path,monkeypatch):
    monkeypatch.delenv('CORINGA_E426_LOCAL_DIR',raising=False)
    monkeypatch.setattr(W,'tasks',lambda *a:[{'shot':'n','key':'k','benefit_s':1,'source':'x','request':{'start':0.,'source_sha256':'a'*64,'cap_s':2.}}])
    got=W.process({},W.J.Store(tmp_path),allow_generation=True,provider_factory=lambda:pytest.fail('GPU called'))
    assert got['rows'][0]['status']=='QUEUED_NO_SEMANTIC_REVIEWER' and got['new_attempts']==0
