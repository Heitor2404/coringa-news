import json,subprocess
from pathlib import Path
import pytest
from scripts.portao_recuperacao_e408 import authorize,EXPECTED,REF

def setup(tmp_path,*,request=None,extra=False):
    def git(*args):return subprocess.check_output(['git',*args],cwd=tmp_path,text=True).strip()
    git('init','-q');git('config','user.email','ci@example.invalid');git('config','user.name','CI')
    git('commit','--allow-empty','-qm','base');parent=git('rev-parse','HEAD')
    path='docs/arquitetura/execucoes/E408_RECUPERACAO_20261211_2.json'
    f=tmp_path/path;f.parent.mkdir(parents=True);f.write_text(json.dumps(EXPECTED if request is None else request))
    git('add',path)
    if extra:
        (tmp_path/'extra.txt').write_text('extra');git('add','extra.txt')
    git('commit','-qm','request');sha=git('rev-parse','HEAD')
    event=tmp_path/'event.json';event.write_text(json.dumps({'ref':REF,'before':parent,'after':sha,'forced':False,'created':False,'deleted':False}))
    env={'GITHUB_REF':REF,'GITHUB_RUN_ATTEMPT':'1','GITHUB_EVENT_NAME':'push','GITHUB_SHA':sha,'GITHUB_EVENT_PATH':str(event)}
    return path,env

def test_real_git_single_request(tmp_path):
    path,env=setup(tmp_path)
    assert authorize(tmp_path,env)==path
    with pytest.raises(ValueError,match='LAUNCH'):authorize(tmp_path,{**env,'GITHUB_RUN_ATTEMPT':'2'})

def test_reject_extra_change(tmp_path):
    _,env=setup(tmp_path,extra=True)
    with pytest.raises(ValueError,match='CHANGE'):authorize(tmp_path,env)

def test_reject_publication(tmp_path):
    _,env=setup(tmp_path,request={**EXPECTED,'publish':True})
    with pytest.raises(ValueError,match='REQUEST'):authorize(tmp_path,env)
