"""Motor cinematic visual-first isolado: valida cenas e preserva origem sem green estético."""
import io
import json
from pathlib import Path
from PIL import Image
import pytest

from src.v4.formatos.filme_editorial import avaliar, preparar

ROOT = Path(__file__).resolve().parents[1]
PROVA = ROOT / 'docs/v4/formatos/filme_taiwan_prova.json'


def _plano():
    return json.loads(PROVA.read_text(encoding='utf-8'))


def test_plano_piloto_tem_seis_assuntos_reais_sem_cartao_mapa_global():
    plano = _plano()
    qa = avaliar(plano)
    assert qa['pronto'], qa['bloqueios']
    assert qa['medias_unicas'] >= 5
    assert qa['visual_approval'] == 'NAO_FOI_AVALIADO'
    assert all(s['type'] in ('photo','video','comparison') for s in plano['shots'])


def test_proibe_imagem_representativa_parecendo_registro_exato():
    plano = _plano()
    plano['shots'][0]['literal_identity'] = 'Foto supostamente de fábrica TSMC'
    x = avaliar(plano)
    assert 'F-REPRESENTATIVA-ROTULADA-LITERAL' in [e['codigo'] for e in x['bloqueios']]


def test_proibe_historia_com_duas_fotos_e_seis_cenas_repetidas():
    plano = _plano()
    for cena in plano['shots']:
        cena['asset'] = 'chip-macro'
        if cena['type'] == 'comparison':
            cena['assetB'] = 'fab-tsmc'
    x = avaliar(plano)
    assert not x['pronto']
    assert 'F-POUCO-ACERVO' in [e['codigo'] for e in x['bloqueios']]


def test_proibe_repeticao_sem_evento_intermediario():
    plano = _plano()
    plano['shots'][2]['cues'] = []
    plano['shots'][3]['end'] += 2
    qa = avaliar(plano)
    assert {'F-SEM-REVELACAO','F-PLANO-SEM-DIRECAO','F-LACUNA'} <= {
        e['codigo'] for e in qa['bloqueios']}


def test_prepara_midia_original_bit_a_bit_e_propriedades(tmp_path):
    plano = _plano()
    fontes = list(plano['media'])
    imagens={}
    for i,k in enumerate(fontes):
        im=Image.new('RGB',(820,820),(35+i*29,46+i*17,62+i*9))
        b=io.BytesIO()
        im.save(b,'JPEG',quality=95)
        imagens[plano['media'][k]['url']]=b.getvalue()
    r=preparar(plano,tmp_path/'saida',tmp_path/'public',
               downloader=lambda url: imagens[url])
    assert r['pronto'] and r['shots']==6 and r['midias']==len(fontes)
    props=json.loads((tmp_path/'saida'/'props.json').read_text())
    assert props['shots'][0]['asset'].startswith('film_editorial/')
    assert 'IMAGEM ILUSTRATIVA' not in props['shots'][1]['headline']
    assert props['shots'][1]['evidence'] == 'literal'
    assert all((tmp_path/'public'/s['asset']).is_file() for s in props['shots'])


def test_nao_assume_licenca_ou_host_publico_de_video():
    plano=_plano()
    plano['media']['fab-tsmc']['url']='https://random.site.invalid/imagem.jpg'
    plano['media']['fab-tsmc']['license']='???'
    qa=avaliar(plano)
    errs={e['codigo'] for e in qa['bloqueios']}
    assert 'F-LICENCA' in errs and 'F-ORIGEM-INSEGURA' in errs


def test_filme_final_exige_contrato_integral_mesmo_com_shots_tecnicamente_validos():
    p=_plano()
    p["tipo"]="FILME_FINAL"
    q=avaliar(p)
    codigos={x["codigo"] for x in q["bloqueios"]}
    assert "F-PORTAO-INTEGRAL-AUSENTE" in codigos
    assert not q["pronto"]


