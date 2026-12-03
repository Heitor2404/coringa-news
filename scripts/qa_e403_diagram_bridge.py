"""E403: authenticate archived diagram and test actual pixels before private use.
No new animation renderer, narration, publication or approval.
"""
import base64,json,subprocess,sys
from pathlib import Path
from PIL import Image,ImageDraw,ImageChops,ImageStat
from scripts import qa_clean_compositor_e4022 as Q,qa_e4022_integrity as V
from scripts.qa_e4024_mixed import acquire
from scripts.qa_historico_aquisicao_e404 import read_verified
from src.v4.formatos import ponte_animacao_editorial as B,politica_animacao as PA,complemento_integral_e314 as E,ponte_cobertura_filme as P
ROOT=Q.ROOT
KEY='clean_shield_layers_e403'
def write(path,v):Path(path).write_text(json.dumps(v,ensure_ascii=False,indent=2))
def validate_proof(p,q,d,entry):
    if (p.get('schema')!='coringa.clean.diagram.private.v1' or p.get('publish') is not False or p.get('technical_gate') is not True or p.get('editorial_text_baked') is not False or p.get('sha256')!=d or p.get('frames')!=entry['frames'] or p.get('fps')!=30 or p.get('dimensions')!=[720,1280] or p.get('visual_approval')!='PENDING' or p.get('geometry',{}).get('stage')!=[36,320,664,910] or p.get('source',{}).get('kilauea')!=entry['source'] or q.get('sha256')!=d or q.get('publish') is not False or q.get('technical_gate') is not True or q.get('failed_frames')!=[]):
        raise ValueError('E403-DIAGRAM-PROOF')

def lane_pixels(src,frames):
    # Exact full-frame decode of the reserved regions of the existing expanded layout.
    # The original proof samples lanes only; this does not infer empty pixels from stage metadata.
    peaks=[]
    for y,h in ((0,300),(900,380)):
        cmd=['ffmpeg','-v','error','-xerror','-i',str(src),'-map','0:v:0','-vf',f'crop=720:{h}:0:{y},format=rgb24','-f','rawvideo','-']
        import numpy as np
        size=720*h*3;peak=0;count=0
        with subprocess.Popen(cmd,stdout=subprocess.PIPE) as proc:
            while True:
                raw=proc.stdout.read(size)
                if not raw:break
                if len(raw)!=size:raise ValueError('E403-DIAGRAM-DECODE')
                peak=max(peak,int(np.frombuffer(raw,dtype=np.uint8).max()));count+=1
            if proc.wait()!=0 or count!=frames or peak>8:raise ValueError(f'E403-DIAGRAM-LANE {y} {peak} {count}')
        peaks.append(peak)
    return peaks

