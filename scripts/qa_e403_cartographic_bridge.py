"""Explicit factual replan for static official cartography, using existing photo route.
Never turn a cartographic file into an ATLAS proof or evidence of continuous motion.
"""
import copy,json,hashlib,tempfile,subprocess,base64,sys
from pathlib import Path
from PIL import Image,ImageDraw
from scripts import qa_clean_compositor_e4022 as Q,qa_e4022_integrity as V,qa_e403_reviewed_coverage as R
from scripts.qa_e4024_mixed import acquire
from scripts.qa_historico_aquisicao_e404 import read_verified
from scripts.espelhar_revisao_cofre import image_bytes
from src.v4.formatos import diretor_visual_e202 as D, revisao_documental as REV, ponte_cobertura_filme as P, filme_editorial as F, complemento_integral_e314 as E
ROOT=Q.ROOT
ARCH=Path('qa_archive_review')
def write(p,x):Path(p).write_text(json.dumps(x,ensure_ascii=False,indent=2))
def replan(case,spec):
    case=copy.deepcopy(case)
    maps=spec['maps'];m=maps[0];t=maps[1]
    n=next(n for n in case['necessidades'] if n['id']==m['id'])
    assert n['necessidade']=='territorio' and n['fatos']==[m['fact']]
    n.update(necessidade='registro',evidencia_visual='estatica',papel_visual='localizacao',mostrar=m['show'],sujeito=m['title'])
    n.pop('objetivo_geografico',None)
    case['fatos'].append({'id':'termica','tipo':'fato_documental','descricao':'Os mapas térmicos de 1 e 2 de abril de 2025 mostram distribuições distintas de lava na caldeira.','fonte':'https://www.usgs.gov/media/images/april-1-and-2-2025-thermal-maps-episode-16-summit-activity-kilauea'})
    case['necessidades'].append({'id':t['id'],'fatos':[t['fact']],'sujeito':t['title'],'mostrar':t['show'],'necessidade':'registro','evidencia_visual':'estatica','papel_visual':'estrutura','preferencia_midia':'adequada_ao_fato','consultas_en':[]})
    index=next(i for i,c in enumerate(case['chapters']) if 'escoamento' in c['needs'])
    case['chapters'].insert(index+1,{'title':'Comparação térmica','speech':'Os mapas térmicos de primeiro e dois de abril mostram distribuições diferentes da lava.','needs':[t['id']],'source':case['fatos'][-1]['fonte']})
    case['avaliar_recorte_foto']=False
    assert next(n for n in case['necessidades'] if n['id']=='escoamento')['evidencia_visual']=='movimento'
    return case

def bind(m,n):
    f=m['folder'];a=read_verified(f,'acquisition.json');h=m['sha256']
    assert a['publish'] is False and a['decode'] is True and a['errors']==[] and a['media_type']=='cartographic_reference'
    assert a['atlas_certificate'] is False and a['continuous_motion'] is False and a['semantic_approval'] is False
    assert a['need_id']==n['id']==m['id'] and n['mostrar']==m['show'] and n['fatos']==[m['fact']] and n['evidencia_visual']=='estatica'
    assert a['sha256']==h and a['license_declared']=='Public Domain' and a['rights_status']=='REVIEW_PENDING'
    assert a['filename'] in ('original.jpg','original.png')
    src=acquire(f,a['filename'],h,Path('stage_documental/e403-carto')/n['id'])
    assert src.stat().st_size==a['bytes']
    index=Q.read(f,'index.json')
    row=next(x for x in index['arquivos'] if x['arquivo']=='contact.jpg')
    d=json.loads(Q.gh('api',f'repos/{Q.COFRE}/contents/revisoes/{f}/contact.jpg?ref=revisao-privada'))
    raw=base64.b64decode(d['content'])
    assert index['publicar'] is False and index['id']==f and len(raw)==row['bytes'] and hashlib.sha256(raw).hexdigest()==row['sha256']
    assert R.git_blob(raw)==d['sha']
    with Image.open(src) as im:
        im.load();assert list(im.size)==a['dimensions']
        preview=im.copy().convert('RGB');preview.thumbnail((1600,1600))
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/'contact.jpg';preview.save(p,quality=92)
            assert image_bytes(p)==raw,'CARTO-CONTACT-REPLAY'
        response={'veredito':'pertinente','natureza_visual':'mosaico_observacional','inspecao':m['inspection'],'evidencia_direta':{'classe':'direta','detalhe':m['detail'],'escala':'xy_0_1000','bbox':m['bbox']}}
        q=REV.revisar_foto({'expected_sha256':h},preview,n,lambda *_:copy.deepcopy(response))
    q.update(provedor='inspecao_assistida_cartografica',chamadas_logicas=0,contact_blob=d['sha'])
    acq={'sha256':h,'bytes':a['bytes'],'width':a['dimensions'][0],'height':a['dimensions'][1],'duration_s':None,'url_adquirida':a['url_adquirida']}
    c={'fonte':'usgs_pagina','source_id':a['page'],'url':a['page'],'pagina':a['page'],'tipo':'foto','credito':a['credit'],'licenca':'Public domain','recibo_usgs':a['receipt'],'aquisicao':acq,'local_source':str(src),'revisao':q,'cartographic_scope':a['scope']}
    c['decisao']=REV.decidir(n,c,q,tipo='foto')
    assert c['decisao']['estado']=='PERTINENTE_PRIVADO',c['decisao']
    # The same pixels never pass the movement gate.
    assert REV.decidir({**n,'evidencia_visual':'movimento'},c,q,tipo='foto')['estado']!='PERTINENTE_PRIVADO'
    return c

