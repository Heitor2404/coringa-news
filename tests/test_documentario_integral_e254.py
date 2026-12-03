from pathlib import Path
from src.v4.formatos import revisao_documental as R,ponte_cobertura_filme as P
def test_e254_rejects_generic_association():
    need={'id':'n','exigir_evidencia_direta':True,'evidencia_visual':'estatica'}
    c={'aquisicao':{'sha256':'a'*64}}
    r={'sha256_origem':'a'*64,'necessidade_id':'n','revisao_id':'r','resposta':{'veredito':'pertinente','natureza_visual':'registro_compativel'}}
    assert R.decidir(need,c,r,tipo='foto')['motivo']=='EVIDENCIA_DIRETA_NAO_LOCALIZADA'
    r['resposta']['evidencia_direta']={'classe':'direta','detalhe':'Detalhe identificavel de evidencia visual direta','bbox':[.1,.1,.7,.8]}
    assert R.decidir(need,c,r,tipo='foto')['estado']=='PERTINENTE_PRIVADO'
def test_e254_insufficient_coverage_never_starts_voice():
    case={'chapters':[{'needs':['n']}]}
    chosen,gate=P.preparar_cobertura({'publish':False,'triagem':[{'id':'n'}],'cobertura':[{'necessidade_id':'n','estado':'LACUNA_PENDENTE'}]},case)
    assert not chosen and not gate['pronto_para_tts'] and gate['capacidade_s']==0


def test_nasa_documentary_receipt_reaches_private_bridge_without_rights_promotion():
    from src.v4.formatos import filme_editorial as F
    a={'sha256':'a'*64,'bytes':1200,'url_adquirida':'https://images-assets.nasa.gov/video/EXAMPLE/EXAMPLE~medium.mp4'}
    c={'fonte':'nasa_video','pagina':'https://images.nasa.gov/details/EXAMPLE','credito':'NASA — individual review pending','licenca':'',
       'recibo_nasa':{'nasa_id':'EXAMPLE','asset_response_sha256':'b'*64,'direitos':'PENDENTE_AUDITORIA_INDIVIDUAL',
                      'variantes_declaradas':[{'href_https':a['url_adquirida']}]}}
    x=P.licenca_documental(c,a)
    assert x['license']=='REVIEW_PENDING' and F.recibo_documental_valido(x)
    assert x['documentary_receipt']['direitos_aprovados'] is False
    c['pagina']='https://images.nasa.gov/details/OTHER'
    assert P.licenca_documental(c,a) is None

def test_archive_private_receipt_normalizes_explicit_license_and_survives_restore():
    from src.v4.formatos import filme_editorial as F
    a={'sha256':'a'*64,'bytes':1200,'url_adquirida':'https://ia123.us.archive.org/12/items/example/video.mp4'}
    c={'fonte':'archive_video','pagina':'https://archive.org/details/example','credito':'Author','licenca':'CC0 1.0',
       'recibo_archive':{'identifier':'example','metadata_sha256':'b'*64,'licenca_url':'https://creativecommons.org/publicdomain/zero/1.0',
          'direitos':'PENDENTE_AUDITORIA_INDIVIDUAL','variantes':[{'url':a['url_adquirida'],'size':1200,'md5':'c'*32}]}}
    x=P.licenca_documental(c,a)
    assert x['license']=='CC0' and F.recibo_documental_valido(x)
    restored={**c,'fonte':'biblioteca_v3','recibo_restaurado':{'fonte':'archive_video','pagina':c['pagina'],'aquisicao':a,
        'recibos':{'recibo_archive':c['recibo_archive']}}}
    assert P.licenca_documental(restored,a)==x
    assert P.licenca_documental(restored,{**a,'bytes':1}) is None
    assert P.licenca_documental({**c,'licenca':'CC BY 4.0'},a) is None
    assert P.licenca_documental({**c,'recibo_archive':None},a) is None


