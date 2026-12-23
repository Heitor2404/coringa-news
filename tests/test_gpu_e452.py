from scripts.e426_modelo_local import Local, Texto
import pytest

@pytest.mark.parametrize('cls', [Local, Texto])
def test_gpu_opt_in(monkeypatch, tmp_path, cls):
    m=cls(tmp_path,tmp_path/'log')
    monkeypatch.delenv('CORINGA_GPU_LAYERS', raising=False)
    cmd=m.comando('llama-server')
    assert cmd[cmd.index('-ngl')+1]=='0'
    monkeypatch.setenv('CORINGA_GPU_LAYERS','20')
    cmd=m.comando('llama-server')
    assert cmd[cmd.index('-ngl')+1]=='20'
    monkeypatch.setenv('CORINGA_GPU_LAYERS','-1')
    with pytest.raises(ValueError): m.comando('llama-server')
