from scripts.refinar_duracoes_e409 import refine
from src.v4.formatos.duracoes_medidas_e407 import chave

def test_split_only_from_measured_boundary_and_preserve_total():
    a='O planalto tibetano tem altitude elevada.'
    b='Ele ocupa uma grande superficie terrestre.'
    u={'f:1':{'fact':'f','text':a},'f:2':{'fact':'f','text':b}}
    w=[{'w':x,'start':i*.5,'end':i*.5+.45} for i,x in enumerate((a+' '+b).split())]
    d={chave(a+' '+b):6.0}
    m,c=refine(u,d,w,normalize=lambda x:x.lower().strip('.'))
    assert m[chave(a)]==3.0 and m[chave(b)]==3.0 and c[0]['combined_s']==6.0
    assert refine(u,d,w+w,normalize=lambda x:x.lower().strip('.'))==(d,[])
    assert refine(u,{**d,chave(a):3.0},w,normalize=lambda x:x.lower().strip('.'))[1]==[]


def test_single_asr_error_inside_prefix_with_exact_boundary():
    a='O planalto tibetano tem altitude elevada.'
    b='Ele ocupa uma grande superficie terrestre.'
    u={'f:1':{'fact':'f','text':a},'f:2':{'fact':'f','text':b}}
    spoken=(a+' '+b).split()
    spoken[2]='tibetanoo'
    w=[{'w':x,'start':i*.5,'end':i*.5+.45} for i,x in enumerate(spoken)]
    d={chave(a+' '+b):6.0}
    m,c=refine(u,d,w,normalize=lambda x:x.lower().strip('.'))
    assert m[chave(a)]==3.0 and m[chave(b)]==3.0
    assert c[0]['method']=='ORIGINAL_MEASURED_WORD_START_ONE_ASR_EDIT'
    w[0]['w']='Um'
    assert refine(u,d,w,normalize=lambda x:x.lower().strip('.'))==(d,[])