def test_preflight_respects_verified_minimum_and_uses_feasible_capacity():
    from scripts.qa_documentario_integral_e254 import prever_tempos
    import pytest,math
    ids=[str(i) for i in range(16)]
    case={'chapters':[{'needs':ids[:8]},{'needs':ids[8:]}]}
    chosen={i:{'min':3.7,'cap':3.8} if i=='0' else {'min':1.4,'cap':3.8} for i in ids}
    ends=prever_tempos(case,chosen)
    assert ends[-1]==1800
    assert ends[0]>=math.ceil(3.7*30)+7*108
    with pytest.raises(ValueError,match='CAPACIDADE'):
        prever_tempos(case,{i:{'min':1.4,'cap':3.6} for i in ids})
    with pytest.raises(ValueError,match='TEMPO-PREFLIGHT'):
        prever_tempos(case,{**chosen,'0':{'min':3.9,'cap':3.8}})


def test_usgs_curated_page_receipt_private_and_bound():
    from scripts.qa_pesquisa_documental_e246 import candidato_pagina_usgs,usgs_receipt
    from src.v4.formatos import filme_editorial as F
    import pytest
    need={'id':'n','evidencia_visual':'movimento'}
    row={'necessidade_id':'n','tipo':'video','pagina':'https://www.usgs.gov/media/videos/example','credito':'Declared curator credit'}
    c=candidato_pagina_usgs(row,need)
    url='https://prd-wret.s3.us-west-2.amazonaws.com/example.mp4'
    class T:
        def get(self,p,hosts,lim):
            assert p==row['pagina'] and hosts=={'www.usgs.gov'}
            return ('<h1>Source title</h1><p>Sources/Usage Public Domain</p><a href="'+url+'">Download video</a><a href="https://prd-wret.s3.us-west-2.amazonaws.com.evil.test/x.mp4">Download video</a>').encode()
    choices,hosts=usgs_receipt(c,T())
    assert len(choices)==1 and choices[0]['url']==url
    a={'sha256':'a'*64,'bytes':1200,'url_adquirida':url}
    x=P.licenca_documental(c,a)
    assert F.recibo_documental_valido(x) and x['rights_status']=='REVIEW_PENDING'
    assert P.licenca_documental(c,{**a,'url_adquirida':'https://evil.test/a.mp4'}) is None
    assert P.licenca_documental({**c,'pagina':row['pagina']+'-other'},a) is None
    restored={**c,'fonte':'biblioteca_v3','recibo_restaurado':{'fonte':'usgs_pagina','pagina':c['pagina'],'aquisicao':a,'recibos':{'recibo_usgs':c['recibo_usgs']}}}
    assert P.licenca_documental(restored,a)==x
    with pytest.raises(ValueError,match='USGS-PAGINA'):
        candidato_pagina_usgs({**row,'pagina':'https://www.usgs.gov.evil.test/media/videos/example'},need)
    with pytest.raises(ValueError,match='USGS-TIPO-EVIDENCIA'):
        candidato_pagina_usgs({**row,'tipo':'foto'},need)
    class Restricted(T):
        def get(self,*args):return super().get(*args).replace(b'Public Domain',b'Copyright')
    with pytest.raises(ValueError,match='USGS-LICENCA'):usgs_receipt(c,Restricted())

def test_credit_compacts_actual_commons_suffix_without_truncating_attribution():
    from src.v4.formatos.ponte_cobertura_filme import credito_em_tela
    assert credito_em_tela('"Landscape" — Author Name (CC BY 2.0), via Wikimedia Commons')=='Author Name (CC BY 2.0), via Wikimedia Commons'
    assert credito_em_tela('Archive — Full institutional credit')=='Archive — Full institutional credit'


def test_caption_groups_respect_a_real_narration_pause():
    from src.v4.formatos.legenda_sync import grupos
    words = [{'w': 'Maré.', 's': 0.0, 'e': 0.2}, {'w': 'Depois', 's': 2.0, 'e': 2.55}]
    groups = grupos(words, maximo=3)
    assert [group['txt'] for group in groups] == ['Maré.', 'Depois']
    assert groups[0]['fim'] < 1.0


def test_measured_word_end_survives_voice_caption_round_trip():
    from src import voz
    from src.v4.formatos.diretor_visual_e202 import palavras_de_caps
    original = [{'w': 'Maré', 'start': .1, 'end': .34}, {'w': 'alta', 'start': .5, 'end': .86}]
    restored = palavras_de_caps(voz.legendas(original, set()))
    assert [word['e'] for word in restored] == [.34, .86]
    assert palavras_de_caps([{'end': .8, 'words': [{'w': 'MARÉ', 's': .2}]}])[0]['e'] == .8


