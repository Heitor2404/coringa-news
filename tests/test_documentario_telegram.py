import hashlib,json
import pytest
from scripts import documentario_telegram as D

@pytest.fixture(autouse=True)
def isolated_delivery_ledger(monkeypatch):
    # Telegram is mocked in this module; the durable state machine still
    # runs against a real temporary local ledger, never the owner's vault.
    monkeypatch.delenv('CORINGA_ORCAMENTO_TOKEN',raising=False)
    monkeypatch.setenv('CORINGA_CI_OFFLINE','1')

def test_production_ci_requires_vault_token(tmp_path,monkeypatch):
    from src.v4 import entrega_estado_e405 as EE
    monkeypatch.setenv('GITHUB_ACTIONS','true')
    monkeypatch.delenv('CORINGA_CI_OFFLINE',raising=False)
    with pytest.raises(EE.EntregaBloqueada,match='E405-ENTREGA-LIVRO-SEM-TOKEN'):
        EE.armazem(tmp_path,'test')

def fixture(tmp_path):
    v=tmp_path/'filme.mp4';v.write_bytes(b'fixture only')
    p=tmp_path/'props.json';p.write_text(json.dumps({'private_review_only':True,'preview':True,'duracao':75,'shots':[{'id':'x','type':'video'}]}))
    q={'publish':False,'visual_approval':'PENDING','voice_approval':'PENDING','duration':75,
       'props_sha256':hashlib.sha256(p.read_bytes()).hexdigest(),'video_sha256':hashlib.sha256(v.read_bytes()).hexdigest()}
    (tmp_path/'qa.json').write_text(json.dumps(q))
    return v

def test_private_delivery_mock(tmp_path,monkeypatch):
    v=fixture(tmp_path)
    monkeypatch.setattr(D,'verificar_video',lambda *a:None)
    monkeypatch.setattr(D.T,'chat_autorizado',lambda:('123',{'tipo':'private'}))
    monkeypatch.setattr(D.T,'_caber',lambda p:p)
    calls=[]
    def api(*args,**kwargs):
        calls.append(args);assert kwargs['retry_ambiguous'] is False;return {'message_id':1,'video':{'file_id':'test'}}
    monkeypatch.setattr(D.T,'_api',api)
    assert D.entregar(tmp_path,'teste')['enviado']
    assert len(calls)==1 and calls[0][0]=='sendVideo' and calls[0][2]==('video',v)

def test_tampered_video_never_calls_bot(tmp_path,monkeypatch):
    v=fixture(tmp_path);v.write_bytes(b'altered')
    monkeypatch.setattr(D.T,'chat_autorizado',lambda:pytest.fail('bot called before validation'))
    with pytest.raises(ValueError,match='HASH'):D.entregar(tmp_path,'teste')

def test_private_flag_required(tmp_path):
    fixture(tmp_path)
    p=tmp_path/'props.json';d=json.loads(p.read_text());d['private_review_only']=False;p.write_text(json.dumps(d))
    with pytest.raises(ValueError,match='PRIVADO'):D.validar(tmp_path)

def test_bot_failure_redacted(tmp_path,monkeypatch):
    fixture(tmp_path)
    monkeypatch.setattr(D,'verificar_video',lambda *a:None)
    def fail():raise RuntimeError('secret-value')
    monkeypatch.setattr(D.T,'chat_autorizado',fail)
    with pytest.raises(RuntimeError,match='E223-TELEGRAM') as exc:D.entregar(tmp_path,'teste')
    assert 'secret-value' not in str(exc.value)


def test_receipt_retry_does_not_resend(tmp_path,monkeypatch):
    v=fixture(tmp_path)
    monkeypatch.setattr(D,'verificar_video',lambda *a:None)
    monkeypatch.setattr(D.T,'chat_autorizado',lambda:('123',{}))
    monkeypatch.setattr(D.T,'_caber',lambda p:p)
    calls=[]
    def api(*args,**kwargs):calls.append(args);return {'message_id':9,'video':{'file_id':'test'}}
    monkeypatch.setattr(D.T,'_api',api)
    r=D.entregar(tmp_path,'teste')
    assert r['message_id']==9 and D.entregar(tmp_path,'teste')==r and len(calls)==1

def test_canonical_requires_bound_adherence(tmp_path,monkeypatch):
    fixture(tmp_path)
    from src.v4.formatos.aderencia_motor_e405 import VERSION
    p=tmp_path/'props.json';d=json.loads(p.read_text());d['documentary_contract_version']=VERSION;p.write_text(json.dumps(d))
    q=tmp_path/'qa.json';a=json.loads(q.read_text());a['props_sha256']=D.sha(p);q.write_text(json.dumps(a))
    with pytest.raises(ValueError,match='ADERENCIA-HASH'):D.validar(tmp_path)


