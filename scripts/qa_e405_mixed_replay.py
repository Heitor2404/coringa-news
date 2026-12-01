"""Restore the authenticated mixed E326 film as a PRIVATE integration regression.
No new voice, provider calls, source research, event substitution or approval.
The current compositor and generic motion solver are used, not old pixels.
"""
import copy,json,re,shutil,wave
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from scripts import evidencias_estaticas_e321 as S
from scripts.qa_e403_atlas_coverage import restore_map
from scripts.audio_integral_e405 import master
from src.v4.formatos import filme_editorial as F,aderencia_motor_e405 as A,ponte_mapa_atlas as M,legenda_sync as LS,diretor_visual_e202 as D
from src.v4.formatos.motion_intake_e3888 import integrar
from src.v4.formatos.motion_postvoice_e3889 import preparar_alternativa,identidade_alternativa,contexto_de_revelacao,confirmar_marco_alternativo
from src.v4.formatos.stage_bytes_e405 import digest,preservar
ROOT=Path('qa_e405_mixed')
PUBLIC=Path('motor4/remotion/public')
TAG='review-e326-45870900796-1'
TAGS={TAG,'review-e287-45685353176-1','review-e300-45737009519-1','review-e320-45860199613-1','review-e323-45864804065-1'}
def read(p):return json.loads(Path(p).read_text())
def write(n,v):(ROOT/n).write_text(json.dumps(v,ensure_ascii=False,indent=2),encoding='utf8')
def restore():
    ROOT.mkdir(exist_ok=False)
    meta=S.api('')
    assert meta.get('private') is True and meta.get('id')==1454059520
    rel=S.releases_exatas(TAGS,familias=(287,300,320,323,326))
    old=ROOT/'historico'
    for name,h,limit in [('plano.json','2ac09fb444abc262e4d01fab49354037d0be4f09015553af70658fe5140edc63',100000),('narracao.json','19ed0d467b16de361c2c9e378ac162729f8ff79fad9fdc3ac1c51fa46b766a0d',100000),('narracao48k.wav','d7a6e9e05a8b16904a76f874c38b908a1b5955353943f127e1b29ae767818ad6',20000000),('sincronia-medida.json','5ebd081bd2efa984d13494b3cb89410cfbff954821bdf64f39bf72e8dd5a3ffa',100000)]:
        S.download_asset_exato(rel[TAG],name,old,limit,expected=h)
    plan=read(old/'plano.json');narr=read(old/'narracao.json');voice=old/'narracao48k.wav'
    assert plan['publicar'] is False and narr['publish'] is False and narr['voice_sha256']==digest(voice)
    assert read(old/'sincronia-medida.json')['ok'] and LS.conferir(old/'narracao.json',voice,maximo=3)['ok']
    assert 60<=plan['duracao']<=180 and len(plan['shots'])==24
    assert [sum(s['type']==k for s in plan['shots']) for k in ('video','photo','atlas_map')]==[20,3,1]
    maps=[s for s in plan['shots'] if s['type']=='atlas_map'];assert len(maps)==1
    # Same neutral geographic location, not footage of another eruption.
    old_mid=maps[0]['asset'];assert maps[0]['end']-maps[0]['start']==5.5
    atlas=read('benchmarks/e403/kilauea-atlas.json')['cases'][0]
    clip,proof=restore_map(atlas,Path('stage_atlas/e405-mixed'))
    plan=M.inserir_no_filme(plan,maps[0]['id'],clip,proof);del plan['media'][old_mid]
    stage=Path('stage_documental/e405-mixed');jobs=[]
    for mid,m in plan['media'].items():
        if m.get('atlas_proof'):continue
        h=m['expected_sha256'];name=Path(m['local_source']).name
        assert re.fullmatch(h+r'\.(mp4|jpg|png|webp)',name)
        matches=[(tag,a) for tag in sorted(TAGS-{TAG}) for a in rel[tag]['assets'] if a['name']==name and a['digest']=='sha256:'+h]
        assert matches,'MISSING_AUTHENTICATED_ORIGINAL '+mid
        tag,a=matches[0];jobs.append((mid,h,name,tag,a['size']))
    assert sum(j[-1] for j in jobs)<=1_500_000_000
    def download(j):
        mid,h,name,tag,size=j
        p=S.download_asset_exato(rel[tag],name,stage,250_000_000,expected=h)
        return mid,str(p),{'id':mid,'sha256':h,'bytes':size,'tag':tag}
    with ThreadPoolExecutor(max_workers=3) as pool:results=list(pool.map(download,jobs))
    for mid,path,_ in results:plan['media'][mid]['local_source']=path
    write('restauracao.json',{'publish':False,'originals':[r[2] for r in results],'voice_sha256':digest(voice),'origin_http':0,'new_ai':0,'new_tts':0,'map_scope':'same geographic location, not a 2025 event'})
    plan['documentary_identity']=A.IDENTITY
    # Explicit private alternative to old zoom-in: preserve the entire exact USGS
    # map as contextual evidence before the reviewed quantitative animation.
    shot=next(s for s in plan['shots'] if s['id']=='c6-0')
    context,old_reveal=contexto_de_revelacao(shot,plan['media'][shot['asset']])
    plan['shots']=[context if x['id']==shot['id'] else x for x in plan['shots']]
    shot=context
    write('chart-replan.json',{'publish':False,'previous_reveal':old_reveal,'scope':'retain full source, present verified area as a separate native chart; not a new factual claim'})
    policy=A.validar_plano(plan);write('aderencia-plano.json',policy);assert policy['ok']
    write('plano.json',plan)
    prep=F.preparar(plan,ROOT/'documental',PUBLIC)
    props=read(prep['props']);props['documentary_text_probe']=True
    identity=read(ROOT/'documental'/'identidade-documental.json')
    audio=ROOT/'narracao-master.wav';master(voice,audio,ROOT/'audio-master.json')
    words,align=LS.alinhar_documental(narr['words'],audio,maximo=3)
    write('realinhamento.json',align);assert align['final']['ok']
    with wave.open(str(audio),'rb') as f:duration=f.getnframes()/f.getframerate()
    assert abs(duration-props['duracao'])<.1
    words=LS.destacar_atlas(words,{'titulo':plan['titulo'],'narracao':{'fatos':[]}},maximo=3)
    h=digest(audio);target=PUBLIC/'e202'/(h+'.wav');target.parent.mkdir(exist_ok=True,parents=True);preservar(target,h,source=audio)
    write('narracao.json',{'publish':False,'audio_sha256':h,'duration_s':duration,'words':words})
    sync=LS.conferir(ROOT/'narracao.json',audio,maximo=3);write('sincronia-medida.json',sync);assert sync['ok']
    groups=[]
    for g in LS.grupos(words,maximo=3):
        ws=words[g['i0']:g['i0']+g['n']];a=max(0,g['ini'],groups[-1]['end'] if groups else 0);b=min(duration,props['duracao'],g['fim'])
        if b>a:groups.append({'start':a,'end':b,'words':[{'w':w['w'],'hl':w['hl']} for w in ws]})
    props=D.anexar_audio_documental(props,'e202/'+h+'.wav',groups,PUBLIC,'PALAVRAS_MEDIDAS')
    write('canonical-context-props.json',props);write('canonical-context-identity.json',identity)
    m=plan['media'][shot['asset']];url=m['page'];h=m['expected_sha256'];sid=shot['id']
    fact={'id':'area-total','fonte':url,'quantitative_review':{'schema':'coringa.fact.quantity.review.private.v1','publish':False,'reviewed':True,
        'fact_id':'area-total','relevance':'central','source_url':url,'source_sha256':h,'source_date':'2018-08',
        'statement':'USGS map: total flow area 35.5 square kilometers, includes lava delta.','review_id':old_reveal['review_ref'],
        'anchor_phrase':['TRINTA','E','CINCO'],'anchor_word_index':0,
        'measurement':{'kind':'measurement','title':'ÁREA COBERTA PELA LAVA','scope':'Maio–agosto de 2018 · inclui o delta de lava','unit':'km²','qualifier':'approx','values':[{'label':'Área total coberta','value':35.5}]}}}
    need={'id':sid,'fatos':['area-total'],'necessidade':'explicacao_quantitativa','papel_visual':'quantificacao','exigir_evidencia_direta':False,'evidencia_visual':'estatica','mostrar':'Explicar magnitude da área total documentada'}
    case={'motion_private_alternatives':True,'fatos':[fact],'necessidades':[need]}
    plan['necessidades_direcao']=[need.copy()];plan=integrar(case,plan)
    alt,report=preparar_alternativa(case,plan,props,words,sync,PUBLIC);write('motion-postvoice.json',report)
    assert alt is not None and report['alternative_scenes']==[sid],report
    write('motion-milestone.json',confirmar_marco_alternativo(shot,old_reveal,alt,report))
    write('identidade-documental.json',identidade_alternativa(props,alt,identity,report))
    write('props.json',alt);write('plano.json',plan)
    print('E405 MIXED READY',alt['duracao'],len(alt['shots']),flush=True)
if __name__=='__main__':restore()