def test_e305_sync_failure_never_leaves_renderable_props(tmp_path):
    import json
    from scripts.qa_documentario_integral_e254 import gate_sincronia
    gate={'pronto_para_tts':True,'pronto_para_render_privado':True}
    for sync in ({'ok':False},{},{'ok':'true'}):
        (tmp_path/'props.json').write_text('{}')
        assert not gate_sincronia(tmp_path,gate,sync,64)
        assert not (tmp_path/'props.json').exists()
        data=json.loads((tmp_path/'integral.json').read_text())
        assert data['pronto_para_render_privado'] is False and data['publicar'] is False
        assert data['motivo']=='SINCRONIA_MEDIDA_REPROVADA'
    assert gate_sincronia(tmp_path,gate,{'ok':True},64)
    assert json.loads((tmp_path/'sincronia-medida.json').read_text())['ok'] is True


def test_e403_registered_selection_prioritizes_real_and_refuses_ambiguity(monkeypatch):
    from src.v4.formatos import complemento_integral_e314 as E
    need={'id':'n','necessidade':'lacuna_explicativa','mostrar':'ação','fatos':['f'],'lacuna':'modelo'}
    calls=[]
    def proof(n,row,p,*,canonical=False):
        assert canonical
        calls.append(p['renderer'])
        if p['renderer']=='wrong':raise ValueError('E314-ESCOPO')
        return {'end':8.,'animation_proof':{'sha256':p['sha256'],'clean_layout':p.get('layout')}}
    monkeypatch.setattr(E,'entrega',proof)
    a={'necessidade_id':'n','renderer':'right','sha256':'a'*64,'layout':'E402_REFERENCE_NATIVE_PRIVATE','revisao_id':'r'}
    b={**a,'renderer':'wrong'}
    assert E.selecionar_registrado(need,{'estado':'CANDIDATO_PRIVADO_REVISADO'},[a])[0]['decisao']=='USAR_MIDIA_REAL'
    assert E.selecionar_registrado(need,{'estado':'DELEGAR_ATLAS'},[a])[0]['decisao']=='ATLAS'
    assert not calls
    row={'estado':'LACUNA_PENDENTE'}
    d,clip=E.selecionar_registrado(need,row,[b,a])
    assert d['decisao']=='COMPLEMENTO_PRIVADO_VERIFICADO' and clip['end']==8.
    assert d['rejeitados'][0]['renderer']=='wrong' and not d['pronto_para_render']
    assert E.selecionar_registrado(need,row,[a,{**a,'sha256':'b'*64}])[0]['decisao']=='REVISAR_AMBIGUIDADE'
    assert E.selecionar_registrado(need,row,[{**a,'layout':None}])[1] is None
    assert E.selecionar_registrado(need,row,[{**a,'necessidade_id':'other'}])[1] is None


def test_e403_coverage_selects_without_claiming_complete_film(monkeypatch):
    from src.v4.formatos import complemento_integral_e314 as E
    need={'id':'n','necessidade':'lacuna_explicativa','mostrar':'ação','fatos':['f'],'lacuna':'modelo'}
    monkeypatch.setattr(E,'entrega',lambda n,r,p,**kw:{'end':8.,'animation_proof':{'sha256':'a'*64,'clean_layout':'E402_REFERENCE_NATIVE_PRIVATE'}})
    case={'chapters':[{'needs':['n']}]}
    report={'publish':False,'triagem':[need],'cobertura':[{'necessidade_id':'n','estado':'LACUNA_PENDENTE'}]}
    packet={'necessidade_id':'n','renderer':'registered','revisao_id':'review'}
    chosen,gate=P.preparar_cobertura(report,case,complementos_revisados=[packet])
    assert chosen['n']['kind']=='animation_clip' and gate['capacidade_s']==8.
    assert gate['decisoes_complemento'][0]['decisao']=='COMPLEMENTO_PRIVADO_VERIFICADO'
    assert gate['pronto_para_tts'] is False


