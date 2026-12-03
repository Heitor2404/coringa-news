import pytest
from scripts import retomar_integral_e405 as R
def test_resume_cannot_use_other_case():
    with pytest.raises(ValueError,match='SCOPE'):R.verify_scope({'publish':False,'case':{'id':'other'},'asset_first':{}},{'id':'other'})
def test_resume_rejects_bytes_and_unreviewed(tmp_path):
    p=tmp_path/'v';p.write_bytes(b'bytes')
    assert not R.restore_candidate({'id':'n'},{'decisao':{'estado':'INSUFICIENTE'}},p)
    assert not R.restore_candidate({'id':'n'},{'decisao':{'estado':'PERTINENTE_PRIVADO'},'aquisicao':{'sha256':'a'*64,'bytes':5}},p)
