import json,hashlib
from src.v4 import fontes_cientificas as F
from src.v4 import acervo_v4 as A

class Response:
    status_code=200
    def __init__(self,obj):self.obj=obj
    def __enter__(self):return self
    def __exit__(self,*args):pass
    def iter_content(self,n):yield json.dumps(self.obj).encode()

class Session:
    def __init__(self,rows):self.rows=iter(rows)
    def request(self,method,url,**kw):
        assert kw['allow_redirects'] is False
        return Response(next(self.rows))

def article(license='https://creativecommons.org/licenses/by/4.0/'):
    return {'id':7,'doi':'10.1234/example','title':'Observed movement','authors':[{'full_name':'Test Author'}],
       'url_public_html':'https://figshare.com/articles/media/example/7','license':{'url':license},
       'files':[{'id':8,'name':'movie.mp4','size':100,'download_url':'https://ndownloader.figshare.com/files/8','computed_md5':'a'*32},
                {'id':9,'name':'thumb.jpg','size':100,'download_url':'https://ndownloader.figshare.com/files/9','computed_md5':'b'*32}]}

def test_explicit_license_file_identity_and_kind():
    v=F.candidatos('movement','video',session=Session([[{'id':7}],article()]))
    assert len(v)==1 and v[0]['source_id']=='7:8'
    c=A._candidato_documental(v[0],'figshare','video')
    assert c['recibo_cientifico']['doi']=='10.1234/example'
    assert c['direitos']=='DECLARACAO_INDIVIDUAL_PENDENTE_AUDITORIA' and not c['publicar']

def test_reject_nc_unknown_embargo_and_spoof():
    for lic in ('https://creativecommons.org/licenses/by-nc/4.0/',''):
        assert F.candidatos('movement','video',session=Session([[{'id':7}],article(lic)]))==[]
    d=article();d['is_embargoed']=True
    assert F.candidatos('movement','video',session=Session([[{'id':7}],d]))==[]
    assert not F.safe_url('https://ndownloader.figshare.com.evil.test/files/8',F.HOSTS)
    assert not F.safe_url('http://ndownloader.figshare.com/files/8',F.HOSTS)

def test_md5_integrity_before_decoder(tmp_path):
    from scripts.qa_pesquisa_documental_e246 import sample
    import pytest
    c=A._candidato_documental(F.candidatos('movement','video',session=Session([[{'id':7}],article()]))[0],'figshare','video')
    class T:
        def get(self,*a,**kw):return b'x'*100
    with pytest.raises(ValueError,match='FIGSHARE_INTEGRIDADE'):sample(c,tmp_path,T())


def test_verified_storage_redirect_is_bound_to_exact_file():
    assert F.file_redirect(8,'https://s3-eu-west-1.amazonaws.com/pfigshare-u-files/8/movie.mp4?signature=x')
    assert not F.file_redirect(8,'https://s3-eu-west-1.amazonaws.com/pfigshare-u-files/9/movie.mp4')
    assert not F.file_redirect(8,'https://s3-eu-west-1.amazonaws.com/another-bucket/8/movie.mp4')
    assert not F.file_redirect(8,'https://evil.example/files/8')
    assert not F.file_url(8,'https://ndownloader.figshare.com/files/9')

def test_canonical_transport_receives_verified_redirect_and_exact_size(tmp_path):
    from scripts.qa_pesquisa_documental_e246 import sample
    import pytest
    c=A._candidato_documental(F.candidatos('movement','video',session=Session([[{'id':7}],article()]))[0],'figshare','video')
    class T:
        def get_file(self,url,hosts,cap,dest,*,redirect_policy):
            assert cap==100
            assert 's3-eu-west-1.amazonaws.com' in hosts
            assert redirect_policy(url,'https://s3-eu-west-1.amazonaws.com/pfigshare-u-files/8/movie.mp4')
            assert not redirect_policy(url,'https://s3-eu-west-1.amazonaws.com/pfigshare-u-files/9/movie.mp4')
            dest.write_bytes(b'x'*100)
            return {'bytes':100,'sha256':hashlib.sha256(b'x'*100).hexdigest(),'md5':hashlib.md5(b'x'*100).hexdigest()}
    with pytest.raises(ValueError,match='FIGSHARE_INTEGRIDADE'):sample(c,tmp_path,T())
    assert not list(tmp_path.iterdir())
    c['recibo_cientifico']['file_id']=9
    with pytest.raises(ValueError,match='FIGSHARE_RECIBO'):sample(c,tmp_path,T())


def test_collection_shared_discovery_uses_individual_rights(monkeypatch):
    from src.v4 import fontes_catalogos_e405 as C
    monkeypatch.setattr(F.time,'sleep',lambda _:None)
    class T:
        def __init__(self):self.urls=[]
        def get(self,url,*args):
            self.urls.append(url)
            return json.dumps([{'id':7}] if '/collections/' in url else article()).encode()
    t=T()
    assert C.discover_scientific(['hydroelectric dam turbine'],t)==([],[]) and not t.urls
    leads,errors=C.discover_scientific(['humpback whale foraging'],t)
    assert not errors and len(leads)==1 and len(t.urls)==2
    candidates=list(C.acquisition_leads({'leads':leads}))
    assert len(candidates)==1 and candidates[0]['fonte']=='figshare'
    assert candidates[0]['source_id']=='7:8' and not candidates[0]['publicar']


def test_scientific_receipt_survives_canonical_bridge():
    from src.v4.formatos import ponte_cobertura_filme as P,filme_editorial as E
    c=A._candidato_documental(F.candidatos('movement','video',session=Session([[{'id':7}],article()]))[0],'figshare','video')
    acquisition={'sha256':'f'*64,'bytes':100,'url_adquirida':c['url']}
    asset=P.licenca_documental(c,acquisition)
    assert asset and E.recibo_documental_valido(asset)
    assert asset['rights_status']=='REVIEW_PENDING'
    rec={'publicar':False,'direitos_aprovados':False,'aquisicao':acquisition,'fonte':'figshare','pagina':c['pagina'],'recibos':{'recibo_cientifico':c['recibo_cientifico']}}
    local={**c,'fonte':'biblioteca_v3','recibo_restaurado':rec}
    assert E.recibo_documental_valido(P.licenca_documental(local,acquisition))
    assert P.licenca_documental(c,{**acquisition,'bytes':101}) is None
    assert P.licenca_documental(c,{**acquisition,'url_adquirida':'https://ndownloader.figshare.com/files/9'}) is None
    assert P.licenca_documental({**c,'pagina':'https://evil.example/7'},acquisition) is None
    assert P.licenca_documental({**c,'credito':'Unrelated author'},acquisition) is None