def test_e403_trace_keeps_routes_separate_and_reports_capacity():
    needs=[{'id':'geo','necessidade':'territorio','mostrar':'mapa','fatos':['g']},
           {'id':'action','necessidade':'registro','mostrar':'giro','fatos':['a'],'evidencia_visual':'movimento'},
           {'id':'mechanism','necessidade':'lacuna_explicativa','mostrar':'mecanismo','fatos':['m']}]
    report={'publish':False,'triagem':needs,'cobertura':[{'necessidade_id':'geo','estado':'DELEGAR_ATLAS'},
             {'necessidade_id':'action','estado':'LACUNA_PENDENTE'},{'necessidade_id':'mechanism','estado':'LACUNA_PENDENTE'}]}
    case={'chapters':[{'title':'A','needs':['geo','action'],'speech':'um dois tres quatro'},
                      {'title':'B','needs':['mechanism'],'speech':'cinco seis sete'}]}
    chosen,gate=P.preparar_cobertura(report,case)
    d=gate['diagnostico_direcao']
    assert not chosen and d['capacity_deficit_s']==60 and d['missing_needs']==3
    assert [x['next_action'] for x in d['decisions']]==['VALIDAR_ATLAS','BUSCAR_ACAO_EXATA_EM_OUTRO_INTERVALO_OU_FONTE','REVISAR_LACUNA_E_CATALOGO_E314']
    assert d['chapters'][0]['estimated_capacity_warning'] and not d['render_authorized']
    import pytest
    with pytest.raises(ValueError,match='COBERTURA-IDS'):
        P.preparar_cobertura({**report,'cobertura':report['cobertura']*2},case)


def test_e403_preflight_extra_frames_prefer_longer_speech():
    from scripts.qa_documentario_integral_e254 import prever_tempos
    ids=[str(i) for i in range(16)]
    case={'chapters':[{'needs':ids[:8],'speech':'um '*20},{'needs':ids[8:],'speech':'dois '*100}]}
    chosen={i:{'min':1.4,'cap':3.8} for i in ids}
    ends=prever_tempos(case,chosen)
    assert ends[-1]==1800 and ends[0]<900


def test_e403_trace_preserves_verified_clip_not_artistic_approval(monkeypatch):
    from src.v4.formatos import complemento_integral_e314 as E
    need={'id':'n','necessidade':'lacuna_explicativa','mostrar':'ação','fatos':['f'],'lacuna':'modelo'}
    monkeypatch.setattr(E,'entrega',lambda n,r,p,**kw:{'end':8.,'animation_proof':{'sha256':'a'*64,'clean_layout':'E402_REFERENCE_NATIVE_PRIVATE','renderer':'registered'}})
    case={'chapters':[{'needs':['n'],'speech':'um dois'}]}
    report={'publish':False,'triagem':[need],'cobertura':[{'necessidade_id':'n','estado':'LACUNA_PENDENTE'}]}
    chosen,gate=P.preparar_cobertura(report,case,complementos_revisados=[{'necessidade_id':'n','renderer':'registered','revisao_id':'review'}])
    d=gate['diagnostico_direcao']
    assert d['decisions'][0]['route']=='animation_clip' and d['decisions'][0]['renderer']=='registered'
    assert d['capacity_deficit_s']==52 and d['visual_approval']=='PENDING' and not gate['pronto_para_tts']


