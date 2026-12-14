from src.v4.formatos.portao_visual_e408 import avaliar,area_fraction
from src.v4.evidencia_contexto_e407 import contexto_editorial_especifico

def check(rect,**kw):
    return avaliar({'shots':[{'id':'a','type':'video'}]}, {'routes':[{'id':'a','type':'video','route':'TAIWAN_MEDIA'}]},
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

def test_missing_route_is_not_success():
    assert not avaliar({'shots':[{'id':'a','type':'video'}]}, {'routes':[]},
        [{'shot':'a','media':[0,0,1080,1920],'fits':True}], [{'shot':'a','near_black_fraction':.1}])['ok']

def test_dark_image_not_same_as_empty_layout():
    r=avaliar({'shots':[{'id':'a','type':'video'}]}, {'routes':[{'id':'a','type':'video','route':'TAIWAN_MEDIA'}]},
        [{'shot':'a','media':[0,0,1080,1920],'fits':True}], [{'shot':'a','near_black_fraction':.85}])
    assert r['ok'] and r['semantic_approval'] is False


def test_e408_each_sample_requires_its_own_text_probe():
    p={'shots':[{'id':'a','type':'video','start':0,'end':2}], 'documentary_captions':[{'start':0,'end':2}]}
    i={'routes':[{'id':'a','type':'video','route':'TAIWAN_MEDIA'}]}
    q={'shot':'a','media':[0,0,1080,1920],'fits':True,'role':'subtitle'}
    samples=[{'shot':'a','frame':12,'near_black_fraction':.1},{'shot':'a','frame':42,'near_black_fraction':.1}]
    def run(rows):return avaliar(p,i,rows,samples,require_frame_binding=True)
    assert 'QUADRO_SEM_MEDICAO_VINCULADA' in run([{**q,'frame':12}])['scenes'][0]['failures']
    assert 'QUADRO_SEM_LEGENDA_MEDIDA' in run([{**q,'frame':12},{**q,'frame':42,'role':'section'}])['scenes'][0]['failures']
    assert run([{**q,'frame':12},{**q,'frame':42}])['ok']


def test_context_roi_is_geometry_not_direct_fact():
    from src.v4.formatos.revisao_documental import normalizar_regiao_contextual
    r={'sujeito_visivel':True,'veredito':'contexto','natureza_visual':'registro_compativel',
       'contexto_editorial':{'classe':'especifico','ganho':'Mostra o componente real em sua localização observada','limite':'Não demonstra o mecanismo'},
       'regiao_contextual':{'detalhe':'Região indispensável do componente visível na foto','escala':'xy_0_1000','bbox':{'esquerda':400,'topo':400,'direita':600,'base':600}}}
    a=normalizar_regiao_contextual(r,[1280,720])
    assert a and a['origem']=='CONTEXTO_ESPECIFICO_GEOMETRIA_APENAS' and not a['enquadramento_verificado']
    r['contexto_editorial']['classe']='generico'
    assert normalizar_regiao_contextual(r,[1280,720]) is None


def test_caption_duplicate_or_stale_overlay_is_rejected_not_exact_receipt_replay():
    p={'shots':[{'id':'a','type':'video','start':0,'end':2}],
       'documentary_captions':[{'start':0,'end':1}]}
    identity={'routes':[{'id':'a','type':'video','route':'TAIWAN_MEDIA'}]}
    r={'shot':'a','frame':12,'role':'subtitle','media':[0,0,1080,1920],
       'fits':True,'rect':[100,1300,900,1450],'text':'Frase','subtitleNodes':1}
    sample=[{'shot':'a','frame':12,'near_black_fraction':.1}]
    def run(rows,samples=sample):return avaliar(p,identity,rows,samples,require_frame_binding=True)
    assert run([r,dict(r)])['ok']
    assert 'LEGENDA_DUPLICADA' in run([{**r,'subtitleNodes':2}])['scenes'][0]['failures']
    assert 'LEGENDA_DUPLICADA' in run([r,{**r,'rect':[100,1450,900,1600]}])['scenes'][0]['failures']
    assert 'LEGENDA_FORA_DA_FALA' in run([r,{**r,'frame':42}],sample+[{'shot':'a','frame':42}])['scenes'][0]['failures']
    p['documentary_captions'].append({'start':.1,'end':.9})
    assert 'LEGENDA_DUPLICADA' in run([r])['scenes'][0]['failures']
