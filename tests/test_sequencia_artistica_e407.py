from scripts.qa_sequencia_artistica_e407 import choose,referenced
import pytest

def test_chooses_full_mixed_shots_and_preserves_absolute_time():
    p={'shots':[{'start':i*5,'end':(i+1)*5,'type':k,'id':str(i)} for i,k in enumerate(['video','video','video','animation_clip','video','photo'])]}
    a,b,s=choose(p)
    assert 450<=b-a<=600 and any(x['type']=='animation_clip' for x in s) and any(x['type']=='video' for x in s)
    assert a==round(s[0]['start']*30) and b==round(s[-1]['end']*30)

def test_no_synthetic_window_if_too_short():
    with pytest.raises(ValueError):choose({'shots':[{'start':0,'end':4,'type':'video'}]})

def test_referenced_only_valid_content_addressed_assets():
    h='a'*64
    assert list(referenced({'asset':'film_editorial/'+h+'.mp4','nested':{'asset':'animation_e213/'+h+'.mp4'},'unsafe':'../../secret.wav'}))==['film_editorial/'+h+'.mp4','animation_e213/'+h+'.mp4']