def test_e403_fallback_only_after_primary_failure(tmp_path,monkeypatch):
    from pathlib import Path
    from src.v3.pacote_biblioteca import sha
    monkeypatch.chdir(tmp_path)
    src=Path('stage_documental/backup.jpg');src.parent.mkdir();src.write_bytes(b'fixture')
    need={'id':'n','necessidade':'registro','mostrar':'objeto','fatos':['f'],'exigir_evidencia_direta':True,'evidencia_visual':'estatica'}
    decision={'estado':'PERTINENTE_PRIVADO','necessidade_id':'n','revisao_id':'r','publicar':False,'direitos_aprovados':False}
    candidate={'fonte':'commons','source_id':'backup','tipo':'foto','pagina':'https://commons.wikimedia.org/wiki/File:Backup.jpg',
               'credito':'Author','licenca':'CC0','local_source':str(src),'aquisicao':{'sha256':sha(src),'width':800,'height':1000},'decisao':decision}
    primary={**candidate,'source_id':'primary','local_source':'stage_documental/missing.jpg'}
    report={'publish':False,'triagem':[need],'cobertura':[{'necessidade_id':'n','estado':'CANDIDATO_PRIVADO_REVISADO',
        'selecionado':['commons','primary'],'rodadas':[{'pesquisa':{'candidatos':[primary,candidate]}}]}]}
    case={'chapters':[{'needs':['n']}]}
    calls=[]
    monkeypatch.setattr(P,'revalidar_reserva',lambda n,c:calls.append(c['source_id']) or True)
    chosen,gate=P.preparar_cobertura(report,case,minimo_s=1.4)
    assert chosen['n']['candidate']['source_id']=='backup' and gate['pronto_para_tts']
    assert calls==['backup'] and gate['tentativas_registro'][0]['fallback_used']
    assert gate['tentativas_registro'][0]['attempts'][0]['reasons'][0]['motivo']=='REVISAO_OU_BYTES_SEM_VINCULO'
    monkeypatch.setattr(P,'revalidar_reserva',lambda n,c:False)
    chosen,gate=P.preparar_cobertura(report,case,minimo_s=1.4)
    assert not chosen and not gate['pronto_para_tts']


def test_e403_fallback_rejects_unbound_review(tmp_path,monkeypatch):
    from pathlib import Path
    from src.v3.pacote_biblioteca import sha
    monkeypatch.chdir(tmp_path)
    src=Path('stage_documental/x.jpg');src.parent.mkdir();src.write_bytes(b'fixture')
    n={'id':'n','mostrar':'exact','fatos':['f']}
    c={'tipo':'foto','local_source':str(src),'aquisicao':{'sha256':sha(src)},'decisao':{'necessidade_id':'n','revisao_id':'r'},
       'revisao':{'mostrar':'other'}}
    assert P.revalidar_reserva(n,c) is False


def test_e403_planning_scenario_exposes_gap_without_counting_unverified_media():
    tri={'v':{'id':'v','fatos':['f'],'mostrar':'real','necessidade':'registro'},
         'p':{'id':'p','fatos':['f'],'mostrar':'detail','necessidade':'registro'},
         'm':{'id':'m','fatos':['f'],'mostrar':'map','necessidade':'territorio'},
         'a':{'id':'a','fatos':['f'],'mostrar':'mechanism','necessidade':'lacuna_explicativa'}}
    case={'chapters':[{'needs':['v','p','m','a'],'speech':'exemplo'}]}
    chosen={'v':{'kind':'photo','cap':3.8,'min':1.4}}
    result=P.diagnostico_direcao(case,tri,{},chosen,[],minimo_s=60)
    p=result['planning_scenario']
    assert result['verified_private_capacity_s']==3.8
    assert p['scenario_capacity_s']==23.6 and p['scenario_deficit_s']==36.4
    assert not p['authorizes_new_render'] and p['not_a_hard_maximum']
    assert all(not x['verified'] for x in p['unfilled_assumptions'])


def test_e405_manual_complement_cannot_bypass_action_registration():
    from src.v4.formatos import complemento_integral_e314 as E
    need={'id':'n','necessidade':'lacuna_explicativa','mostrar':'Explicar replicação do DNA','fatos':['f'],'lacuna':'modelo','sujeito':'DNA'}
    row={'necessidade_id':'n','estado':'LACUNA_PENDENTE'}
    p={'necessidade_id':'n','renderer':'reference_science_dna_e402','publicar':False,'direitos_aprovados':False,'origem':'CURADORIA_HUMANA','fatos':['f'],'acao':need['mostrar'],'lacuna':'modelo','midia_adequada':False,'revisao_id':'r','justificativa':'Revisão privada de escopo factual do clipe','motivo_lacuna':'IMPOSSIVEL_FILMAR'}
    report={'publish':False,'triagem':[need],'cobertura':[row]}
    case={'chapters':[{'needs':['n'],'speech':'um dois'}]}
    chosen,gate=P.preparar_cobertura(report,case,animacoes={'n':p})
    assert not chosen and not gate['pronto_para_tts']
    decision,clip=E.selecionar_registrado(need,row,[p])
    assert clip is None and decision['rejeitados'][0]['motivo']=='E405-ANIMACAO-ACAO-NAO-REGISTRADA'
