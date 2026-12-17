import pytest
from src.v4 import fontes_svs_e410 as S
from src.v4.formatos import ponte_cobertura_filme as P
PAGE='https://svs.gsfc.nasa.gov/30165/'
URL='https://svs.gsfc.nasa.gov/vis/a030000/a030100/a030165/file.mp4'
HTML=b'<p>Please give credit for this item to: NASA/Goddard Space Flight Center</p><a href="/vis/a030000/a030100/a030165/file.mp4">file.mp4 (4096x2304) [23.3 MB]</a><a href="https://evil.example/file.mp4">other</a>'
def test_svs_source_receipt():
    r=S.parse(PAGE,HTML,'file.mp4')
    assert len(r['variantes'])==1 and r['variantes'][0]['width']==4096
    a={'sha256':'a'*64,'bytes':23300000,'url_adquirida':URL}
    c={'fonte':'nasa_svs','recibo_svs':r,'pagina':PAGE,'credito':S.CREDIT,'licenca':'REVIEW_PENDING'}
    assert P.licenca_documental(c,a)
    assert P.licenca_documental(c,{**a,'url_adquirida':'https://evil.example/file.mp4'}) is None
def test_reject_unlinked_file():
    with pytest.raises(ValueError):S.parse(PAGE,HTML,'not-listed.mp4')

def test_pagina_que_redireciona_para_http_e_lida_na_outra_forma_oficial():
    class T:
        vistos=[]
        def get(self,u,hosts,lim,redirect_policy=None):
            self.vistos.append(u);assert redirect_policy(u,PAGE.rstrip('/')) and not redirect_policy(u,'https://svs.gsfc.nasa.gov/99999/') and not redirect_policy(u,'https://outro.gov/30165/')
            if u.endswith('/'):raise RuntimeError('REDIRECT_PENDENTE_301 http://svs.gsfc.nasa.gov/30165')
            return ('<p>Please give credit for this item to: NASA/Goddard Space Flight Center</p><a href="'+URL+'">1920 x 1080 mp4 10 MB</a>').encode()
    c={'tipo':'video','pagina':PAGE,'source_id':PAGE,'url':PAGE};v,h=S.choices(c,T())
    assert T.vistos==[PAGE,PAGE.rstrip('/')] and v[0]['url']==URL and c['recibo_svs']['pagina']==PAGE
