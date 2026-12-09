from src.v4.formatos import ritmo_narrado_e407 as R
from src.v4.formatos import replanejamento_temporal_e405 as T

def test_pause_inside_word_is_not_a_cut_and_trailing_gap_is_measured():
    fala=[True]*100+[False]*100+[True]*100+[False]*100
    r=R.medir(fala,[{'s':0,'e':3}])
    assert r['long_quiet_s']==2
    assert r['long_quiet_fraction']==.5
    assert all(x['safe_cut'] is None for x in r['intervals'])
    assert r['intervals'][-1]['kind']=='closing'
    assert not r['audio_changed']

def test_real_gap_preference_keeps_original_boundaries_and_capacity():
    fala=[True]*100+[False]*100+[True]*100
    r=R.medir(fala,[{'s':0,'e':1},{'s':2,'e':3}])
    assert R.preferir(60,15,r)==45
    assert T.ajustar_variavel([(30,60),(30,60)],[60,90],[15,0],preferencias=[45,90])==[45,90]
    assert T.ajustar_variavel([(58,60),(30,32)],[60,90],[15,0],preferencias=[45,90])==[58,90]
    assert T.ajustar_variavel([(30,44),(30,46)],[60,90],[15,0],preferencias=[45,90]) is None

def test_joint_schedule_can_prefer_pause_without_retiming():
    r=R.medir([True]*100+[False]*100+[True]*100,[{'s':0,'e':1},{'s':2,'e':3}])
    case={'chapters':[{'title':'um','needs':['a']},{'title':'dois','needs':['b']}]}
    chosen={k:{'min':1,'cap':2} for k in ('a','b')}
    ends,subs,report=T.sincronia_conjunta(case,chosen,[60,90],[],ritmo=r)
    assert ends==[45,90] and not subs and report['narracao_preservada']
    assert report['alvos_fala_quadros']==[60,90]
    assert report['preferencias_ritmo_quadros']==[45,90]
