"""Private documentary fragment: actual NOAA footage + owner-reference waves.
Not a 60s episode or production approval. No external download or paid API."""
import json,hashlib,subprocess,wave
import numpy as np
from pathlib import Path
from scripts import qa_clean_compositor_e4022 as Q
from src.v4.formatos import filme_editorial as F,politica_animacao as PA,complemento_integral_e314 as E,diretor_visual_e202 as D
from src.v4.formatos.clean_animation_e402 import validate_reference
from src.v4.formatos.narracao_cad_e47 import pcm,SR
ROOT=Q.ROOT;PUBLIC=Q.PUBLIC
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def acquire(folder,name,digest,target):
    tag='review-'+folder
    assert json.loads(Q.gh('release','view',tag,'--repo',Q.COFRE,'--json','isDraft'))['isDraft'] is True
    target.mkdir(parents=True,exist_ok=True)
    p=target/name
    if p.is_file() and sha(p)==digest:return p
    if p.exists():raise ValueError('E406-REGISTRADO-BYTES-DIVERGENTES')
    subprocess.run(['gh','release','download',tag,'--repo',Q.COFRE,'--pattern',name,'--dir',str(target)],check=True)
    if sha(p)!=digest:raise ValueError('E406-REGISTRADO-HASH')
    return p
