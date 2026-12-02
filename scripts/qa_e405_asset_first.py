"""Private asset-first probe: real source discovery and isolated acquisition.
No candidate may be used as literal footage or earn coverage.
"""
import json,os,sys,hashlib,subprocess
from pathlib import Path
from urllib.parse import urlsplit
from PIL import Image,ImageDraw
from scripts import portao_validacao_privada_e405 as G
from scripts import entregas_integral_e405 as A
from scripts import qa_documentario_geografia_e219 as V
from scripts.reserva_cofre_e404 import Store,run_reserved
from src.v4 import reserva_aquisicao as R
from src.v4.aquisicao_documental import Transporte
from src.v4.acervo_v4 import _candidato_documental
from src.v4.formatos.diretor_visual_e202 import triagem_documental
from src.v3.biblioteca import classificar_licenca
from src import midia
from src.v3 import previa_telegram as TG

# Individually located source leads, NOT topic render templates or reviewed evidence.
HINTS={
 'hidro_reversivel':('n2_2','File:Hydroelectric dam animation.ogv'),
 'respiracao':('n1_3','File:Anatomy of the respiratory system.webm'),
}
def exact(title):
    out=[]
    for raw in midia.candidatos_arquivo('',estrito=True,preferir_vertical=True,titulos=[title]):
        if raw.get('source_title')!=title:continue
        c=_candidato_documental(raw,'commons_video','video')
        if not c or c['direitos']!='DECLARACAO_INDIVIDUAL_PENDENTE_AUDITORIA':continue
        lic=classificar_licenca(c)
        if lic['uso_comercial']!='sim' or lic['licenca'] not in ('CC0','domínio público','CC BY','CC BY-SA') or c.get('restricoes') or 'autor desconhecido' in c['credito'].casefold():continue
        out.append({**c,'revisao_direitos':lic,'natureza_preliminar':'REPRESENTACAO_DECLARADA','literal_identity':False})
    return out

def acquire(c,root,t,*,hosts=frozenset({'upload.wikimedia.org'})):
    # Preserve source exactly. No masking, removal of marks, or rights promotion.
    u=c.get('url_master') or c['url'];p=urlsplit(u)
    if p.scheme!='https' or p.hostname not in hosts or p.username or p.password or p.port not in (None,443):raise ValueError('ANIMATION-HOST')
    suffix=Path(p.path).suffix.lower()
    if suffix not in ('.webm','.ogv','.mp4'):raise ValueError('ANIMATION-FORMAT')
    tmp=root/('original'+suffix)
    receipt=t.get_file(u,hosts,80_000_000,tmp)
    w,h,d=V.probe(tmp)
    if min(w,h)<360 or d<3:raise ValueError('ANIMATION-QUALITY')
    subprocess.run(['ffmpeg','-v','error','-xerror','-i',str(tmp),'-map','0:v:0','-f','null','-'],check=True,timeout=180)
    times=[d*f for f in (.08,.23,.38,.53,.68,.83,.95)]
    frames=[V.frame(tmp,s,width=640) for s in times]
    board=Image.new('RGB',(1080,400*len(frames)+50),'black');draw=ImageDraw.Draw(board)
    draw.text((10,10),'SOURCE REVIEW | '+str(c['source_id'])+' | NOT APPROVED',fill='white')
    for k,im in enumerate(frames):
        im.thumbnail((1040,360));board.paste(im,((1080-im.width)//2,50+400*k))
        draw.text((10,35+400*k),f'{times[k]:.2f}s',fill='white')
    board.save(root/'contact.jpg',quality=88)
    return {'source':c,'receipt':receipt,'width':w,'height':h,'duration_s':d,'sample_times':times,'sha256':hashlib.sha256(tmp.read_bytes()).hexdigest(),'status':'BYTES_VERIFIED_REVIEW_PENDING','original':tmp.name}

def main():
    cid=sys.argv[1];root=Path('qa_asset_first');root.mkdir(exist_ok=True)
    hold=json.loads((G.ROOT/'docs/arquitetura/PORTAO_CONSOLIDACAO_E405.json').read_text());private=hold['private_validation']
    if os.getenv('GITHUB_REF')!='refs/heads/'+G.BRANCH or not (hold['production_hold'] is True and hold['publication_allowed'] is False and private['authorized'] is True and private['paid_api_allowed'] is False and private['spec']==G.SPEC and private['politica_recursos']=='CONTABILIZACAO_SEM_COTA' and cid in G.CASES):raise ValueError('ASSET-FIRST-SCOPE')
    spec=json.loads((G.ROOT/G.SPEC).read_text());case=next(c for c in spec['cases'] if c['id']==cid)
    if spec['publish'] is not False:raise ValueError('ASSET-FIRST-PRIVATE')
    tri=triagem_documental(case['necessidades'],case['fatos'],progressivo=True)
    # Discovery benchmark over explanatory obligations only; not a coverage replay.
    report={'triagem':tri,'cobertura':[{'necessidade_id':n['id'],'estado':'LACUNA_PENDENTE'} for n in tri]}
    result={'case':cid,'publish':False,'editorial_approval':False,'coverage_credit':False,'discovery':[],'acquisitions':[]}
    def save(): (root/'report.json').write_text(json.dumps(result,ensure_ascii=False,indent=2,allow_nan=False))
    result['discovery']=A.animation_leads(report,{},A.commons_animation_search);save()
    candidates=[]
    if cid in HINTS:
        need,title=HINTS[cid]
        try:candidates=[(need,c) for c in exact(title)]
        except Exception as e:result['exact_error']=type(e).__name__+':'+str(e)[:200]
    for row in result['discovery']:
        candidates.extend((row['id'],c) for c in row['candidatos'])
    # One first source per case for visual triage, not a global budget limit.
    # Metadata-only hit is not a semantic selection.
    if not candidates:
        result['status']='NO_VERIFIED_SOURCE_LEAD';save();return
    store=Store.connect(private['cases'][cid]['acquisition'],os.environ['GH_TOKEN']);state,_=store.read()
    if state.get('politica')!='CONTABILIZACAO_SEM_COTA' or R.totals(state)['blocked']:raise ValueError('ASSET-FIRST-BOOK')
    attempt='e405-animation-'+cid.replace('_','-')+'-'+os.environ['GITHUB_RUN_ID']+'-'+os.environ['GITHUB_RUN_ATTEMPT']
    def work(t):
        need,c=candidates[0]
        try:result['acquisitions'].append({'need':need,**acquire(c,root,t)})
        except Exception as e:result['acquisitions'].append({'need':need,'source':c,'status':'ACQUISITION_FAILED','error':type(e).__name__+':'+str(e)[:250]})
        return t.resumo()
    try:result['consumption']=run_reserved(store,attempt,None,work,transport_factory=lambda max_bytes:Transporte(max_http=float('inf'),max_bytes=max_bytes,max_wait=30,max_elapsed=480))
    finally:save()
    if (root/'contact.jpg').is_file():
        chat,_=TG.chat_autorizado()
        reply=TG._api('sendPhoto',{'chat_id':chat,'caption':'E405 | '+cid+' | animação externa: fonte para revisão, não vídeo aprovado'},('photo',root/'contact.jpg'))
        if not isinstance(reply,dict) or not reply.get('message_id'):raise RuntimeError('ASSET-FIRST-TELEGRAM')
        result['telegram']=reply['message_id'];save()
    print('ASSET FIRST',cid,'leads',sum(len(r['candidatos']) for r in result['discovery']),'acquisitions',[(r['need'],r['status']) for r in result['acquisitions']],flush=True)
if __name__=='__main__':main()
