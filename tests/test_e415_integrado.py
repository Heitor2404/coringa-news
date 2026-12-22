
import hashlib,json
from pathlib import Path
import numpy as np,pytest
from scripts import e415_selected_wan as W,e415_delivery as D
from src.v4.formatos import tela_e414 as T
from src import voz_voxcpm_e412 as V

def entry(path):
    return {'kind':'video','cap':3.,'min':1.4,'window':{'source_in_seconds':0.},'need':{'id':'n','necessidade':'registro','mostrar':'Mostrar barcos','papel_visual':'acao','fatos':['f1']},'candidate':{'titulo':'Fishing boats','local_source':str(path),'licenca':'PD','aquisicao':{'width':1280,'height':720,'duration_s':9.,'sha256':hashlib.sha256(path.read_bytes()).hexdigest()}},'framing':{'pontos':[{'at':0.,'area_essencial':[0,0,1,1]}]}}

def test_selected_wan_queue_and_no_gpu(tmp_path,monkeypatch):
    p=tmp_path/'src.mp4';p.write_bytes(b'fixture');e=entry(p)
    rows=W.tasks({'a':e,'b':e});assert len(rows)==1 and rows[0]['request']['coverage_credit'] is False
    store=W.J.Store(tmp_path/'store')
    report=W.process({'a':e},store);assert report['rows'][0]['status']=='QUEUED_NO_NEW_GPU'
    called=[]
    monkeypatch.setattr(W.J,'fulfil',lambda *args,**kw: called.append(args) or {'state':'DEFERRED'})
    with pytest.raises(ValueError,match='AUTHORIZATION'):W.process({'a':e},store,[object()])
    monkeypatch.setattr(W.S,'reviewer_available',lambda:True)
    result=W.process({'a':e,'b':e},store,[object()],allow_generation=True)
    assert len(called)==1 and result['new_attempts']==1 and not result['coverage_credit']
    e['candidate']['titulo']='GOES satellite loop';assert not W.tasks({'a':e})

def test_technical_source_text_not_cropped(tmp_path):
    p=tmp_path/'src';p.write_bytes(b'fixture');e=entry(p)
    e['candidate']['titulo']='GOES satellite loop';e['candidate']['protect_source_text']=True
    q=T.planejar(e,rapido=True);assert q['modo']=='INTEGRAL' and not q['vazio_evitavel']

def test_camera_vertical_tracking(tmp_path):
    p=tmp_path/'src';p.write_bytes(b'fixture');e=entry(p)
    e['candidate']['aquisicao'].update(width=1080,height=2400)
    e['framing']['pontos']=[{'at':0.,'area_essencial':[.2,.05,.8,.2]},{'at':2.,'area_essencial':[.2,.8,.8,.95]}]
    q=T.planejar(e,rapido=True);assert q['modo']=='ACOMPANHA' and q['camera'][-1][2]>q['camera'][0][2]

def test_cached_voice_does_not_load_model(tmp_path,monkeypatch):
    from scripts import e412_voxcpm_cpu as C
    monkeypatch.setattr(V,'verify_reference',lambda p:Path(p))
    monkeypatch.setattr(C,'load_model',lambda *a,**k:pytest.fail('unexpected model load'))
    text='Uma frase de teste.'
    k=hashlib.sha256(json.dumps([V.REVISION,V.REFERENCE_SHA,V.STYLE,text,'cpu',10,True,42,'voxcpm-2.0.3'],ensure_ascii=False).encode()).hexdigest()
    cache=tmp_path/'cache';cache.mkdir()
    a=cache/(k+'.npy');np.save(a,np.full(V.REFERENCE_RATE,.1,dtype=np.float32))
    (cache/(k+'.sha256')).write_text(hashlib.sha256(a.read_bytes()).hexdigest())
    r=V.synthesize(text,tmp_path/'voz.wav',tmp_path/'reference.wav',chunk_cache=cache)
    assert r['chunks'][0]['cache_hit'] and r['duration_s']==1

def test_delivery_fail_closed(tmp_path):
    (tmp_path/'filme.mp4').write_bytes(b'fixture')
    (tmp_path/'props.json').write_text(json.dumps({'preview':True,'private_review_only':True,'shots':[{'id':'x','type':'video'}]}))
    q={'publish':False,'video_sha256':D.sha(tmp_path/'filme.mp4'),'props_sha256':D.sha(tmp_path/'props.json'),'width':1080,'height':1920,'duration':65,'deterministic_status':'PASS','pixel_review_status':'PENDING','audio_status':'MEASURED_PASS'}
    qa=tmp_path/'qa.json';qa.write_text(json.dumps(q))
    assert D.gate(tmp_path)=='BLOCKED_PIXEL_REVIEW_STATUS'
    q['pixel_review_status']='PASS';qa.write_text(json.dumps(q))
    assert D.gate(tmp_path)=='BLOCKED_SCREEN_MISSING'
    s=tmp_path/'qa-tela-e414.json';s.write_text(json.dumps({'publicar':False,'video_sha256':q['video_sha256'],'props_sha256':q['props_sha256'],'aprovada':True}))
    q['screen_sha256']=D.sha(s);qa.write_text(json.dumps(q))
    assert D.gate(tmp_path)=='BLOCKED_FINAL_SYNC'
    n=tmp_path/'narracao.json';n.write_text(json.dumps({'audio_sha256':'a'*64}))
    f=tmp_path/'sincronia-final-e428.json'
    f.write_text(json.dumps(dict(status='PASS',publish=False,video_sha256=q['video_sha256'],audio_sha256='a'*64,
        narration_sha256=D.sha(n),active_windows=64,min_correlation=.98,max_offset_ms=1)))
    q.update(final_sync_status='PASS',final_sync_sha256=D.sha(f));qa.write_text(json.dumps(q))
    assert D.gate(tmp_path)=='READY_PRIVATE_CANONICAL'
    n.write_text('{}');assert D.gate(tmp_path)=='BLOCKED_FINAL_SYNC_BINDING'
    s.write_text('{}');assert D.gate(tmp_path)=='BLOCKED_SCREEN_BINDING'

def test_no_gpu_probe_for_cached_shots_or_local_finish(tmp_path,monkeypatch):
    p=tmp_path/'src.mp4';p.write_bytes(b'fixture');e=entry(p)
    store=W.J.Store(tmp_path/'store')
    class Ready:
        def buscar(self,*a):return True
    def probe():pytest.fail('cache must not query GPU')
    opts=dict(provider_factory=probe,allow_generation=True)
    assert W.process({'a':e},store,index=Ready(),**opts)['ready']==1
    assert W.process({},store,**opts)['new_attempts']==0
    job=W.tasks({'a':e})[0]
    (store.job(job['key'])/'raw.mp4').write_bytes(b'raw')
    def finish(store,request,source,providers,master):
        assert providers==[] and master
        return {'master':{'sha256':'a'*64}}
    monkeypatch.setattr(W.J,'fulfil',finish)
    report=W.process({'a':e},store,**opts)
    assert report['new_attempts']==0 and report['ready']==0 and report['rows'][0]['status']=='MASTER_SEMANTIC_REVIEW_PENDING'

