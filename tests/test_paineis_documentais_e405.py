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
        p['shots'].append({'asset':mid})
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
