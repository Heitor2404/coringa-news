"""Procedural, private compositor geometry test. Not a documentary, not voice
alignment proof, not a source review or commercial approval; never deliver.
Production receipt code and FilmeEditorial render the exact same mark path.
"""
import hashlib,json,sys,subprocess,wave
from pathlib import Path
from PIL import Image,ImageDraw
from src.v4.formatos.sinalizacao_e444 import source_receipt

PUBLIC=Path('motor4/remotion/public')
ROOT=Path('stage_documental/e444-signals')
def sha(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def prepare():
    ROOT.mkdir(parents=True,exist_ok=True)
    (PUBLIC/'film_editorial').mkdir(parents=True,exist_ok=True);(PUBLIC/'e202').mkdir(parents=True,exist_ok=True)
    # Deliberately procedural, with NO gold in the underlying source.
    pic=Image.new('RGB',(1080,1920),'#233748');d=ImageDraw.Draw(pic)
    for y in range(0,1920,90):d.line((0,y,1080,y),fill='#334B5A',width=2)
    for x in range(0,1080,90):d.line((x,0,x,1920),fill='#334B5A',width=2)
    d.rounded_rectangle((432,806,550,940),radius=22,fill='#639B9F',outline='#A6D5E2',width=7)
    d.rounded_rectangle((86,1094,151,1248),radius=7,fill='#4E6686')
    src=ROOT/'fixture.jpg';pic.save(src,quality=94)
    h=sha(src);asset='film_editorial/'+h+'.jpg';(PUBLIC/asset).write_bytes(src.read_bytes())
    # A muted timing fixture, clearly NOT measured narration or VoxCPM2.
    voice=ROOT/'silent-fixture.wav'
    with wave.open(str(voice),'wb') as f:
        f.setnchannels(1);f.setsampwidth(2);f.setframerate(24000);f.writeframes(b'\x00\x00'*(24000*12))
    ah=sha(voice);audio='e202/'+ah+'.wav';(PUBLIC/audio).write_bytes(voice.read_bytes())
    p={'duracao':12,'shots':[],'preview':True,'private_review_only':True,
       'documentary_media_preview':True,'documentary_contract_version':'coringa.aderencia.e405.v1',
       'documentary_hide_closed_captions':True,'documentary_caption_origin':'PALAVRAS_MEDIDAS',
       'scene_narration_asset':audio,'documentary_captions':[]}
    for i,kind in enumerate(('circle','dotted_line','tracked_label')):
        start=i*4;target=[.40,.42,.51,.49];need='fixture-'+str(i)
        s={'id':need,'start':start,'end':start+4,'type':'photo','asset':asset,
           'source':'Procedural test fixture','source_display':'Procedural test fixture','evidence':'representative',
           'subject':'Fixture','lead':'Fixture','headline':'Fixture','source_dimensions':[1080,1920],
           'documentary_cinema_style':True,'documentary_taiwan_typography_trial':True,
           'documentary_art_direction':'E407_UNIFIED_PRIVATE',
           'documentary_clean_credit':{'private_only':True,'placement':'POST_DESCRIPTION','credit':'Procedural test fixture','context_label':'Fixture'},
           'documentary_tela_e414':{'schema':'coringa.tela.v1','sha256':h,'dims':[1080,1920],'modo':'COBERTURA',
                                            'camera':[[0,.5,.5,1],[4,.56,.52,1.15]]}}
        review={'schema':'coringa.motion.attached.review.v1','publish':False,'sha256':h,'need_id':need,
                'fact_ids':['TEST_GEOMETRY_ONLY'],'review_ref':'PROCEDURAL_FIXTURE_NOT_REVIEW',
                'source_dimensions':[1080,1920],'target':target,'protected':[target,[.08,.57,.14,.65]],
                'overlay_safe_regions':[[.65,.39,.95,.48]],'label':'alvo'}
        if kind!='circle':
            q={'schema':'coringa.signal.geometry.review.private.v1','kind':kind,'publish':False,
               'review_ref':review['review_ref'],'fact_ids':review['fact_ids'],
               'observation':'Procedural graphic test. No real factual or human approval.'}
            if kind=='dotted_line':q['points']=[[.42,.44],[.48,.44],[.49,.47]]
            else:q.update(label='alvo',label_slot=[.65,.39,.94,.48])
            review['signal_e444']=q
        anchor={'schema':'coringa.motion.anchor.private.v1','publish':False,'at':1.2,'word':'alvo'}
        v=source_receipt(s,review,anchor)
        if not v:raise RuntimeError('FIXTURE_RECEIPT '+kind)
        s['documentary_signals_e444']=v;p['shots'].append(s)
        p['documentary_captions'].append({'start':start+1.1,'end':start+1.6,'words':[{'w':'alvo','s':start+1.2,'e':start+1.5}]})
    (ROOT/'props.json').write_text(json.dumps(p,ensure_ascii=False,indent=2))
    (ROOT/'scope.json').write_text(json.dumps({'fixture_only':True,'publish':False,'factual_approval':False,'human_approval':False,'voice_alignment_proof':False,'deliver':False}))
def pixels(v,t):
    import io
    b=subprocess.check_output(['ffmpeg','-v','error','-ss',str(t),'-i',str(v),'-frames:v','1','-f','image2pipe','-vcodec','png','-'])
    im=Image.open(io.BytesIO(b)).convert('RGB').crop((20,265,520,650))
    # No gold/cyan color in control; count independently for each fixture.
    return sum((r>205 and 145<g<245 and b<130) or (r<155 and g>175 and b>165) for r,g,b in im.getdata())
def finish():
    v=ROOT/'previa.mp4';p=json.loads((ROOT/'props.json').read_text())
    probe=json.loads(subprocess.check_output(['ffprobe','-v','error','-show_streams','-show_format','-of','json',str(v)]))
    streams=probe['streams'];video=next(s for s in streams if s['codec_type']=='video')
    if [video['width'],video['height']]!=[540,960] or abs(float(probe['format']['duration'])-12)>.15:raise RuntimeError('FIXTURE_RENDER_DIMENSIONS')
    rows=[]
    for s in p['shots']:
        a=s['start'];base=pixels(v,a+.30);marked=pixels(v,a+2.0)
        # The tracked label includes one thin yellow leader. Dotted route is
        # shorter than the ellipse; require presence over the exact control.
        rows.append({'kind':s['documentary_signals_e444']['cues'][0]['kind'],'control':base,'marked':marked,'pass':marked>base+8})
    report={'fixture_only':True,'publish':False,'commercial_approval':False,'human_approval':False,
            'voice_alignment_proof':False,'sha256':sha(v),'rendered':True,'rows':rows,'technical_pass':all(x['pass'] for x in rows)}
    (ROOT/'result.json').write_text(json.dumps(report,indent=2))
    if not report['technical_pass']:raise RuntimeError('FIXTURE_SIGNAL_PIXELS '+json.dumps(rows))
if __name__=='__main__':
    {'prepare':prepare,'finish':finish}[sys.argv[1]]()