def main():
    ROOT.mkdir(exist_ok=True)
    assert Q.gh('api','repos/'+Q.COFRE,'--jq','.private and (.id == 1454059520)')=='true'
    noaa='e4024-noaa-46509947770-1';a=Q.read(noaa,'acquisition.json')
    assert a['decode'] and a['errors']==[] and a['http']==200
    raw=acquire(noaa,'noaa-original.mp4',a['sha256'],Path('stage_documental/e4024/noaa'))
    assert raw.stat().st_size==a['bytes']
    key='reference_science_waves_e402';entry=PA.POLICY['external_candidates'][key]
    digest=entry['reference_sha256'];folder=entry['review_folder']
    proof=Q.read(folder,'reference-proof.json');qa=Q.read(folder,'qa.json')
    layout=validate_reference(proof,digest)
    assert qa['sha256']==digest and qa['technical_gate'] and not qa['errors']
    anim=acquire(folder,'portrait.mp4',digest,Path('stage_documental/e4024/waves'))
    asset={'local_source':str(raw),'media_type':'video','expected_sha256':a['sha256'],'page':a['page'],'credit':a['credit'],'license':'REVIEW_PENDING','rights_status':'REVIEW_PENDING','width':1920,'height':1080,'duration_s':a['duration_s'],'documentary_receipt':{'provedor':'noaa_contextual_e402','publicar':False,'direitos_aprovados':False,'sha256_origem':a['sha256'],'bytes':a['bytes'],'url_adquirida':a['url'],'recibo':{'direitos':'PENDENTE_AUDITORIA_INDIVIDUAL','review_run':46509947770,'scope':'CONTEXT_ONLY'}}}
    assert F.recibo_documental_valido(asset)
    def real(cid,start,end,source,headline):
        return {'id':cid,'type':'video','asset':'sea','start':start,'end':end,'source_in_seconds':source,'video_zoom':1,'lead':'Ondas no oceano','headline':headline,'subject':'Mar agitado observado do convés; contexto, não demonstra interferência.','evidence':'representative','focus':[.5,.5],'cues':[{'at':.3,'label':'MAR AGITADO'}],'video_framing':{'modo':'fonte_integral','sha256_origem':a['sha256'],'inspecao':'Nove quadros: convés, horizonte e espuma; logo NOAA no canto superior esquerdo.','motivo':'Preservar o registro integral e a atribuição da NOAA; não inventar prova de interferência.'}}
    need={'id':'waves','necessidade':'lacuna_explicativa','sujeito':'Interferência de ondas','mostrar':'Demonstrar a soma de dois pulsos em modelo linear','lacuna':'A filmagem contextual não isola os dois pulsos nem suas amplitudes.','fatos':['superposicao']}
    packet={'publicar':False,'direitos_aprovados':False,'origem':'INSPECAO_ASSISTIDA_PRIVADA','necessidade_id':need['id'],'fatos':need['fatos'],'acao':need['mostrar'],'lacuna':need['lacuna'],'midia_adequada':False,'revisao_id':'e4024-reference-'+digest[:16],'justificativa':'Representação matemática idealizada, não prova literal de interação no oceano.','motivo_lacuna':'IMPOSSIVEL_FILMAR','local_source':str(anim),'renderer':key,'sha256':digest,'referencia':entry['source']}
    clip=E.entrega(need,{'estado':'LACUNA_PENDENTE'},packet)
    clip.update(start=3.,end=11.,lead='Interferência de ondas')
    plan={'formato':'filme_editorial','tipo':'PROVA_VISUAL_PRIVADA','publicar':False,'titulo':'O que acontece quando ondas se encontram?','duracao':14.,'media':{'sea':asset},'shots':[real('open',0,3,0,'O que ocorre quando ondas se encontram?'),clip,real('return',11,14,12,'O mar real é mais complexo.')],'necessidades_direcao':[need]}
    (ROOT/'plan.json').write_text(json.dumps(plan,ensure_ascii=False,indent=2))
    result=F.preparar(plan,ROOT,PUBLIC,fragmento_misto=True)
    p=json.loads(Path(result['props']).read_text())
    p.pop('safe_area_profile',None)
    for s in p['shots']:
        if s['type']=='animation_clip':s['lead']='Interferência de ondas'
        else:s.update(documentary_taiwan_typography_trial=True,documentary_clean_credit={'placement':'POST_DESCRIPTION','private_only':True,'credit':s['source'],'context_label':'REGISTRO REAL · CONTEXTO'})
    credits=[{'shot':s['id'],'credit':s.get('source_display') or s['source'],'source':s['source'],'placement':'POST_DESCRIPTION','evidence':s['evidence'],'rights_status':'REVIEW_PENDING'} for s in p['shots']]
    (ROOT/'credits.json').write_text(json.dumps({'publish':False,'credits':credits,'media':plan['media'],'animation_source':entry},ensure_ascii=False,indent=2))
    p.update(documentary_text_probe=True,documentary_media_preview=True,preview=True,private_review_only=True)
    # Match E386/E387 exactly, including the contextual label and source credit.
    for shot in p['shots']:
        if shot['type']=='video':
            credit=shot['documentary_clean_credit']
            assert p['documentary_media_preview'] and credit['private_only'] and credit['placement']=='POST_DESCRIPTION' and credit['credit']==shot['source'] and credit['context_label']
    # Phrase windows are anchored to the animation; measured speech, not word timings.
    phrases=[('open','Ondas podem se encontrar.','encontrar.',0.12,3),('waves','Pulsos de mesmo sinal se somam.','somam.',3.6,7),('waves','Pulsos opostos podem se cancelar.','cancelar.',7.65,11),('return','No mar, tudo é mais complexo.','complexo.',11.08,14)]
    audio=np.zeros(round(14*SR),dtype='<i2');groups=[];report=[]
    for i,(cid,txt,hl,lo,hi) in enumerate(phrases):
        wav=ROOT/f'phrase-{i}.wav';subprocess.run(['espeak-ng','-v','pt-br','-s','185','-w',str(wav),txt],check=True)
        data,a0,b0=pcm(wav);pos=round(lo*SR)
        assert pos+len(data)<=round(hi*SR),('FALA_NAO_CABE',txt)
        audio[pos:pos+len(data)]=data
        st,en=(pos+a0)/SR,(pos+b0)/SR
        groups.append({'start':round(st,5),'end':round(en,5),'words':[{'w':w,'hl':w==hl} for w in txt.split()]})
        report.append({'shot':cid,'text':txt,'start':st,'end':en,'wav_sha256':sha(wav)})
    wav=ROOT/'voice.wav'
    with wave.open(str(wav),'wb') as f:
        f.setnchannels(1);f.setsampwidth(2);f.setframerate(SR);f.writeframes(audio.tobytes())
    voice='e202/'+sha(wav)+'.wav';(PUBLIC/'e202').mkdir(exist_ok=True);(PUBLIC/voice).write_bytes(wav.read_bytes())
    p=D.anexar_audio_documental(p,voice,groups,PUBLIC,'FRASES_MEDIDAS_LAB')
    (ROOT/'props.json').write_text(json.dumps(p,ensure_ascii=False,indent=2))
    (ROOT/'bridge.json').write_text(json.dumps({'publish':False,'source':str(anim),'source_sha256':digest,'layout':layout,'noaa_sha256':sha(raw),'noaa_scope':'CONTEXT_ONLY','duration':14,'visual_approval':'PENDING'},indent=2))
    (ROOT/'sync.json').write_text(json.dumps({'publish':False,'voice_sha256':sha(wav),'word_alignment':False,'phrases':report},ensure_ascii=False,indent=2))
if __name__=='__main__':main()
