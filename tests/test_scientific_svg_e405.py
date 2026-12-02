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
