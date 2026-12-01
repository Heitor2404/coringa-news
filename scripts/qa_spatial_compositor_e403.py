"""E403 actual canonical 3D handoff, private laboratory integration only.
Reuse archived proof and exact clean bytes, not new models or a parallel compositor.
"""
import base64,hashlib,json,subprocess,wave
from pathlib import Path
import numpy as np
from PIL import Image,ImageDraw,ImageChops,ImageStat
from scripts import qa_clean_compositor_e4022 as Q,qa_e4022_integrity as V,qa_e4023_integrity as A
from scripts.qa_e4024_mixed import acquire
from src.v4.formatos import filme_editorial as F,politica_animacao as PA,complemento_integral_e314 as E,diretor_visual_e202 as D
from src.v4.formatos.narracao_cad_e47 import pcm,SR
ROOT=Q.ROOT;PUBLIC=Q.PUBLIC
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def write(n,v):(ROOT/n).write_text(json.dumps(v,ensure_ascii=False,indent=2))
def prepare():
    ROOT.mkdir(exist_ok=True)
    assert Q.gh('api','repos/'+Q.COFRE,'--jq','.private and (.id == 1454059520)')=='true'
    key='clean_spatial_wind_e403';entry=PA.POLICY['external_candidates'][key]
    digest=entry['reference_sha256'];folder=entry['review_folder']
    proof=Q.read(folder,'clean-proof.json');ann=Q.read(folder,'annotation-qa.json')
    assert proof['sha256']==digest and proof['technical_gate'] and proof['editorial_text_baked'] is False
    assert proof['asset_sha256']==entry['model_sha256'] and proof['geometry']['annotation_bbox_max_y']<=890
    assert ann['technical_gate'] and all(a['coverage']==1 and a['max_anchor_step_px']<=35 for a in ann['annotations'])
    src=acquire(folder,'portrait.mp4',digest,Path('stage_documental/e403/spatial'))
    action=entry['allowed_actions'][0]
    need={'id':'spatial','necessidade':'lacuna_explicativa','sujeito':'Rotor e nacele','mostrar':action,'lacuna':'Modelo idealizado com destaques e âncoras de partes, não registro literal de um equipamento.','fatos':['rotor','rotacao','nacele']}
    packet={'publicar':False,'direitos_aprovados':False,'origem':'INSPECAO_ASSISTIDA_PRIVADA','necessidade_id':need['id'],'fatos':need['fatos'],'acao':action,'lacuna':need['lacuna'],'midia_adequada':False,'revisao_id':'e403-'+digest[:16],'justificativa':'Prova privada de composição de uma reconstrução ilustrativa, não demonstração do interior do gerador.','motivo_lacuna':'IMPOSSIVEL_FILMAR','local_source':str(src),'renderer':key,'sha256':digest,'referencia':entry['source']}
    from src.v4.formatos import ponte_cobertura_filme as P
    case={'tema':'Turbina eólica','chapters':[{'title':'Rotor e nacele','needs':[need['id']]}],
          'documentary_identity':'TAIWAN_CURRENT_PRIVATE'}
    report={'publish':False,'triagem':[need],'cobertura':[{'necessidade_id':need['id'],'estado':'LACUNA_PENDENTE'}]}
    wrong={**packet,'acao':'Demonstrar engrenagens internas'}
    chosen,gate=P.preparar_cobertura(report,case,complementos_revisados=[wrong,packet])
    assert gate['capacidade_s']==8 and not gate['pronto_para_tts']
    assert gate['decisoes_complemento'][0]['decisao']=='COMPLEMENTO_PRIVADO_VERIFICADO'
    assert gate['decisoes_complemento'][0]['rejeitados']
    clip=chosen[need['id']]['clip']
    assert E.selecionar_registrado(need,{'estado':'CANDIDATO_PRIVADO_REVISADO'},[packet])[0]['decisao']=='USAR_MIDIA_REAL'
    assert E.selecionar_registrado(need,report['cobertura'][0],[wrong])[1] is None
    review={k:v for k,v in packet.items() if k not in ('renderer','sha256','referencia','local_source')}
    selected,audit=E.selecionar_registrados(report,{need['id']:review},{key:str(src)})
    assert selected[need['id']]['renderer']==key
    assert audit['routes'][0]['status']=='CANDIDATO_PRIVADO_VERIFICADO'
    assert not E.selecionar_registrados(report,{need['id']:review},{})[0]
    assert not E.selecionar_registrados(report,{need['id']:{**review,'renderer':key}},{key:str(src)})[0]
    _,gate2=P.preparar_cobertura(report,case,complementos_revisados=list(selected.values()))
    assert gate2['capacidade_s']==8 and not gate2['pronto_para_tts']
    write('registry-selection.json',audit)
    write('selection.json',gate)
    import sys
    if '--selection-only' in sys.argv:
        return
    # Negative scope test, with the real proof and exact bytes.
    bad={**clip,'animation_proof':{**clip['animation_proof'],'acao':'Demonstrar engrenagens internas'}}
    assert not PA.avaliar([bad],privado=True)['permitido']
    plan={'formato':'filme_editorial','tipo':'PROVA_VISUAL_PRIVADA','publicar':False,'titulo':'Turbina eólica','duracao':8.,'media':{},'shots':[clip],'necessidades_direcao':[need],'documentary_identity':'TAIWAN_CURRENT_PRIVATE'}
    write('plan.json',plan)
    res=F.preparar(plan,ROOT,PUBLIC,fragmento_misto=True)
    p=json.loads(Path(res['props']).read_text())
    assert p['shots'][0]['asset']==clip['asset'] and p['shots'][0]['animation_proof']==clip['animation_proof']
    p['documentary_text_probe']=True
    phrases=[('As pás formam o rotor.','rotor.',.1,2),('O vento faz o rotor girar.','girar.',2.2,5),('O gerador fica na nacele.','nacele.',5.2,8)]
    audio=np.zeros(round(8*SR),dtype='<i2');groups=[];report=[]
    for i,(txt,hl,lo,hi) in enumerate(phrases):
        f=ROOT/f'phrase-{i}.wav'
        subprocess.run(['espeak-ng','-v','pt-br','-s','195','-w',str(f),txt],check=True)
        data,a,b=pcm(f);pos=round(lo*SR);assert pos+len(data)<=round(hi*SR),('FALA_NAO_CABE',txt)
        audio[pos:pos+len(data)]=data
        st,en=(pos+a)/SR,(pos+b)/SR
        groups.append({'start':round(st,5),'end':round(en,5),'words':[{'w':w,'hl':w==hl} for w in txt.split()]})
        report.append({'text':txt,'start':st,'end':en,'wav_sha256':sha(f)})
    wav=ROOT/'voice.wav'
    with wave.open(str(wav),'wb') as f:
        f.setnchannels(1);f.setsampwidth(2);f.setframerate(SR);f.writeframes(audio.tobytes())
    voice='e202/'+sha(wav)+'.wav';(PUBLIC/'e202').mkdir(exist_ok=True);(PUBLIC/voice).write_bytes(wav.read_bytes())
    p=D.anexar_audio_documental(p,voice,groups,PUBLIC,'FRASES_MEDIDAS_LAB')
    write('props.json',p);write('sync.json',{'publish':False,'voice_sha256':sha(wav),'word_alignment':False,'phrases':report})
    write('bridge.json',{'publish':False,'source':str(src),'sha256':digest,'route':'E314/F.preparar/E207/FilmeEditorial','visual_approval':'PENDING'})
