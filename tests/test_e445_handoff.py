import json, zipfile
from pathlib import Path
import unittest, tempfile
from contextlib import contextmanager
@contextmanager
def raises(expected, match):
    with unittest.TestCase().assertRaisesRegex(expected, match):
        yield
from scripts.e445_handoff import unpack, receive, decision, scope, preflight, digest

def check_zip_paths_and_duplicates(tmp_path):
    z=tmp_path/'x.zip'
    for item in ('../outside','/absolute','a/../../outside','a\\evil'):
        with zipfile.ZipFile(z,'w') as f:
            f.writestr(item,'bad')
        with raises(ValueError,match='ARCHIVE_PATH'):
            unpack(z,tmp_path/'extract')
        assert not (tmp_path/'extract').exists()
    assert not (tmp_path/'outside').exists()

def check_exact_restore_conflict(tmp_path):
    z=tmp_path/'a.zip'
    with zipfile.ZipFile(z,'w') as f:
        f.writestr('estagio/revisao.json','{}')
    root=tmp_path/'r'
    payload=receive(z,root,digest(z))
    assert (payload/'estagio/revisao.json').is_file()
    assert receive(z,root)==payload
    with raises(ValueError,match='HASH'):
        receive(z,root,'0'*64)
    with zipfile.ZipFile(z,'a') as f:
        f.writestr('new','different')
    with raises(ValueError,match='CONFLICT'):
        receive(z,root)

def check_gate_never_promotes_incomplete_or_unready():
    s={'estado':'PRONTO_PARA_VOZ_APROVADA'}
    p={'full':True,'duration_s':64,'tela_aprovada':True}
    g={'pronto_para_tts':True,'capacidade_s':65}
    assert decision(s,p,g,{})['status']=='READY_FOR_CANONICAL_VOICE_HANDOFF'
    for a,b,c,d in [
        ({'estado':'BLOQUEADO'},p,g,{}),(s,{**p,'full':False},g,{}),
        (s,p,{**g,'capacidade_s':60},{}),(s,{**p,'duration_s':60},g,{}),
        (s,p,g,{'missing_core_units':['f1:1']}),(s,{**p,'tela_aprovada':False},g,{})]:
        r=decision(a,b,c,d)
        assert r['status']=='BLOCKED_CANONICAL_PREFLIGHT'
        assert r['publish'] is False and r['voice_generated'] is False

def check_preflight_calls_existing_pipeline_without_render_or_network(tmp_path):
    p=tmp_path/'payload'
    (p/'estagio/originais').mkdir(parents=True)
    for f,x in [('estado.json',{'estado':'BLOQUEADO','caso':'x','publicar':False,'custo_usd':0}),
                ('caso.json',{'id':'x'}),('estagio/revisao.json',{'case':{'id':'x'}})]:
        (p/f).write_text(json.dumps(x))
    def run(stage,out,**kwargs):
        assert stage==p/'estagio'
        assert kwargs=={'store':None,'rede':False,'render':False}
        out.mkdir()
        (out/'strict-gate.json').write_text(json.dumps({'pronto_para_tts':False,'capacidade_s':49}))
        (out/'editorial.json').write_text(json.dumps({'missing_core_units':['f1:1']}))
        return {'full':False,'duration_s':30,'tela_aprovada':True}
    r=preflight(p,tmp_path/'out',runner=run)
    assert r['status']=='BLOCKED_CANONICAL_PREFLIGHT' and r['capacity_s']==49
    assert r['input_review_sha256']==digest(p/'estagio/revisao.json')
    (p/'caso.json').write_text('{"id":"wrong"}')
    with raises(ValueError,match='SCOPE'):
        scope(p)

class LocalTests(unittest.TestCase):
    def test_zip(self):
        with tempfile.TemporaryDirectory() as d: check_zip_paths_and_duplicates(Path(d))
    def test_restore(self):
        with tempfile.TemporaryDirectory() as d: check_exact_restore_conflict(Path(d))
    def test_gate(self): check_gate_never_promotes_incomplete_or_unready()
    def test_preflight(self):
        with tempfile.TemporaryDirectory() as d: check_preflight_calls_existing_pipeline_without_render_or_network(Path(d))
