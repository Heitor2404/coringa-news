import pytest
from scripts import e440_source_preflight as S,animacoes_externas_e406 as A
from scripts import complemento_autonomo_e405 as C,e432_animar as D
from src.v4 import verificacao_factual_e405 as VF

def test_exact_scope_rejects_placeholder_stale_text_and_unverified_origin(monkeypatch):
    n={'id':'n','fatos':['f2']};u={'fact':'f2','text':'A água desce.','source':'https://example.gov/real'}
    report={'case':{'editorial_asset_first':{'complement_units':{'n':'f2:1'}}}}
    monkeypatch.setattr(C,'obligations',lambda *a:[(n,u,True)])
    monkeypatch.setattr(D,'discover',lambda *a:[{}])
    verified={'f2:1':('f2',u['text'])}
    monkeypatch.setattr(VF,'unidades_sustentadas',lambda *a:verified)
    ev={'url':u['source'],'trecho':'water flows from the upper reservoir','sha256':'a'*64,'documento_original_sha256':'b'*64,'origem':'REDE'}
    fact={'id':'f2','validacao_externa':'REALIZADA','evidencia_documental':[ev]}
    vf={'afirmacoes':[fact]}
    assert S.exact_scope(report,vf)['n']['anchors'][0]['url']==u['source']
    ev['origem']='LOCAL';assert S.exact_scope(report,vf)=={}
    ev['origem']='REDE';ev['documento_original_sha256']='';assert S.exact_scope(report,vf)=={}
    ev['documento_original_sha256']='b'*64;verified['f2:1']=('f2','Outra frase.')
    assert S.exact_scope(report,vf)=={}

def test_archive_only_refusal_does_not_trigger_discovery(monkeypatch):
    monkeypatch.setattr(D,'discover',lambda *a:[{'mode':1}])
    n={'id':'n'}
    leads=A.candidate_leads({'triagem':[n]}, {}, {'n':(n,{})},None,
        lambda *a:pytest.fail('new discovery'),use_archive=True,archive_only=True)
    assert len(list(leads))==1
    with pytest.raises(ValueError,match='REQUIRES_RECOVERY'):
        A.select({}, {}, None, S.NoAcquisition(),archive_only=True)
