import hashlib,json
from types import SimpleNamespace
import pytest
from scripts.cofre_release_resiliente import archive

def fake(tmp,mode):
    f=tmp/'portrait.mp4';f.write_bytes(b'video')
    g=tmp/'baseline.mp4';g.write_bytes(b'base')
    tag='review-test'
    calls=[];assets=[]
    def asset(p):return {'name':p.name,'size':p.stat().st_size,'digest':'sha256:'+hashlib.sha256(p.read_bytes()).hexdigest()}
    def r(code=0,out=None,err=''):return SimpleNamespace(returncode=code,stdout=json.dumps(out) if out is not None else '',stderr=err)
    def run(args):
        calls.append(args)
        if args[:2]==['api','repos/Heitor2404/coringa-cofre']:return r(out={'private':True,'id':1454059520})
        if args[:2]==['release','view']:return r(1,err='release not found')
        if args[0]=='api':
            return r(out=[{'tag_name':tag,'draft':True,'assets':assets.copy()}] if assets else [])
        if args[:2]==['release','create']:
            if mode=='permanent':return r(1,err='HTTP 403')
            if mode=='partial':
                assets.append(asset(f));return r(1,err='HTTP 500')
            if mode=='divergent':
                a=asset(f);a['digest']='sha256:'+'0'*64;assets.append(a);return r(1,err='HTTP 500')
            if sum(x[:2]==['release','create'] for x in calls)==1:return r(1,err='HTTP 500')
            assets.extend([asset(f),asset(g)]);return r()
        if args[:2]==['release','upload']:
            assert str(f) not in args and str(g) in args and '--clobber' not in args
            assets.append(asset(g));return r()
        raise AssertionError(args)
    return tag,[f,g],run,calls

@pytest.mark.parametrize('mode',['transient','partial'])
def test_recover(tmp_path,mode):
    tag,paths,run,calls=fake(tmp_path,mode)
    archive(tag,paths,run=run,pause=lambda _:None)
    assert sum(x[:2]==['release','create'] for x in calls)==(2 if mode=='transient' else 1)
    assert sum(x[:2]==['release','upload'] for x in calls)==(1 if mode=='partial' else 0)

@pytest.mark.parametrize('mode,error',[('permanent','HTTP 403'),('divergent','DIVERGENTE')])
def test_refuse(tmp_path,mode,error):
    tag,paths,run,calls=fake(tmp_path,mode)
    with pytest.raises((RuntimeError,ValueError),match=error):archive(tag,paths,run=run,pause=lambda _:None)
    assert sum(x[:2]==['release','create'] for x in calls)==1
    assert not any(x[:2]==['release','upload'] for x in calls)
