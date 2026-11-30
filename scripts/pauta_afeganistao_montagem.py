"""Assemble the actual 64s editorial review using the existing compositor.
Explicit assisted editorial draft, NOT full production-gate approval.
No new voice, network media acquisition, renderer, or public posting."""
import hashlib,json,math,shutil,subprocess,wave
from pathlib import Path
from PIL import Image,ImageDraw,ImageFont
from io import BytesIO
from scripts import qa_clean_compositor_e4022 as Q
from scripts.qa_e4024_mixed import acquire
from src.v4.formatos import diretor_visual_e202 as D
ROOT=Path('qa_e4022');PUBLIC=Q.PUBLIC
NEWS='https://www.afintl.com/en/202611306917'
EDU='https://www.unicef.org/afghanistan/press-releases/more-half-primary-school-age-children-afghanistan-outside-formal-education-unesco'
UN='https://brasil.unwomen.org/pt-br/stories/noticia/2026/11/briefing-de-imprensa-afeganistao'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def write(p,obj):p.write_text(json.dumps(obj,ensure_ascii=False,indent=2))
def bind(p,ext=None):
    h=sha(p);dest=PUBLIC/'film_editorial'/(h+(ext or p.suffix));dest.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(p,dest)
    return 'film_editorial/'+dest.name
