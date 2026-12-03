import hashlib
import pytest
from src.v4 import politica_aquisicao as P
from src.v4.aquisicao_documental import Transporte,AquisiçãoErro

class Response:
    status_code=200
    def __init__(self,parts,headers=None):self.parts=parts;self.headers=headers or {}
    def __enter__(self):return self
    def __exit__(self,*a):pass
    def iter_content(self,n):yield from self.parts
class Session:
    def __init__(self,r):self.r=r
    def get(self,*a,**k):return self.r

def test_tiers_and_unknown_not_semantic_approval():
    base={'tipo':'video','titulo':'lava fountain','consulta_origem':'lava fountain',
          'largura_declarada':1080,'altura_declarada':1920,'tamanho_declarado':20_000_000,
          'duracao_declarada':8,'direitos':'DECLARACAO_INDIVIDUAL_PENDENTE_AUDITORIA'}
    r=P.policy(base);assert r['score_preliminary']==100 and r['file_cap_bytes']==P.VIDEO_HARD_CAP
    assert not r['semantic_approval'] and not r['rights_approved']
    assert P.policy({**base,'altura_declarada':1080})['file_cap_bytes']==P.VIDEO_HIGH_CAP
    assert P.policy({'tipo':'video'})['file_cap_bytes']==P.VIDEO_CAP
    assert P.policy({'tipo':'foto'})['file_cap_bytes']==P.PHOTO_CAP
    assert P.efficiency(320_000_000,10)['mb_per_useful_second']==32
    assert P.efficiency(123,0)['mb_per_useful_second'] is None

def test_stream_file_and_budgets(tmp_path):
    raw=b'hello world';dest=tmp_path/'a.mp4'
    t=Transporte(session=Session(Response([raw[:5],raw[5:]],{'Content-Length':str(len(raw))})),max_bytes=100,disk_reserve=0)
    result=t.get_file('https://example.org/a',{'example.org'},20,dest)
    assert dest.read_bytes()==raw and result['sha256']==hashlib.sha256(raw).hexdigest()
    assert result['md5']==hashlib.md5(raw).hexdigest() and t.bytes==len(raw)
    assert not list(tmp_path.glob('.partial-*'))
    with pytest.raises(AquisiçãoErro,match='DESTINO_EXISTENTE'):t.get_file('https://example.org/a',{'example.org'},20,dest)

@pytest.mark.parametrize('parts,headers,lim,err',[
    ([b'a'],{'Content-Length':'100'},10,'CONTENT_LENGTH'),
    ([b'abc',b'def'],{},4,'LIMITE_BYTES'),
    ([b'abc'],{'Content-Length':'4'},10,'TRANSFERENCIA_INCOMPLETA')])
def test_partial_removed(tmp_path,parts,headers,lim,err):
    t=Transporte(session=Session(Response(parts,headers)),max_bytes=100,disk_reserve=0)
    with pytest.raises(AquisiçãoErro,match=err):t.get_file('https://example.org/a',{'example.org'},lim,tmp_path/'x')
    assert not list(tmp_path.iterdir())

def test_deadline_and_disk(tmp_path,monkeypatch):
    t=Transporte(session=Session(Response([b'x'])),clock=lambda:10,max_elapsed=0)
    with pytest.raises(AquisiçãoErro,match='TEMPO'):t.get_file('https://example.org/a',{'example.org'},5,tmp_path/'x')
    t=Transporte(session=Session(Response([b'x'])),disk_reserve=10**30)
    with pytest.raises(AquisiçãoErro,match='DISCO'):t.get_file('https://example.org/a',{'example.org'},5,tmp_path/'x')
    assert not list(tmp_path.iterdir())

def test_sample_uses_stream_without_memory_get(tmp_path,monkeypatch):
    from scripts import qa_pesquisa_documental_e246 as Q
    from PIL import Image
    import io
    f=io.BytesIO();Image.new('RGB',(800,800)).save(f,format='JPEG');raw=f.getvalue()
    c={'tipo':'foto','fonte':'usgs_pagina'}
    t=Transporte(session=Session(Response([raw],{'Content-Length':str(len(raw))})),disk_reserve=0)
    monkeypatch.setattr(Q,'usgs_receipt',lambda c,t:([{'url':'https://example.org/a.jpg'}],{'example.org'}))
    a,im,p=Q.sample(c,tmp_path,t)
    assert a['sha256']==hashlib.sha256(raw).hexdigest() and a['bytes']==len(raw) and im.size==(800,800)
    assert a['acquisition_policy']['effective_file_cap_bytes']==P.PHOTO_CAP
    assert p.read_bytes()==raw and len(list(tmp_path.iterdir()))==1