def prepare():
    spec=json.loads(Path('benchmarks/e403/kilauea-cartographic-review.json').read_text())
    assert spec['publish'] is False
    assert Q.gh('api','repos/'+Q.COFRE,'--jq','.private and (.id == 1454059520)')=='true'
    report=json.loads((ARCH/'revisao.json').read_text());old=report['case'];case=replan(old,spec)
    tri=D.triagem_documental(case['necessidades'],case['fatos'],progressivo=True)
    for n in tri:n.update(exigir_evidencia_direta=True,exigir_legibilidade=True)
    oldrows={r['necessidade_id']:r for r in report['cobertura']}
    new={}
    for m in spec['maps']:
        n=next(n for n in tri if n['id']==m['id']);c=bind(m,n);new[n['id']]=c
        oldrows[n['id']]={'necessidade_id':n['id'],'estado':'CANDIDATO_PRIVADO_REVISADO','selecionado':[c['fonte'],c['source_id']],'rodadas':[{'pesquisa':{'candidatos':[c]}}]}
    report.update(case=case,triagem=tri,cobertura=[oldrows[n['id']] for n in tri])
    delivery=json.loads((ARCH/'entregas_verificadas.json').read_text())
    packets,audit=E.selecionar_registrados(report,delivery['revisoes_complemento'],delivery['fontes_complemento'])
    chosen,gate=P.preparar_cobertura(report,case,atlas=delivery['atlas'],complementos_revisados=list(packets.values()))
    assert gate['cobertos']==9 and gate['total']==11 and abs(gate['capacidade_s']-41.7)<.001 and not gate['pronto_para_tts'],gate['lacunas']
    assert all(chosen[i]['kind']=='photo' for i in new) and 'escoamento' not in chosen and 'perfil' not in chosen
    write(ARCH/'revisao.json',report);write(ARCH/'coverage.json',gate)
    write(ARCH/'cartographic-replan.json',{'publish':False,'prior_case':old,'new_case':case,'scope':'location via official cartography; thermal comparison distinct; movement and profile remain open','coverage':gate})
    # Render only the two new maps, not the already delivered diagram or Atlas.
    fragment={**case,'chapters':[{'title':m['title'],'needs':[m['id']]} for m in spec['maps']]}
    plan=P.plano(fragment,{i:chosen[i] for i in new},[114,228])
    for s in plan['shots']:
        assert s['photo_framing']=='integral' and 'photo_roi_candidate' not in s
    result=F.preparar(plan,ROOT,Q.PUBLIC,fragmento_misto=True)
    p=json.loads(Path(result['props']).read_text())
    p['documentary_text_probe']=True
    p['documentary_captions']=[{'start':i*3.8,'end':(i+1)*3.8,'words':[{'w':w,'hl':w==m['keyword']} for w in m['caption'].split()]} for i,m in enumerate(spec['maps'])]
    p['documentary_caption_origin']='TEMPOS_EDITORIAIS_QA_MAPAS_SEM_VOZ'
    assert all(s['type']=='photo' and s['photo_framing']=='integral' and not s.get('photo_crop_preview') for s in p['shots'])
    # Explicit private protection for dense official reference maps: keep all
    # labels and pixels, reflow only when the existing viewport cannot fit text.
    for shot in p['shots']:shot['documentary_dense_reference']=True
    write(ROOT/'props.json',p);write(ROOT/'cartographic-plan.json',plan)
    print('E403 CARTOGRAPHIC COVERAGE',gate['capacidade_s'],flush=True)
def finish():
    f=ROOT/'portrait.mp4';p=json.loads((ROOT/'props.json').read_text());rows=json.loads((ROOT/'text-probe.json').read_text())
    v=next(s for s in json.loads(subprocess.check_output(['ffprobe','-v','error','-show_streams','-of','json',str(f)]))['streams'] if s['codec_type']=='video')
    assert (v['width'],v['height'],int(v['nb_frames']),v['r_frame_rate'])==(720,1280,228,'30/1')
    subprocess.run(['ffmpeg','-v','error','-xerror','-i',str(f),'-f','null','-'],check=True)
    expected={' '.join(w['w'] for w in c['words']) for c in p['documentary_captions']}
    assert {r['text'] for r in rows if r['role']=='subtitle'}==expected
    assert all(r['fits'] and not r['evidenceCollision'] and not r['unknownEvidenceOverlay'] for r in rows),rows
    assert {r['shot'] for r in rows if r['role']=='subtitle'}=={'caldeira','comparacao_termica'}
    assert all(r['safeTrialStatus'] in ('E403_TAIWAN_PROTECTED_PENDING','E403_TAIWAN_DENSE_REFLOW_PENDING') and r['taiwanTrialBlocked'] is None for r in rows),rows
    assert all(r['roiStatus']=='FULL_SOURCE_PROTECTED' and r['centeredFit']=='contain' for r in rows)
    assert all(r['font']>=46 for r in rows if r['role']=='subtitle')
    sheet=Image.new('RGB',(810,1004),'#111');draw=ImageDraw.Draw(sheet)
    for i,t in enumerate((.5,1.8,3.4,4.3,5.6,7.1)):
        im=V.frame(f,t);im.thumbnail((270,480));x=i%3*270;y=i//3*502;sheet.paste(im,(x,y));draw.text((x+4,y+480),str(t),fill='white')
    sheet.save(ROOT/'portrait-contact.jpg',quality=90)
    write(ROOT/'qa.json',{'publish':False,'technical_gate':True,'frames':228,'sha256':P.sha(f),'visual_approval':'PENDING','scope':'static maps only, no motion or voice claim','taiwan_protected_geometry':True})
if __name__=='__main__':
    finish() if '--finish' in sys.argv else prepare()
