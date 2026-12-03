import pytest
from scripts.qa_e403_archive_review import license_from_receipt,compact_scan
from src.v4.formatos.amostragem_documental import continuidade_janela

def test_license_compatibility_no_inference():
    assert license_from_receipt({'license':'Public domain'})=='Public domain'
    assert license_from_receipt({'license_declared':'Public Domain','receipt':{'licenca_declarada':'Public Domain'}})=='Public Domain'
    for r in ({},{'license_declared':'Public Domain','receipt':{'licenca_declarada':'CC BY'}},{'license':''}):
        with pytest.raises(ValueError,match='ARCHIVE_LICENSE'):license_from_receipt(r)

def test_compact_scan_retains_cut_and_uncertainty():
    raw={'modo':'continuo','fps':4,'planos':[[0,4],[4,9]],'transicoes':[],'maior_lacuna_s':.25,'duracao_varrida_s':9,
         'pares':[{'t':4,'corte':True},{'t':6,'corte':False}]}
    packed=compact_scan(raw)
    assert continuidade_janela(packed,3,2)['estado']=='CORTE_OU_TRANSICAO'
    assert continuidade_janela(packed,5,2)['estado']=='SEM_CORTE_DETECTADO'
    assert continuidade_janela(packed,5,2)['prova_semantica'] is False


def test_photo_contact_reproduces_both_encoding_stages(tmp_path):
    import io
    from PIL import Image
    from scripts.qa_e403_reviewed_coverage import reproduce_photo_contact,git_blob
    from scripts.espelhar_revisao_cofre import image_bytes
    im=Image.new('RGB',(1280,853),(120,40,12))
    src=tmp_path/'contact.jpg'
    im.save(src,format='JPEG',quality=90)
    raw=image_bytes(src)
    assert reproduce_photo_contact(im)==raw
    assert git_blob(raw)!=git_blob(src.read_bytes())
    with Image.open(io.BytesIO(raw)) as decoded:
        assert decoded.width==1080 and decoded.height<853


def test_review_proxy_authenticates_original_and_preserves_timeline(tmp_path):
    import pytest,subprocess,shutil
    from scripts.qa_e403_archive_review import make_proxy
    from src.v3.pacote_biblioteca import sha
    if not shutil.which('ffmpeg') or not shutil.which('ffprobe'):pytest.skip('ffmpeg not installed')
    src=tmp_path/'source.mp4'
    subprocess.run(['ffmpeg','-v','error','-f','lavfi','-i','testsrc2=size=960x540:rate=30',
                    '-t','2','-c:v','libx264','-pix_fmt','yuv420p',str(src)],check=True)
    h=sha(src)
    with pytest.raises(ValueError,match='PROXY_SOURCE'):make_proxy(src,'fixture',2,'a'*64,tmp_path)
    r=make_proxy(src,'fixture',2,h,tmp_path)
    assert r['dimensions']==[640,360] and abs(r['duration_s']-2)<.1
    assert r['source_sha256']==sha(src)==h and r['sha256']==sha(tmp_path/r['filename'])
    assert r['purpose']=='REVIEW_ONLY' and not r['accepted'] and not r['publish']


def test_split_fact_reauthenticates_same_pixels_not_unrelated_source():
    from PIL import Image
    from scripts.qa_e403_reviewed_coverage import rebind_split_fact
    from src.v4.formatos.direcao_eventos import pacote_observacao
    frames=[Image.new('RGB',(32,32),(i,0,0)) for i in (10,20,30)]
    m={'expected_sha256':'a'*64,'duration_s':30}
    pk=pacote_observacao(m,21,3.6,frames,fato_id='old',necessidade='gas')
    need={'fatos':['new'],'mostrar':'gas'}
    facts={'old':{'fonte':'https://example.org/a','descricao':'lava'},'new':{'fonte':'https://example.org/a','descricao':'gas'}}
    config={'previous_fact_id':'old','fact_id':'new','scope_split_source':'https://example.org/a'}
    receipt={'page':'https://example.org/a'}
    r=rebind_split_fact(pk,frames,m,need,config,receipt,facts)
    assert r['amostras']==pk['amostras'] and r['revisao_id']!=pk['revisao_id'] and r['fato_id']=='new'
    with pytest.raises(ValueError,match='FACT-SPLIT-SOURCE'):
        rebind_split_fact(pk,frames,m,need,config,{'page':'https://example.org/b'},facts)
    with pytest.raises(ValueError,match='FACT-SPLIT-PIXELS'):
        rebind_split_fact(pk,[frames[2],frames[1],frames[0]],m,need,config,receipt,facts)