@pytest.mark.parametrize('result',[{'message_id':1},{'message_id':1,'animation':{'file_id':'a'}},None])
def test_unconfirmed_or_wrong_delivery_never_retries(tmp_path,monkeypatch,result):
    fixture(tmp_path)
    monkeypatch.setattr(D,'verificar_video',lambda *a:None)
    monkeypatch.setattr(D.T,'chat_autorizado',lambda:('123',{}))
    monkeypatch.setattr(D.T,'_caber',lambda p:p)
    calls=[]
    def api(*args,**kwargs):calls.append(args);return result
    monkeypatch.setattr(D.T,'_api',api)
    with pytest.raises(RuntimeError,match='E223-TELEGRAM'):D.entregar(tmp_path,'teste')
    assert (tmp_path/'delivery-intent.json').is_file() and not (tmp_path/'delivery.json').exists()
    with pytest.raises(ValueError,match='INDETERMINADA'):D.entregar(tmp_path,'teste')
    assert len(calls)==1


def test_canonical_historical_slideshow_never_resends_even_if_old_report_was_pending(tmp_path,monkeypatch):
    fixture(tmp_path)
    from src.v4.formatos.aderencia_motor_e405 import VERSION
    p=tmp_path/'props.json';d=json.loads(p.read_text());d.update(documentary_contract_version=VERSION,shots=[{'id':'x','type':'photo','start':0,'end':75}]);p.write_text(json.dumps(d))
    report=tmp_path/'aderencia-cenas.json';report.write_text(json.dumps({'schema':VERSION,'publish':False,'status':'PENDING'}))
    q=tmp_path/'qa.json';a=json.loads(q.read_text());a.update(props_sha256=D.sha(p),adherence_sha256=D.sha(report),adherence_status='PENDING');q.write_text(json.dumps(a))
    monkeypatch.setattr(D.T,'chat_autorizado',lambda:pytest.fail('bot called'))
    with pytest.raises(ValueError,match='DIRECAO-INTEGRAL'):D.entregar(tmp_path,'reprovado')


@pytest.mark.parametrize('field',['adherence_status','audio_status'])
def test_rejected_film_never_calls_bot(tmp_path,monkeypatch,field):
    fixture(tmp_path)
    q=tmp_path/'qa.json';a=json.loads(q.read_text());a[field]='FAIL';q.write_text(json.dumps(a))
    monkeypatch.setattr(D.T,'chat_autorizado',lambda:pytest.fail('rejected film cannot be sent'))
    with pytest.raises(ValueError,match='ENTREGA-REPROVADA'):D.entregar(tmp_path,'reprovado')


def test_canonical_cannot_fall_back_to_legacy_delivery(tmp_path,monkeypatch):
    fixture(tmp_path)
    monkeypatch.setattr(D.T,'chat_autorizado',lambda:pytest.fail('missing identity proof'))
    with pytest.raises(ValueError,match='CANONICA-SEM-PROVA'):D.entregar(tmp_path,'legacy',canonical=True)


@pytest.mark.parametrize('identity',['PENDING','FAIL',None])
def test_every_scene_requires_measured_taiwan(tmp_path,monkeypatch,identity):
    fixture(tmp_path)
    from src.v4.formatos.aderencia_motor_e405 import VERSION
    p=tmp_path/'props.json';d=json.loads(p.read_text());d['documentary_contract_version']=VERSION;p.write_text(json.dumps(d))
    row={'id':'x','kind':'video','rules':{'TAIWAN':{'status':identity}} if identity else {}}
    report=tmp_path/'aderencia-cenas.json'
    report.write_text(json.dumps({'schema':VERSION,'publish':False,'status':'PENDING','scenes':[row],'errors':[],
        'direction':{'schema':'coringa.direction.integral.v1','full_documentary':True,'status':'PENDING','dynamic_candidates':['x']}}))
    q=tmp_path/'qa.json';a=json.loads(q.read_text());a.update(props_sha256=D.sha(p),adherence_sha256=D.sha(report),adherence_status='PENDING');q.write_text(json.dumps(a))
    monkeypatch.setattr(D.T,'chat_autorizado',lambda:pytest.fail('unverified Taiwan identity'))
    with pytest.raises(ValueError,match='TAIWAN-REPROVADA'):D.entregar(tmp_path,'unverified')
