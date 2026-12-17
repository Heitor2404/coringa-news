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

NOVA='https://science.nasa.gov/svs/gravity-waves/'
ARQ='https://assets.science.nasa.gov/content/dam/science/cds/svs/a030000/a030100/a030165/file_1080p15.mp4'
PG=('<a href="'+ARQ.replace('1080','2160')+'">x</a><a href="'+ARQ+'">file (Original)</a><a href="'+ARQ.replace('a030165','a030166')+'">vizinho</a>'
    '<p>This page was originally published on the NASA Scientific Visualization Studio website as <a href="#">visualization ID #30165</a>.</p>').encode()

def test_pagina_migrada_prova_o_id_e_so_aceita_arquivo_dele():
    class T:
        def get(self,u,hosts,lim,redirect_policy=None):
            assert u==PAGE and hosts=={S.HOST,S.NOVO} and redirect_policy(u,NOVA) and redirect_policy(u,NOVA.rstrip('/')) and redirect_policy(u,PAGE[:-1])
            assert not any(redirect_policy(u,x) for x in('https://svs.gsfc.nasa.gov/99999/','https://science.nasa.gov/svs/','https://science.nasa.gov/mission/x/','https://outro.gov/svs/abc/'))
            return PG
    c={'tipo':'video','pagina':PAGE,'source_id':PAGE,'url':PAGE};v,h=S.choices(c,T())
    assert [x['url'] for x in v]==[ARQ,ARQ.replace('1080','2160')] and S.MIDIA in h and c['recibo_svs']['svs_id']==30165
    a={'sha256':'a'*64,'bytes':9,'url_adquirida':ARQ};c.update(fonte='nasa_svs')
    assert P.licenca_documental(c,a) and P.licenca_documental(c,{**a,'url_adquirida':ARQ.replace('a030165','a030166')}) is None
    assert S.parse(NOVA,PG)['svs_id']==30165
    with pytest.raises(ValueError,match='IDENTIDADE'):S.parse('https://svs.gsfc.nasa.gov/30166/',PG)
    with pytest.raises(ValueError,match='SEM-ID'):S.parse(NOVA,HTML)

def test_busca_e_rota_da_svs_no_endereco_novo():
    import json
    from src.v4 import descoberta_web_aberta_e410 as W
    from src.v4.autonomia_e411 import aquisicao as AQ
    class T:
        def get(self,u,h,l):
            assert u.startswith('https://science.nasa.gov/wp-json/wp/v2/search?')
            return json.dumps([{'title':'Blog','url':'https://science.nasa.gov/blogs/x/'},{'title':'NASA&#8217;s waves','url':NOVA}]).encode()
    r=W.svs(T(),'web','gravity waves');assert [x['page'] for x in r]==[NOVA] and r[0]['title']=='NASA’s waves'
    assert AQ.rotear(r[0])==('nasa_svs',NOVA)
