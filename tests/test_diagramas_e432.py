import pytest
from scripts import e432_animar as D,animacoes_externas_e406 as A

def test_only_exact_direction_and_source(tmp_path):
    n={'sujeito':'Usina hidrelétrica reversível'}
    assert not D.discover(n,{'text':'O sistema alterna entre geração e bombeamento.'})
    assert not D.discover({}, {'text':'Uma bomba eleva água.'})
    for mode,text in enumerate(['Durante a geração a água desce.', 'Uma bomba faz a água subir.'],1):
        c,=D.discover(n,{'text':text})
        assert c['mode']==mode and A.licensed(c)
        assert not A.licensed({**c,'licenca':'CC BY-NC'})
        bad=tmp_path/'source.svg';bad.write_text('<svg/>')
        with pytest.raises(ValueError,match='E432_BINDING'):D.source(bad,mode)
