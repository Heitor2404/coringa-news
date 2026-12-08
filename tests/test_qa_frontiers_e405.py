from scripts.qa_frontiers_e405 import links, supplement_url

def test_explicit_supplement_only():
    good='https://public-pages-files-2025.frontiersin.org/articles/747788/file/video_1.mp4/747788_supplementary-materials_videos_1_mp4/1'
    bad=[good.replace('747788','123456'),good.replace('video_1','video_2'),good.replace('public-pages-files-2025.frontiersin.org','evil.example'),good+'#fragment']
    assert supplement_url(good)
    assert not any(supplement_url(x) for x in bad)
    raw=('<a href="'+good+'">download</a>' + ''.join('<a href="'+x+'">other</a>' for x in bad)).encode()
    assert links(raw)==[good]

def test_no_guess_from_doi():
    assert links(b'<a href="#supplementary-material">Supplementary Video 1</a>')==[]


def test_figshare_supplement_rejects_wrong_title(monkeypatch):
    import json
    import pytest
    from scripts import qa_frontiers_e405 as Q
    monkeypatch.setattr(Q.time,'sleep',lambda _:None)
    class Transport:
        def get(self,*args,**kwargs):
            return json.dumps({'id':19095035,'title':'Unrelated video 1'}).encode()
    with pytest.raises(ValueError,match='SUPPLEMENT_IDENTITY'):
        Q.figshare_supplement(Transport())


def test_real_success_contract_persists_original_and_receipt(tmp_path,monkeypatch):
    import hashlib,json
    from scripts import qa_frontiers_e405 as Q
    monkeypatch.chdir(tmp_path)
    data=b'fixture for verified-download boundary'
    sha=hashlib.sha256(data).hexdigest()
    md5=hashlib.md5(data).hexdigest()
    rec={'article_id':19095035,'file_id':33933944,'doi':'10.3389/fmars.2022.747788.s001','license_url':'https://creativecommons.org/licenses/by/4.0','bytes':len(data),'md5':md5}
    acquired={'bytes':len(data),'sha256':sha,'md5':md5,'width':1920,'height':1080,'duration_s':45.0,'decode':True,'rights':'INDIVIDUAL_REVIEW_REQUIRED','publish':False,'coverage_credit':False}
    monkeypatch.setattr(Q,'existing',lambda:{Q.KNOWN_DUP})
    monkeypatch.setattr(Q,'figshare_supplement',lambda _:rec)
    def download(r,t,p):
        p.write_bytes(data)
        return acquired.copy()
    monkeypatch.setattr(Q,'scientific_download',download)
    Q.main()
    root=tmp_path/'qa_frontiers_e405'
    result=json.loads((root/'summary.json').read_text())
    receipt=json.loads((root/'receipt-private.json').read_text())
    assert result['status']=='BYTES_VERIFIED_INDIVIDUAL_REVIEW_PENDING'
    assert result['width']==1920 and result['height']==1080 and result['duration_s']==45.0
    assert result['sha256']==receipt['sha256']==sha
    assert result['coverage_credit'] is receipt['rights_approved'] is False
    assert (root/'supplement-1.mp4').read_bytes()==data

def test_duplicate_does_not_archive_original(tmp_path,monkeypatch):
    import json
    from scripts import qa_frontiers_e405 as Q
    monkeypatch.chdir(tmp_path)
    rec={'article_id':19095035,'file_id':33933944,'doi':'10.3389/fmars.2022.747788.s001','license_url':'https://creativecommons.org/licenses/by/4.0'}
    monkeypatch.setattr(Q,'existing',lambda:{Q.KNOWN_DUP})
    monkeypatch.setattr(Q,'figshare_supplement',lambda _:rec)
    def download(r,t,p):
        p.write_bytes(b'fixture')
        return {'sha256':Q.KNOWN_DUP}
    monkeypatch.setattr(Q,'scientific_download',download)
    Q.main()
    root=tmp_path/'qa_frontiers_e405'
    assert json.loads((root/'summary.json').read_text())['status']=='DUPLICATE_ORIGINAL'
    assert not (root/'supplement-1.mp4').exists()
    assert not (root/'receipt-private.json').exists()