def test_filme_final_nao_aceita_contrato_de_outro_storyboard():
    p=_plano()
    p["tipo"]="FILME_FINAL"
    contrato=(ROOT/"docs/v4/formatos/CONTRATO_PILOTO_TAIWAN_INTEGRAL_20261119.json")
    p["contrato_integral"]=json.loads(contrato.read_text(encoding="utf8"))
    q=avaliar(p)
    codigos={x["codigo"] for x in q["bloqueios"]}
    assert "F-PORTAO-CONTRATO-DIVERGENTE" in codigos
    assert "F-PORTAO-INTEGRAL-BLOQUEADO" in codigos
    assert not q["pronto"]


def test_filme_final_nao_aceita_contrato_com_fontes_trocadas():
    p=_plano()
    p["tipo"]="FILME_FINAL"
    p["contrato_integral"]={
        "versao":1,"formato":"filme_editorial","tipo":"PRE_PRODUCAO_PRIVADA",
        "politica":{"publicar":False},
        "cenas":[{
            "id":s["id"],"inicio":s["start"],"fim":s["end"],
            "midia":{"tipo":"comparison" if s["type"]=="comparison" else "foto",
                     "asset_id":"fonte-externa"},
        } for s in p["shots"]]
    }
    q=avaliar(p)
    assert "F-PORTAO-FONTE-DIVERGENTE" in {x["codigo"] for x in q["bloqueios"]}
    assert not q["pronto"]


def test_declared_license_does_not_hide_pending_rights(tmp_path):
    p=_plano();mid=next(iter(p['media']))
    p['media'][mid]['rights_status']='REVIEW_PENDING'
    p['tipo']='PROVA_VISUAL_PRIVADA';p['publicar']=False
    im=Image.new('RGB',(820,820),'blue');b=io.BytesIO();im.save(b,'JPEG')
    r=preparar(p,tmp_path/'saida',tmp_path/'public',downloader=lambda _:b.getvalue())
    props=json.loads(Path(r['props']).read_text())
    assert props['private_review_only'] and mid in props['direitos_pendentes']
    p['tipo']='FILME_FINAL'
    assert 'F-DIREITOS-PENDENTES' in {e['codigo'] for e in avaliar(p)['bloqueios']}


def test_frame_aligned_duration_boundary_does_not_reject_float_noise():
    p=_plano()
    shot=next(s for s in p['shots'] if s['type']=='photo')
    shot['start']=52.53333333333333
    shot['end']=56.333333333333336
    def has_duration_error():
        return any(e['codigo']=='F-PLANO-SEM-DIRECAO' and e['cena']==shot['id'] for e in avaliar(p)['bloqueios'])
    assert not has_duration_error()
    shot['end']+=1/30
    assert has_duration_error()


def test_e403_taiwan_handoff_preserves_media_and_requires_credit_permission():
    from copy import deepcopy
    from src.v4.formatos.filme_editorial import aplicar_identidade_documental
    shot={'id':'real','type':'video','start':0.,'end':3.,
          'asset':'film_editorial/'+'a'*64+'.mp4','source':'Full author credit',
          'source_display':'Author','evidence':'representative',
          'framing_positions':[{'at':0.,'position':[.5,.5]}]}
    plan={'tipo':'PROVA_VISUAL_PRIVADA','publicar':False,
          'shots':[{**shot,'asset':'source'}],
          'media':{'source':{'credit':'Full author credit','page':'https://example.org/source',
                             'license':'CC BY 4.0','rights_status':'REVIEW_PENDING'}}}
    props={'preview':True,'private_review_only':True,'shots':[shot],'duracao':3.}
    original=deepcopy(props)
    out,report=aplicar_identidade_documental(props,plan)
    assert props==original
    assert out['documentary_media_preview'] is True
    assert out['shots'][0]['documentary_taiwan_typography_trial'] is True
    assert out['shots'][0]['documentary_clean_credit']['placement']=='POST_DESCRIPTION'
    assert report['routes'][0]['placement']=='POST_DESCRIPTION'
    assert report['routes'][0]['placement_reason']=='DECLARED_LICENSE_PRIVATE_REVIEW'
    assert report['visual_review']=='PENDING' and report['platform_safe_approval'] is False
    plan['documentary_credit_placement']={'source':'POST_DESCRIPTION'}
    out,report=aplicar_identidade_documental(props,plan)
    s=out['shots'][0]
    assert all(s[k]==v for k,v in shot.items())
    assert s['documentary_clean_credit']=={'placement':'POST_DESCRIPTION','private_only':True,
                                          'credit':'Author','context_label':'CONTEXTO'}
    assert report['routes'][0]['credit']=='Full author credit'
    assert report['routes'][0]['rights_status']=='REVIEW_PENDING'
    assert report['routes'][0]['placement']=='POST_DESCRIPTION'


