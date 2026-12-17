import pytest
from scripts import e432_animar as D,e437_vector_bundle as V

def fixture(mode=1):
    c=D.candidate(mode)
    return {'mode':mode,'source':c['url'],'sha256':c['sha256'],'author':c['autor_integral'],'page':c['pagina'],'license':c['licenca_url'],
            'human_approval':'PENDING','semantic_approval':'PENDING','animation':'direction_only','publish':False,'coverage_credit':False,
            'media':{'video_sha256':V.HASHES[mode],'frames':168,'width':1080,'height':1920,'fps':30,'pts_contiguous':True,'audio_streams':0}}

def test_vector_binding_and_mismatches():
    q=fixture();e=V.entry(1,q)
    assert D.vector_binding(e)==D.candidate(1)
    for patch in ({'clean_layout':'E402_EXPANDED_TAIWAN_PRIVATE'},{'reference_sha256':'0'*64},{'vector_receipt':None},
                  {'external_source_rect_1080':[0,450,1080,1350]},{'external_origin':{**e['external_origin'],'author':'other'}},
                  {'vector_receipt':{**q,'semantic_approval':'APPROVED'}},{'vector_receipt':{**q,'mode':2}}):
        with pytest.raises(ValueError,match='E437_VECTOR'):D.vector_binding({**e,**patch})
