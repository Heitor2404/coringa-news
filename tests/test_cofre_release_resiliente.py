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
        if args[0]=='api' and '/releases/42/assets?' in args[1]:
            return r(out=assets.copy())
        if args[0]=='api':
            return r(out=[{'id':42,'tag_name':tag,'draft':True,'assets':assets[:1]}] if assets else [])
        if args[:2]==['release','create']:
            if mode=='delayed':
                assets.extend([asset(f),asset(g)]);return r()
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


def test_delayed_success_reconciles_without_duplicate_write(tmp_path):
    tag,paths,run,calls=fake(tmp_path,'delayed')
    checks=[]
    def lag(args):
        r=run(args)
        if args[0]=='api' and '/releases/42/assets?' in args[1]:
            checks.append(args)
            if len(checks)==1:
                return SimpleNamespace(returncode=0,stdout=json.dumps(json.loads(r.stdout)[:1]),stderr='')
        return r
    archive(tag,paths,run=lag,pause=lambda _:None)
    assert len(checks)==2
    assert sum(x[:2]==['release','create'] for x in calls)==1
    assert not any(x[:2]==['release','upload'] for x in calls)

def test_complete_inventory_uses_paginated_assets_not_embedded_subset(tmp_path):
    paths=[]
    for i in range(103):
        p=tmp_path/f'asset-{i}.json';p.write_text(str(i));paths.append(p)
    assets=[{'name':p.name,'size':p.stat().st_size,'digest':'sha256:'+hashlib.sha256(p.read_bytes()).hexdigest()} for p in paths]
    queries=[]
    def run(args):
        queries.append(args)
        if args[:2]==['api','repos/Heitor2404/coringa-cofre']:out={'private':True,'id':1454059520}
        elif args[:2]==['release','view']:out={'isDraft':True,'tagName':'review-test'}
        elif '/releases/42/assets?' in args[1]:out=assets[:100] if args[1].endswith('page=1') else assets[100:]
        elif args[0]=='api':out=[{'id':42,'tag_name':'review-test','draft':True,'assets':assets[:30]}]
        else:raise AssertionError(args)
        return SimpleNamespace(returncode=0,stdout=json.dumps(out),stderr='')
    archive('review-test',paths,run=run,pause=lambda _:None)
    assert any('/assets?' in q[1] and q[1].endswith('page=2') for q in queries)
    assert not any(q[:2] in (['release','create'],['release','upload']) for q in queries)


def test_exact_release_id_reconciles_when_catalogue_is_stale(tmp_path):
    p=tmp_path/'report.json';p.write_text('{}')
    assets=[{'name':p.name,'size':p.stat().st_size,'digest':'sha256:'+hashlib.sha256(p.read_bytes()).hexdigest()}]
    created=False;calls=[]
    def run(args):
        nonlocal created
        calls.append(args)
        code=0;err=''
        if args[:2]==['api','repos/Heitor2404/coringa-cofre']:out={'private':True,'id':1454059520}
        elif args[:2]==['release','view']:
            if created:out={'isDraft':True,'tagName':'review-test','apiUrl':'https://api.github.com/repos/Heitor2404/coringa-cofre/releases/42'}
            else:out=None;code=1;err='release not found'
        elif args[:2]==['release','create']:created=True;out=None
        elif args[0]=='api' and args[1].endswith('/releases/42'):out={'id':42,'tag_name':'review-test','draft':True}
        elif args[0]=='api' and '/releases/42/assets?' in args[1]:out=assets
        elif args[0]=='api' and '/releases?' in args[1]:out=[]
        else:raise AssertionError(args)
        return SimpleNamespace(returncode=code,stdout=json.dumps(out) if out is not None else '',stderr=err)
    archive('review-test',[p],run=run,pause=lambda _:None)
    assert sum(a[:2]==['release','create'] for a in calls)==1
    assert sum(a[0]=='api' and a[1].endswith('/releases/42') for a in calls)==1
    assert not any(a[:2]==['release','upload'] for a in calls)


def test_e406_limite_secundario_espera_e_envia_em_lotes(tmp_path,monkeypatch):
    """Secondary (content-creation) limit is temporary: wait longer, keep the
    already uploaded batches, never re-send or clobber; many files go in batches."""
    from scripts import cofre_release_resiliente as C
    monkeypatch.setattr(C,'LOTE',2)
    paths=[]
    for k in range(5):
        p=tmp_path/f'f{k}.json';p.write_bytes(b'x'*(k+1));paths.append(p)
    def asset(p):return {'name':p.name,'size':p.stat().st_size,'digest':'sha256:'+hashlib.sha256(p.read_bytes()).hexdigest()}
    def r(code=0,out=None,err=''):return SimpleNamespace(returncode=code,stdout=json.dumps(out) if out is not None else '',stderr=err)
    assets=[];calls=[];pausas=[]
    def run(args):
        calls.append(args)
        if args[:2]==['api','repos/Heitor2404/coringa-cofre']:return r(out={'private':True,'id':1454059520})
        if args[:2]==['release','view']:return r(1,err='release not found')
        if args[0]=='api' and '/releases/42/assets?' in args[1]:return r(out=assets.copy())
        if args[0]=='api':return r(out=[{'id':42,'tag_name':'review-lote','draft':True}] if assets else [])
        files=[a for a in args[2:] if a.endswith('.json')]
        assert len(files)<=2 and '--clobber' not in args
        if args[:2]==['release','upload'] and sum(x[:2]==['release','upload'] for x in calls)==1:
            return r(1,err='HTTP 403: You have exceeded a secondary rate limit. Please wait a few minutes')
        assets.extend(asset(Path(f)) for f in files);return r()
    from pathlib import Path
    archive('review-lote',paths,run=run,pause=pausas.append)
    assert sorted(a['name'] for a in assets)==[p.name for p in paths]
    assert 75 in pausas and sum(x[:2]==['release','create'] for x in calls)==1