def test_e403_taiwan_handoff_refuses_legacy_or_unbound_scene():
    from src.v4.formatos.filme_editorial import aplicar_identidade_documental
    from src.v4.formatos import politica_animacao as PA
    shot={'id':'map','type':'atlas_map','start':0.,'end':3.,'asset':'map'}
    plan={'tipo':'PROVA_VISUAL_PRIVADA','publicar':False,'shots':[shot],'media':{}}
    props={'preview':True,'private_review_only':True,'shots':[shot]}
    with pytest.raises(ValueError,match='ATLAS-SEM-LAYOUT'):
        aplicar_identidade_documental(props,plan)
    with pytest.raises(ValueError,match='ESCOPO'):
        aplicar_identidade_documental({**props,'animation_policy_mode':PA.LEGACY},plan)
    with pytest.raises(ValueError,match='TEMPO'):
        aplicar_identidade_documental({**props,'shots':[{**shot,'end':4.}]},plan)
    with pytest.raises(ValueError,match='CENAS'):
        aplicar_identidade_documental({**props,'shots':[]},plan)
    with pytest.raises(ValueError,match='ESCOPO'):
        aplicar_identidade_documental(props,{**plan,'publicar':True})


def test_e405_reviewed_static_bracket_can_use_taiwan_without_duplicated_credit():
    from src.v4.formatos.filme_editorial import aplicar_identidade_documental
    h='a'*64
    reveal={'at':1.,'label':'Observed region','bbox':[.2,.2,.4,.4],
            'sha256':h,'revisao_id':'review','status':'PRIVATE_STATIC_REVEAL_PENDING'}
    shot={'id':'photo','type':'photo','start':0.,'end':3.,'asset':'film_editorial/'+h+'.jpg',
          'source':'Author','source_display':'Author','evidence':'representative',
          'photo_framing':'integral','documentary_static_reveal':reveal}
    plan={'tipo':'PROVA_VISUAL_PRIVADA','publicar':False,'shots':[{**shot,'asset':'source'}],
          'media':{'source':{'credit':'Author','page':'https://example.org/source','license':'Public domain'}}}
    props={'preview':True,'private_review_only':True,'shots':[shot]}
    out,report=aplicar_identidade_documental(props,plan)
    s=out['shots'][0]
    assert s['documentary_static_reveal']==reveal and s['documentary_taiwan_typography_trial']
    assert s['documentary_clean_credit']['placement']=='POST_DESCRIPTION'
    assert report['routes'][0]['route']=='TAIWAN_MEDIA'
    zoom={**shot,'documentary_static_reveal':{**reveal,'detail_zoom':True}}
    out,report=aplicar_identidade_documental({**props,'shots':[zoom]},plan)
    assert report['routes'][0]['route']=='PROTECTED_SPECIALIZED_LANE'
    assert not out['shots'][0].get('documentary_clean_credit')
    plan['media']['source']['attribution_on_screen_required']=True
    out,report=aplicar_identidade_documental(props,plan)
    assert report['routes'][0]['placement']=='ON_SCREEN'
    assert not out['shots'][0].get('documentary_clean_credit')