def main():
    ROOT.mkdir(exist_ok=True)
    assert Q.gh('api','repos/'+Q.COFRE,'--jq','.private and (.id == 1454059520)')=='true'
    folder='afeganistao-voice-46524006276-1';v=Q.read(folder,'voice.json')
    assert v['audio_sha256']=='14a2ac6c212a2faebb3ea11ae9c19b28c4ee32f256a9dc0c587ecd34a6fbd2b5'
    assert sha(Path('docs/pautas/2026-11-30-afeganistao-voz.json'))==v['script_sha256']
    audio=acquire(folder,'voz.wav',v['audio_sha256'],ROOT/'voice')
    with wave.open(str(audio),'rb') as w:duration=w.getnframes()/w.getframerate()
    total=math.ceil(duration*30)/30;assert 60<=total<=100
    assets={};credits=[]
    for key,folder,digest in [
      ('write','afeganistao-publico-escrita-46528549408-1','97bc6e7cd1feeef2b2ff192993c118d3844b7125622962e85cccac5e88232d76'),
      ('hospital','afeganistao-hospital-46527907027-1','e5c5e1a4e0b62c3bf8e3cc77377b06c50a9ae0ec340ad04781d26fb7803584c3')]:
        a=Q.read(folder,'acquisition.json');assert a['sha256']==digest and a['decode'] and not a['errors']
        p=acquire(folder,a['file'],digest,ROOT/'media'/key)
        assert p.stat().st_size==a['bytes']
        if a['kind']=='video':assert a['dimensions']==[1080,1920] and a['portrait']
        assets[key]={**a,'asset':bind(p)}
        credits.append({'key':key,**a})
    # Use only the two useful original reports. The journalism report has
    # visible AFP/other third-party marks and is deliberately excluded.
    for key,folder,digest in [
      ('kabul','afeganistao-voa-escola-46531297764-1','d509d9fa166b16ffc67483e655e6aec03e91891f69179ebb0e6c5ba80f0b8e9a'),
      ('herat','afeganistao-voa-trabalho-46531297764-1','6cf801ba86d9793ffd058d3b743b4194f4e7fcb55ca8468757a7b247a25a1b72')]:
        a=Q.read(folder,'acquisition.json')
        assert a['sha256']==digest and a['decode'] and not a['errors'] and a['dimensions']==[1920,1080]
        p=acquire(folder,'source.mp4',digest,ROOT/'media'/key)
        assert p.stat().st_size==a['bytes']
        assets[key]={**a,'kind':'video','asset':bind(p),'local':str(p)}
        credits.append({'key':key,**a,'usage':'Private draft only; original VOA attribution; individual window and trademark review pending'})
    shots=[];edit=[]
    def frame(t):return round(t*30)/30
    def add(key,end,lead,label,source_in=0):
        a=assets[key];start=shots[-1]['end'] if shots else 0;end=frame(end) if end!=total else total
        assert end>start
        kind=a['kind'];src=a['credit']
        if kind=='video':assert source_in+end-start<=a['duration_s']+.001
        s={'id':f's{len(shots):02d}','start':start,'end':end,'type':kind,'asset':a['asset'],'source':src,'evidence':'representative','subject':a['scope'],'lead':lead,'headline':lead,'source_dimensions':a['dimensions'],'focus':[.5,.5],
        'documentary_taiwan_typography_trial':True,'documentary_overlay_trial':60,'documentary_clean_credit':{'placement':'POST_DESCRIPTION','private_only':True,'credit':src,'context_label':label}}
        if kind=='video':s['source_in_seconds']=source_in
        if key in ('kabul','herat'):
            assert label=='ARQUIVO 2023'
            s['video_context_layout']='cena_integral'
            s['documentary_integral_required']=True
            s.pop('documentary_overlay_trial',None)
        else:s['photo_framing']='integral'
        shots.append(s);edit.append({'shot':s['id'],'asset':key,'start':start,'end':end,'scope':a['scope'],'source_sha256':a['sha256'],'source_in':source_in})
    def panel(key,end,lead,rows,url):
        # Original explanatory typography; not a screenshot, fabricated prescription, or evidence.
        p=ROOT/(key+'.png');im=Image.new('RGB',(1080,1920),'#000000');d=ImageDraw.Draw(im)
        font='/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'
        y=535
        for text,size,color in rows:
            f=ImageFont.truetype(font,size)
            lines=[]
            for word in text.split():
                if lines and d.textlength(lines[-1]+' '+word,font=f)<=900:lines[-1]+=' '+word
                else:lines.append(word)
            for line in lines:
                assert d.textlength(line,font=f)<=910
                d.text((66,y),line,font=f,fill=color);y+=size+16
            y+=26
        assert y<=1180,(key,y)
        im.save(p)
        assets[key]={'kind':'photo','asset':bind(p),'dimensions':[1080,1920],'sha256':sha(p),'credit':'Coringa Explica · síntese editorial autoral','scope':'Síntese autoral, não documento ou fotografia do caso','page':url}
        credits.append({'key':key,**assets[key]})
        add(key,end,lead,'SÍNTESE')
    white='#F5F2EB';gold='#FFD21F';gray='#A9B4C0'
    panel('hook',3.2,'Relatos em Balkh',[('BIBI',170,gold),('Nomes de pacientes substituídos',67,white),('Afghanistan International · 30/11/2026',33,gray)],NEWS)
    add('write',6.5,'Registros médicos','ILUSTRAÇÃO',0)
    add('kabul',9.7,'Cabul','ARQUIVO 2023',50.5)
    # Use native atlas if its cartographic gate passes; textual location is an explicit fallback.
    try:
        from scripts import qa_documentario_geografia_e219 as G
        G.MAP=ROOT/'atlas'
        span=frame(12.93)-shots[-1]['end']
        ch={'title':'Norte do Afeganistão','atlas':{'roi':[51,23,81,49],'label':'Balkh','lonlat':[67.1,36.7],'raster':'bmng_asia_continente'}}
        clip,proof=G.mapclip(ch,span,documentary_layout=True)
        a=json.loads(proof.read_text());assert a['quadros_decodificados']>0
        start=shots[-1]['end'];end=frame(12.93)
        shots.append({'id':'mapa','type':'atlas_map','asset':bind(clip),'source':'NASA Blue Marble / ATLAS','evidence':'explainer','subject':'Localização aproximada da província de Balkh','start':start,'end':end,'lead':'Afeganistão','headline':'Balkh','documentary_atlas_layout':True})
        edit.append({'shot':'mapa','start':start,'end':end,'scope':'Localização aproximada, não registro do fato','proof':a})
        credits.append({'key':'atlas','source':'NASA Blue Marble / ATLAS','proof':a})
    except Exception as e:
        write(ROOT/'map-fallback.json',{'reason':str(e)[:400],'fallback':'textual location; no invented map'})
        panel('location',12.93,'Localização',[('AFEGANISTÃO',77,white),('Balkh',150,gold),('Província no norte do país',54,gray)],NEWS)
    panel('meaning',16.47,'O que significa?',[('Bibi',170,gold),('Senhora ou avó',82,white)],NEWS)
    add('write',20.89,'Registros médicos','ILUSTRAÇÃO',3.2)
    panel('uncertain',27.11,'Origem incerta',[('ORIENTAÇÃO VERBAL?',75,white),('OU INICIATIVA DOS PROFISSIONAIS?',60,white),('Origem não confirmada',43,gold)],NEWS)
    panel('denial',30.19,'Resposta oficial',[('O Talibã nega',87,white),('ter emitido uma determinação oficial',58,gold)],NEWS)
    panel('risk',33.4,'Risco de identificação',[('PACIENTE A  →  BIBI',58,white),('PACIENTE B  →  BIBI',58,white),('Exemplo hipotético',38,gold)],NEWS)
    panel('risk2',36.59,'Risco de identificação',[('Mesmo termo',91,gold),('Identificação mais difícil',61,white),('Risco potencial, não erro comprovado',35,gray)],NEWS)
    add('herat',39.98,'Herat · Trabalho','ARQUIVO 2023',39.7)
    add('kabul',43.3,'Cabul','ARQUIVO 2023',55.4)
    add('kabul',46.5,'Educação · Cabul','ARQUIVO 2023',9.0)
    start=shots[-1]['end'];end=frame(50.03)
    claim={'schema':'coringa.motion.claim.private.v1','publish':False,'fixture':False,'title':'ENSINO SECUNDÁRIO','scope':'Meninas afegãs privadas de ensino secundário desde 2021 · UNESCO e UNICEF','source':{'url':EDU,'statement':'Mais de 2,6 milhões de meninas privadas de ensino secundário desde 2021','date':'2026-11-04'},'shape':'scalar','values':[{'label':'Meninas','value':2.6}],'unit':'milhões','relation':'lower'}
    shots.append({'id':'education-stat','start':start,'end':end,'type':'photo','graphic_original':True,'evidence':'explainer','source':'UNESCO e UNICEF','subject':claim['scope'],'lead':claim['title'],'headline':'Mais de 2,6 milhões de meninas','documentary_chart_trial':claim})
    edit.append({'shot':'education-stat','start':start,'end':end,'scope':claim['scope'],'source':EDU});credits.append({'key':'stat','source':claim['source']})
    add('hospital',53.0,'Gardez, Paktia · 2009','ARQUIVO')
    panel('health',57.35,'Saúde das mulheres',[('Formação profissional',71,white),('Acesso ao atendimento',71,white),('Alerta da ONU Mulheres',43,gold)],UN)
    panel('closing',total,'Balkh',[('Identidade',113,gold),('e acesso à saúde',84,white),('Relatos locais · ordem oficial não confirmada',33,gray)],NEWS)
    # Review exact cut windows, not just coarse source contact sheets.
    samples=[]
    for shot,record in zip(shots,edit,strict=True):
        key=record.get('asset')
        if key not in ('kabul','herat'):continue
        t0=record['source_in'];span=record['end']-record['start']
        for i in range(5):
            t=t0+(span-.1)*i/4
            im=Image.open(BytesIO(subprocess.check_output(['ffmpeg','-v','error','-ss',str(t),'-i',assets[key]['local'],'-frames:v','1','-f','image2pipe','-vcodec','png','-']))).convert('RGB')
            im.thumbnail((320,180));samples.append((im,key,t))
    sheet=Image.new('RGB',(1600,200*((len(samples)+4)//5)),'#111');draw=ImageDraw.Draw(sheet)
    for i,(im,key,t) in enumerate(samples):
        x=i%5*320;y=i//5*200;sheet.paste(im,(x,y));draw.text((x+4,y+181),f'{key} {t:.2f}s',fill='white')
    jpg=ROOT/'voa-windows.jpg';sheet.save(jpg,quality=85)
    import base64
    write(ROOT/'voa-windows-envelope.json',{'mime':'image/jpeg','base64':base64.b64encode(jpg.read_bytes()).decode(),'review':'PENDING'})

    caps=[]
    for g in v['captions']:
        g=dict(g);g['words']=[dict(w) for w in g['words']]
        if caps and g['start']<caps[-1]['end']:
            caps[-1]['end']=g['start'] # original groups overlap by .15s: preserve word anchors; resolve display interval only.
        if not any(w['hl'] for w in g['words']):
            max(g['words'],key=lambda w:len(w['w']))['hl']=True
        caps.append(g)
    assert shots[-1]['end']==total and all(abs(a['end']-b['start'])<1e-6 for a,b in zip(shots,shots[1:]))
    voice='e202/'+sha(audio)+'.wav';(PUBLIC/'e202').mkdir(exist_ok=True);shutil.copyfile(audio,PUBLIC/voice)
    props=D.anexar_audio_documental({'duracao':total,'shots':shots,'preview':True,'private_review_only':True,'documentary_media_preview':True,'documentary_text_probe':True},voice,caps,PUBLIC,'PALAVRAS_MEDIDAS')
    write(ROOT/'props.json',props)
    write(ROOT/'credits.json',{'publish':False,'credits':credits,'news_sources':[NEWS,EDU,UN],'rights_review':'PENDING'})
    write(ROOT/'edit.json',{'publish':False,'scope':'ASSISTED_EDITORIAL_REVIEW_NOT_PRODUCTION_GATE','duration':total,'voice_sha256':sha(audio),'shots':edit,'limitations':'VOA 2023 archive windows plus dated hospital archive, illustrative stock and sourced explanation. No literal record of 2026 allegation; individual clip provenance, logo use, and visual/audio approval pending.'})
if __name__=='__main__':main()
