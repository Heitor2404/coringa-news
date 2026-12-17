import json
from scripts import qa_pixels_finais_e405 as review
from scripts.revisao_render_e431 import screen
from src.v4.formatos.motion_postvoice_e3889 import measured_anchor


def test_motion_ignores_wrong_occurrence():
    words=[{'w':'a','s':.5,'e':.67},{'w':'água','s':.7,'e':1}]
    def anchor(t):
        return measured_anchor({'start':0,'end':3},
            {'anchor_phrase':['a','água'],'anchor_word_index':1},words,
            [{'start':.4,'end':1.7,'words':[dict(w='água',s=t,e=t+.2)]}])[0]
    assert anchor(.7) and not anchor(1.18)


def test_local_is_advisory_and_observes_measured_word():
    shot=dict(id='scene',start=1,end=3,type='video')
    props={'shots':[shot],'documentary_captions':[dict(start=.7,end=1.3,words=[
        dict(w='antes',s=.7,e=.9),dict(w='agora',s=1.1,e=1.3)])]}
    plan={'necessidades_direcao':[dict(id='scene',mostrar='água')]}
    class Reviewer:
        def julgar(self,images,need,speech,source):
            assert speech=='agora' and len(images)==3
            assert need['render_sample_times']==[1.3,2,2.7]
            return dict(classe='direta',motivo='teste')
    q=screen(props,plan,{t:b'fixture' for t in review.sample_times(shot)},Reviewer())
    assert not q['flagged'] and q['coverage_credit'] is False and q['status'].startswith('PENDING')
    assert screen(props,{}, {},Reviewer())['flagged']==['scene']


def test_no_new_inference_for_identical_chunk(monkeypatch,tmp_path):
    from src import voz_voxcpm_e412 as V
    import sys,numpy as np
    from types import SimpleNamespace
    monkeypatch.setitem(sys.modules,'torch',SimpleNamespace(manual_seed=lambda _:None))
    monkeypatch.setattr(V,'verify_reference',lambda p:p)
    calls=[]
    def generate(**opts):
        calls.append(opts)
        return np.full(48000,.1,dtype='f')
    model=SimpleNamespace(generate=generate,tts_model=SimpleNamespace(sample_rate=48000))
    sentence=' '.join(['teste']*25)+'.'
    r=V.synthesize(sentence+' '+sentence,tmp_path/'voz.wav',tmp_path/'reference.wav',model=model)
    assert len(calls)==1 and r['reused_chunks']==1 and r['duration_s']==2.18
