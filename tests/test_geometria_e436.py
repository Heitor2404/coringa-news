import pytest
from scripts import restaurar_geometria_e436 as R

def test_unrelated_obligation_never_opens_archive():
    n,m=R.obligation()
    assert R.recover({**n,'id':'other'},m,'stage_atlas/e426',open_archive=lambda t:pytest.fail('opened')) is None

def test_no_absolute_store(tmp_path):
    n,m=R.obligation()
    with pytest.raises(ValueError,match='STORE_SCOPE'):
        R.recover(n,m,tmp_path,open_archive=lambda t:pytest.fail('opened'))

def test_incomplete_archive_fails_closed(tmp_path,monkeypatch):
    n,m=R.obligation();monkeypatch.chdir(tmp_path)
    class T:
        def existe(self,k):return k!='props_atlas_formato.json'
    with pytest.raises(ValueError,match='ARCHIVE_INCOMPLETE'):
        R.recover(n,m,'stage_atlas/e426',open_archive=lambda t:T())
    assert not (tmp_path/'stage_atlas/e426/aral-rivers').exists()

def test_existing_conflict_does_not_redownload(tmp_path,monkeypatch):
    n,m=R.obligation();monkeypatch.chdir(tmp_path)
    d=tmp_path/'stage_atlas/e426/aral-rivers';d.mkdir(parents=True)
    (d/'mapa.mp4').write_bytes(b'conflict')
    with pytest.raises(ValueError,match='NAO-DISPONIVEL'):
        R.recover(n,m,'stage_atlas/e426',open_archive=lambda t:pytest.fail('opened'))
    assert (d/'mapa.mp4').read_bytes()==b'conflict'


def test_temporary_staging_is_relative_before_promotion(tmp_path,monkeypatch):
    from pathlib import Path
    n,m=R.obligation();monkeypatch.chdir(tmp_path)
    class T:
        def existe(self,k):return True
        def baixar(self,k,d):d.write_text(k)
    checks=[]
    def verify(n,m,root):
        root=Path(root);checks.append(root)
        assert not root.is_absolute()
        assert root.parts[0]=='stage_atlas'
        assert all((root/'aral-rivers'/k).is_file() for k in R.FILES)
        return {'root':str(root)}
    monkeypatch.setattr(R,'verify_registered',verify)
    assert R.recover(n,m,'stage_atlas/e426',open_archive=lambda t:T())=={'root':'stage_atlas/e426'}
    assert len(checks)==2 and checks[0]!=checks[1]