def visual():
    f=ROOT/'portrait.mp4';b=json.loads((ROOT/'bridge.json').read_text());p=json.loads((ROOT/'props.json').read_text());rows=json.loads((ROOT/'text-probe.json').read_text())
    v=next(s for s in json.loads(subprocess.check_output(['ffprobe','-v','error','-show_streams','-of','json',str(f)]))['streams'] if s['codec_type']=='video')
    assert (v['width'],v['height'],int(v['nb_frames']),v['r_frame_rate'])==(720,1280,240,'30/1')
    subprocess.run(['ffmpeg','-v','error','-xerror','-i',str(f),'-f','null','-'],check=True)
    expected={' '.join(w['w'] for w in c['words']) for c in p['documentary_captions']}
    assert {x['text'] for x in rows if x['role']=='subtitle'}==expected
    assert all(x['fits'] and not x['evidenceCollision'] for x in rows)
    assert not any(x['role']=='source' for x in rows)
    identity=json.loads((ROOT/'identidade-documental.json').read_text())
    assert identity['routes'][0]['route']=='CLEAN_ANIMATION' and identity['routes'][0]['page'].startswith('https://')
    board=Image.new('RGB',(810,1506),'#111');draw=ImageDraw.Draw(board);diffs=[]
    for i,t in enumerate((.3,1,1.7,2.4666667,3.5,4.5333333,5.4666667,6.5,7.5333333)):
        c=V.frame(f,t);a=V.frame(b['source'],t);box=(0,315,720,880)
        diffs.append(sum(ImageStat.Stat(ImageChops.difference(a.crop(box),c.crop(box))).mean)/3)
        c.thumbnail((270,480));x=i%3*270;y=i//3*502;board.paste(c,(x,y));draw.text((x+4,y+480),str(round(t,2)),fill='white')
    board.save(ROOT/'portrait-contact.jpg',quality=90)
    write('contact-envelope.json',{'mime':'image/jpeg','base64':base64.b64encode((ROOT/'portrait-contact.jpg').read_bytes()).decode()})
    write('qa.json',{'publish':False,'technical_gate':max(diffs)<=8,'stage_diff':diffs,'sha256':sha(f),'frames':240,'visual_approval':'PENDING','scope':'8s laboratory integration, not complete episode'})
    assert max(diffs)<=8,'SPATIAL_STAGE_DRIFT'
if __name__=='__main__':
    import sys
    if '--finish' in sys.argv:V.main=visual;A.main()
    else:prepare()
