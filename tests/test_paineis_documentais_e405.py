import pytest
from PIL import Image
from pathlib import Path
from src.v4.formatos.paineis_documentais_e405 import split,validate
from src.v4.formatos.stage_bytes_e405 import digest
def fixture(tmp_path,monkeypatch):
    monkeypatch.chdir(tmp_path);root=Path('stage_documental');root.mkdir()
    source=root/'original.png';im=Image.new('RGB',(900,1400),'red');im.paste('blue',(0,700,900,1400));im.save(source)
    rows=split(source,digest(source),700,root/'parts')
    p={'tipo':'PROVA_VISUAL_PRIVADA','publicar':False,'media':{},'shots':[]}
    for i,d in enumerate(rows):
        mid=str(i);p['media'][mid]={'media_type':'photo','local_source':d['path'],'expected_sha256':d['sha256'],'panel_derivation':d,'credit':'source','page':'https://example.org','license':'CC0','rights_status':'REVIEW_PENDING'}
        p['shots'].append({'id':'p'+mid,'type':'photo','asset':mid,'photo_framing':'integral','headline':'fact '+mid,'start':2*i,'end':2*i+2,'cues':[{'at':.5,'label':'fact'}]})
    return p
def test_exact_partition_and_order(tmp_path,monkeypatch):
    p=fixture(tmp_path,monkeypatch);assert validate(p)['groups']==1
    p['shots'].reverse()
    with pytest.raises(ValueError,match='ORDER'):validate(p)
def test_missing_panel(tmp_path,monkeypatch):
    p=fixture(tmp_path,monkeypatch);p['media'].pop('1')
    with pytest.raises(ValueError,match='INCOMPLETE'):validate(p)
def test_rehashed_changed_pixels_still_rejected(tmp_path,monkeypatch):
    p=fixture(tmp_path,monkeypatch);d=p['media']['1'];Image.new('RGB',(900,700),'green').save(d['local_source'])
    d['expected_sha256']=d['panel_derivation']['sha256']=digest(d['local_source'])
    with pytest.raises(ValueError,match='PIXELS'):validate(p)

def test_same_page_only_waived_for_verified_adjacent_panels(tmp_path,monkeypatch):
    from src.v4.formatos.fiscal_progressao import verificar
    p=fixture(tmp_path,monkeypatch)
    assert verificar(p['shots'],p['media'],private_plan=p)==[]
    assert any(x['codigo']=='F-FONTE-VISUAL-REPETIDA' for x in verificar(p['shots'],p['media']))
    p['shots'].append({**p['shots'][0],'id':'third','start':4,'end':6})
    errors=verificar(p['shots'],p['media'],private_plan=p)
    assert {'F-FONTE-VISUAL-REPETIDA','F-PAINEL-DOCUMENTAL-INVALIDO'}<={x['codigo'] for x in errors}
def test_rehashed_modified_panel_never_bypasses_progression(tmp_path,monkeypatch):
    from src.v4.formatos.fiscal_progressao import verificar
    p=fixture(tmp_path,monkeypatch);d=p['media']['1']
    Image.new('RGB',(900,700),'green').save(d['local_source'])
    d['expected_sha256']=d['panel_derivation']['sha256']=digest(d['local_source'])
    assert 'F-FONTE-VISUAL-REPETIDA' in {x['codigo'] for x in verificar(p['shots'],p['media'],private_plan=p)}
def test_final_plan_cannot_use_panel_exception(tmp_path,monkeypatch):
    from src.v4.formatos.fiscal_progressao import verificar
    p=fixture(tmp_path,monkeypatch);p['tipo']='FILME_FINAL'
    assert 'F-FONTE-VISUAL-REPETIDA' in {x['codigo'] for x in verificar(p['shots'],p['media'],private_plan=p)}