def prepare():
    ROOT.mkdir(exist_ok=True)
    assert Q.gh('api','repos/'+Q.COFRE,'--jq','.private and (.id == 1454059520)')=='true'
    entry=PA.POLICY['external_candidates'][KEY];digest=entry['reference_sha256'];folder=entry['review_folder']
    p=read_verified(folder,'clean-proof.json');q=read_verified(folder,'qa.json');delivery=read_verified(folder,'delivery.json')
    validate_proof(p,q,digest,entry)
    assert delivery['publish'] is False and delivery['status']=='DELIVERED' and delivery['message_id']
    src=acquire(folder,'portrait.mp4',digest,Path('stage_documental/e403/shield'))
    B.verificar(KEY,src)
    peaks=lane_pixels(src,entry['frames'])
    root=Path('qa_archive_review');report=json.loads((root/'revisao.json').read_text());case=report['case']
    n=next(x for x in report['triagem'] if x['id']=='camadas')
    review={'publicar':False,'direitos_aprovados':False,'origem':'INSPECAO_ASSISTIDA_PRIVADA','necessidade_id':n['id'],'fatos':n['fatos'],'acao':n['mostrar'],'lacuna':n['lacuna'],'midia_adequada':False,'revisao_id':'e403-shield-'+digest[:16],'justificativa':'Nove amostras mostram sucessão de espalhamento, solidificação e novo fluxo. Esquema genérico sem escala; não é perfil medido nem filmagem de várias erupções. Arte simplificada, revisão editorial pendente.','motivo_lacuna':'IMPOSSIVEL_FILMAR'}
    sources={KEY:str(src)}
    packets,audit=E.selecionar_registrados(report,{n['id']:review},sources)
    assert set(packets)=={n['id']},audit
    assert not E.selecionar_registrados(report,{n['id']:{**review,'acao':'Mostrar perfil medido do vulcão'}},sources)[0]
    deliveries=json.loads((root/'entregas_verificadas.json').read_text())
    chosen,gate=P.preparar_cobertura(report,case,atlas=deliveries['atlas'],complementos_revisados=list(packets.values()))
    assert gate['cobertos']==7 and abs(gate['capacidade_s']-34.1)<.001 and not gate['pronto_para_tts'],gate['lacunas']
    deliveries.update(revisoes_complemento={n['id']:review},fontes_complemento=sources)
    write(root/'entregas_verificadas.json',deliveries);write(root/'coverage.json',gate);write(root/'diagram-lanes.json',{'publish':False,'sha256':digest,'frames_per_lane':300,'max_rgb':peaks,'scope':'expanded layout empty lanes'})
    clip=E.preparar(chosen[n['id']]['clip'],Q.PUBLIC);clip['lead']='Camadas vulcânicas'
    props=B.inserir({'shots':[],'duracao':0.,'preview':True,'private_review_only':True},clip,0,Q.PUBLIC)
    timings=[(0,80,'A lava se espalha.','lava'),(80,150,'O material esfria e se solidifica.','solidifica.'),(150,225,'Novos fluxos se sobrepõem.','fluxos'),(225,300,'Camadas constroem o relevo.','relevo.')]
    props.update(documentary_captions=[{'start':a/30,'end':z/30,'words':[{'w':w,'hl':w==h} for w in t.split()]} for a,z,t,h in timings],documentary_caption_origin='TEMPOS_EDITORIAIS_QA_SEM_VOZ',documentary_text_probe=True)
    write(ROOT/'props.json',props);write(ROOT/'bridge.json',{'publish':False,'source':str(src),'sha256':digest,'layout':entry['clean_layout'],'lane_max_rgb':peaks,'scope':'10s silent integration candidate, no measured voice or editorial approval'})
    print('E403 DIAGRAM COVERAGE',gate['capacidade_s'],flush=True)
def finish():
    f=ROOT/'portrait.mp4';p=json.loads((ROOT/'props.json').read_text());b=json.loads((ROOT/'bridge.json').read_text());rows=json.loads((ROOT/'text-probe.json').read_text())
    v=next(s for s in json.loads(subprocess.check_output(['ffprobe','-v','error','-show_streams','-of','json',str(f)]))['streams'] if s['codec_type']=='video')
    assert (v['width'],v['height'],int(v['nb_frames']),v['r_frame_rate'])==(720,1280,300,'30/1')
    subprocess.run(['ffmpeg','-v','error','-xerror','-i',str(f),'-f','null','-'],check=True)
    expected={' '.join(w['w'] for w in c['words']) for c in p['documentary_captions']}
    assert {x['text'] for x in rows if x['role']=='subtitle'}==expected
    assert all(x['fits'] and not x['evidenceCollision'] for x in rows)
    assert all(x['rect']==[66,1360,905,1510] for x in rows if x['role']=='subtitle')
    sheet=Image.new('RGB',(810,1506),'#111');draw=ImageDraw.Draw(sheet);diff=[]
    for i,t in enumerate((.5,1.6,2.7,3.8,4.9,6,7.1,8.2,9.3)):
        a=V.frame(b['source'],t);c=V.frame(f,t);box=(0,300,720,900)
        diff.append(sum(ImageStat.Stat(ImageChops.difference(a.crop(box),c.crop(box))).mean)/3)
        c.thumbnail((270,480));x=i%3*270;y=i//3*502;sheet.paste(c,(x,y));draw.text((x+4,y+480),str(t),fill='white')
    sheet.save(ROOT/'portrait-contact.jpg',quality=90)
    write(ROOT/'qa.json',{'publish':False,'technical_gate':max(diff)<=8,'sha256':B.sha(f),'frames':300,'stage_diff':diff,'visual_approval':'PENDING','caption_origin':'TEMPOS_EDITORIAIS_QA_SEM_VOZ'})
    assert max(diff)<=8,'E403-DIAGRAM-STAGE-DRIFT'
if __name__=='__main__':
    finish() if '--finish' in sys.argv else prepare()
