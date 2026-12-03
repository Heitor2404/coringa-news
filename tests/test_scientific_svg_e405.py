from src import acervo as A
from src.v4 import acervo_v4 as V
from src.v4.formatos import revisao_documental as R

def test_scientific_svg_only_as_official_png_derivative(monkeypatch):
    page='https://commons.wikimedia.org/wiki/File:OpenStax_anatomy.svg'
    svg='https://upload.wikimedia.org/wikipedia/commons/a/ab/OpenStax_anatomy.svg'
    png='https://upload.wikimedia.org/wikipedia/commons/thumb/a/ab/OpenStax_anatomy.svg/1600px-OpenStax_anatomy.svg.png'
    info={'mime':'image/svg+xml','width':800,'height':900,'url':svg,'descriptionurl':page,'thumburl':png,'thumbwidth':1600,'thumbheight':1800,'size':50000,'extmetadata':{'LicenseShortName':{'value':'CC BY 4.0'},'Artist':{'value':'OpenStax'},'Source':{'value':'OpenStax Anatomy and Physiology'}}}
    monkeypatch.setattr(A,'_get',lambda *a,**k:{'query':{'pages':[{'title':'File:OpenStax anatomy.svg','pageid':10,'imageinfo':[info]}]}})
    assert A._commons_infos(['File:OpenStax anatomy.svg'],'Commons')==[]
    rows=A._commons_infos(['File:OpenStax anatomy.svg'],'Commons',vector=True,preview_width=1600)
    assert len(rows)==1 and rows[0]['url_original']==png and rows[0]['svg_source_url']==svg
    c=V._candidato_documental(rows[0],'commons','foto')
    assert c['url']==png and c['svg_rasterized_by_provider'] and R.fonte_representacao(c)
    info['thumburl']='https://example.org/unsafe.png'
    assert A._commons_infos(['File:OpenStax anatomy.svg'],'Commons',vector=True)==[]

def test_curated_file_hints_requery_provider_no_review_assumed(monkeypatch):
    from src.v4 import acervo_v4 as V
    t='File:2301 Major Respiratory Organs.jpg'
    row={'source_title':t,'titulo':'OpenStax anatomy','source_id':12,'url_original':'https://upload.wikimedia.org/wikipedia/commons/a/ab/2301.jpg','pagina':'https://commons.wikimedia.org/wiki/File:2301_Major_Respiratory_Organs.jpg','licenca':'CC BY 3.0','credito':'OpenStax College','descricao':'Anatomical illustration'}
    monkeypatch.setattr(A,'_commons_infos',lambda titles,*a,**kw:[row,{**row,'source_title':'File:Other.jpg'}])
    n={'representacao_documentada':True,'evidencia_visual':'estatica','referencias_commons':[t]}
    rows=V.referencias_commons_documentadas(n)
    assert len(rows)==1 and rows[0]['estado']=='CANDIDATO_NAO_INSPECIONADO' and not rows[0]['publicar']
    assert V.referencias_commons_documentadas({**n,'representacao_documentada':False})==[]


def test_exact_video_reference_requeries_metadata_and_is_not_approval(monkeypatch):
    from src import midia
    t='File:Fixture.webm'
    def row(title,mime='video/webm',artist='Documented author'):
        return {'title':title,'pageid':12,'videoinfo':[{'url':'https://upload.wikimedia.org/wikipedia/commons/a/ab/Fixture.webm','descriptionurl':'https://commons.wikimedia.org/wiki/File:Fixture.webm','mime':mime,'width':1920,'height':1080,'duration':15,'size':1000,'extmetadata':{'LicenseShortName':{'value':'CC BY 3.0'},'Artist':{'value':artist}}}]}
    seen=[]
    def query(q,video,**kwargs):
        seen.append(kwargs['titles'])
        return [row(t),row('File:Wrong.webm'),row(t,'audio/ogg'),row(t,artist='')]
    monkeypatch.setattr(midia,'_commons',query)
    n={'necessidade':'registro','evidencia_visual':'movimento','referencias_video_commons':[t]}
    rows=V.referencias_video_commons(n)
    assert seen==[[t]] and len(rows)==1 and rows[0]['tipo']=='video'
    assert rows[0]['estado']=='CANDIDATO_NAO_INSPECIONADO' and not rows[0]['publicar']
    assert V.referencias_video_commons({**n,'evidencia_visual':'estatica'})==[]
    import pytest
    with pytest.raises(ValueError):V.referencias_video_commons({**n,'referencias_video_commons':['https://example.com/file.webm']})
