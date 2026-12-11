from src.v4.formatos.portao_visual_e408 import avaliar,area_fraction
from src.v4.evidencia_contexto_e407 import contexto_editorial_especifico

def check(rect,**kw):
    return avaliar({'shots':[{'id':'a'}]}, {'routes':[{'id':'a','route':'TAIWAN_MEDIA'}]},
        [{'shot':'a','media':rect,'fits':True,**kw}], [{'shot':'a','near_black_fraction':0.1}])

def test_horizontal_strip_rejected():
    assert not check([0,450,1080,1057.5])['ok']
def test_reviewed_square_can_pass_negative_gate():
    assert check([0,400,1080,1480])['ok']
def test_roi_collision_and_unknown_rejected():
    assert not check([0,0,1080,1920],evidenceCollision=True)['ok']
    assert not check([0,0,1080,1920],unknownEvidenceOverlay=True)['ok']
def test_missing_proof_rejected():
    assert not avaliar({'shots':[{'id':'a'}]},{'routes':[]},[],[])['ok']
def test_context_needs_explicit_specific_review():
    r={'sujeito_visivel':True,'veredito':'contexto','natureza_visual':'registro_compativel'}
    assert not contexto_editorial_especifico(r)
    r['contexto_editorial']={'classe':'especifico','ganho':'Mostra os referentes e sua relacao observavel','limite':'Nao demonstra causalidade'}
    assert contexto_editorial_especifico(r)
    r['contexto_editorial']['classe']='generico'
    assert not contexto_editorial_especifico(r)
