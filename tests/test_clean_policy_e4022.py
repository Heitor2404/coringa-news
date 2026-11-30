from src.v4.formatos import politica_animacao as PA
from src.v4.formatos.ponte_animacao_editorial import SCHEMA
def shot(key):
    e=PA.POLICY['external_candidates'][key]
    p={'schema':SCHEMA,'renderer':key,'sha256':e['reference_sha256'],'run':e['reference_run'],'frames':e['frames'],'fps':e['fps'],'dimensions':e['dimensions'],'duration_s':e['frames']/e['fps'],'status':'CANDIDATO','publish':False,'viewport':'INTEGRAL_SEM_CROP','geometry_approval':'PENDENTE','acao':'mostrar','lacuna':'interno','midia_adequada':False,'motivo_lacuna':'IMPOSSIVEL_FILMAR'}
    if 'clean_layout' in e:p['clean_layout']=e['clean_layout']
    return {'id':'a','type':'animation_clip','start':0,'end':8,'asset':'animation_e213/'+p['sha256']+'.mp4','animation_proof':p,'evidence':'explainer'}
def test_clean_layout_bound_to_registry():
    s=shot('clean_science_dna_e402');assert PA.avaliar([s],privado=True)['permitido'];assert not PA.avaliar([s],privado=False)['permitido']
    s['animation_proof'].pop('clean_layout');assert not PA.avaliar([s],privado=True)['permitido']
    s=shot('scientific_dna_e4013');assert PA.avaliar([s],privado=True)['permitido']
    s['animation_proof']['clean_layout']='E402_CLEAN_TAIWAN_PRIVATE';assert not PA.avaliar([s],privado=True)['permitido']

def test_expanded_layout_cannot_be_forged():
    for key in ('expanded_science_dna_e402','expanded_science_waves_e402'):
        s=shot(key)
        assert PA.avaliar([s],privado=True)['permitido']
        assert not PA.avaliar([s],privado=False)['permitido']
        s['animation_proof']['clean_layout']='E402_CLEAN_TAIWAN_PRIVATE'
        assert not PA.avaliar([s],privado=True)['permitido']
