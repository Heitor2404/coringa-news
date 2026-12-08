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
