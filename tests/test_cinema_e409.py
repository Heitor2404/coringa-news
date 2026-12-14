import pytest
from src.v4.formatos.legenda_cinematografica_e409 import anexar_tempos
from src.v4.formatos.portao_visual_e408 import avaliar

def test_measured_words_keep_anchors_and_phrase():
    words=[{'w':'O','s':.1,'e':.22},{'w':'TIBETE','s':.3,'e':.62},{'w':'MUDA','s':.7,'e':1.0}]
    group={'start':.04,'end':1.12,'words':[{'w':w['w'],'hl':i==1} for i,w in enumerate(words)]}
    out=anexar_tempos([group],words,2,{'titulo':'O Tibete','narracao':{'fatos':[{'texto':'O Tibete é alto.'}]}})
    assert [w['w'] for w in out[0]['words']]==['O','TIBETE','MUDA']
    assert [w['display'] for w in out[0]['words']]==['O','Tibete','muda']
    assert [(w['s'],w['e']) for w in out[0]['words']]==[(.1,.22),(.3,.62),(.7,1.)]
    assert out[0]['words'][1]['hl'] is True
    assert 's' not in group['words'][0]

def test_reject_unbound_transcript():
    with pytest.raises(ValueError,match='VINCULO'):
        anexar_tempos([{'start':0,'end':1,'words':[{'w':'A'}]}],[{'w':'B','s':.1,'e':.9}],1)

def test_replan_instead_of_fake_fill():
    p={'shots':[{'id':'x','type':'video','asset':'test'}]}
    i={'routes':[{'id':'x','type':'video','route':'TAIWAN_MEDIA'}]}
    r=avaliar(p,i,[{'shot':'x','media':[0,450,1080,1057.5],'fits':True}],[{'shot':'x','near_black_fraction':.67}])
    assert not r['ok']
    assert r['repair_requests'][0]['no_unverified_crop']
    assert 'SUBSTITUIR_POR_MIDIA_PERTINENTE' in r['repair_requests'][0]['alternatives']
    assert r['repair_requests'][0]['reuse_first']
