from pathlib import Path
import pytest
from scripts import e437_vector_bundle as V
from scripts import animacoes_externas_e406 as A

def test_exact_archive_recovery_no_redownload(tmp_path,monkeypatch):
    names=['mode1.svg','mode1.mp4','mode1-proof.json'];calls=[]
    class T:
        def existe(self,k):return k in names
        def baixar(self,k,d):calls.append(k);d.write_text(k)
    def check(folder,mode):
        assert mode==1 and all((folder/k).read_text()==k for k in names)
        return {'sha256':V.HASHES[mode]}
    monkeypatch.setattr(V,'check',check)
    c=V.D.candidate(1)
    orig,video,q=V.recover(c,tmp_path,open_archive=lambda tag:T())
    assert orig.name==names[0] and video.name==names[1] and q['sha256']==V.HASHES[1]
    assert V.recover(c,tmp_path,open_archive=lambda tag:pytest.fail('duplicate vault read'))==(orig,video,q)
    assert calls==names

def test_incomplete_or_tampered_archive_never_promoted(tmp_path,monkeypatch):
    c=V.D.candidate(1)
    class T:
        def existe(self,k):return k!='mode1-proof.json'
    with pytest.raises(ValueError,match='INCOMPLETE'):
        V.recover(c,tmp_path,open_archive=lambda tag:T())
    class Bad:
        def existe(self,k):return True
        def baixar(self,k,d):d.write_bytes(b'tampered')
    with pytest.raises(ValueError,match='PINNED_BYTES'):
        V.recover(c,tmp_path,open_archive=lambda tag:Bad())
    assert not (tmp_path/'archive-mode1').exists()
    with pytest.raises(ValueError,match='CANDIDATE'):
        V.recover({**c,'sha256':'0'*64},tmp_path,open_archive=lambda tag:pytest.fail('wrong scope'))

def test_selector_uses_archive_but_never_bypasses_review(tmp_path,monkeypatch):
    c=V.D.candidate(1);original=tmp_path/'source.svg';video=tmp_path/'source.mp4'
    original.write_bytes(b'synthetic svg');video.write_bytes(b'synthetic mp4')
    c={**c,'sha256':A.sha(original)}
    n={'id':'n1','necessidade':'lacuna_explicativa','sujeito':'usina reversivel','mostrar':'agua descendo','fatos':['f1'],'lacuna':'mecanismo'}
    u={'text':'Na usina reversível a água desce pela turbina.','source':'https://example.gov/fixture'}
    report={'triagem':[n],'cobertura':[{'necessidade_id':'n1','estado':'LACUNA_PENDENTE'}]}
    monkeypatch.setattr(A,'obligations',lambda *args:[(n,u,True)])
    monkeypatch.setattr(V.D,'discover',lambda *args:[c])
    monkeypatch.setattr(A,'licensed',lambda x:x==c)
    from scripts import entregas_integral_e405 as E
    monkeypatch.setattr(E,'animation_leads',lambda *args:[{'id':'n1','status':'fixture','candidatos':[]}])
    class T:
        def get_file(self,*args):pytest.fail('new acquisition')
    calls=[]
    def recover(candidate,root):
        calls.append(candidate)
        return original,video,{'sha256':A.sha(video)}
    def refuse(need,unit,candidate,dest,frames,ask):
        assert unit==u and frames==168 and dest.read_bytes()==video.read_bytes()
        return {'status':'FAIL'}
    result,audit=A.select(report,{},tmp_path/'stage',T(),search=lambda q:[],
        reviewer=refuse,run=123,vector_recover=recover)
    assert not result and len(calls)==1
    row=audit['routes'][0]['candidates'][0]
    assert row['reuse']=='PRIVATE_VECTOR_ARCHIVE' and row['status']=='REVISAO_NAO_APROVADA'

def test_archive_first_lazy_discovery_and_fallback(monkeypatch):
    c=V.D.candidate(1);n1={'id':'n1'};n2={'id':'n2'};u={}
    eligible={'n1':(n1,u),'n2':(n2,u)}
    limited={'triagem':[n1,n2]};calls=[];result={}
    monkeypatch.setattr(V.D,'discover',lambda n,u:[c] if n['id']=='n1' else [])
    def external(report,packets,search):
        calls.append([n['id'] for n in report['triagem']])
        return [{'id':n['id'],'status':'external','candidatos':[]} for n in report['triagem']]
    gen=A.candidate_leads(limited,result,eligible,None,external,use_archive=True)
    assert next(gen)['candidatos']==[c] and calls==[]
    result['n1']={'private_candidate':True}
    assert [lead['id'] for lead in gen]==['n2'] and calls==[['n2']]
    calls.clear();result.clear()
    gen=A.candidate_leads(limited,result,eligible,None,external,use_archive=True)
    assert next(gen)['id']=='n1' and not calls
    assert [lead['id'] for lead in gen]==['n1','n2'] and calls==[['n1','n2']]
    calls.clear()
    gen=A.candidate_leads({'triagem':[n1]},result,{'n1':(n1,u)},None,external,use_archive=True)
    assert next(gen)['id']=='n1'
    result['n1']={'private_candidate':True}
    assert list(gen)==[] and not calls
