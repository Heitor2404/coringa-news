from src.v4.desempenho_e452 import Progresso

def test_duas_rodadas_sem_ganho():
    p=Progresso()
    assert not p.observar(46.2,1)
    assert not p.observar(46.2,1)
    assert p.observar(46.2,1)

def test_ganho_reinicia():
    p=Progresso()
    assert not p.observar(20,0)
    assert not p.observar(20,0)
    assert not p.observar(20,1)
    assert not p.observar(21,1)
    assert not p.observar(20,1)
    assert p.observar(21,1)
