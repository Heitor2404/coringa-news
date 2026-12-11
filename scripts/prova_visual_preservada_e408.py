"""E408: diagnostic stills of an authenticated prior cut, then canonical offline replan.
No new media, voice, provider vision, film, delivery or publication.
The old cut is a diagnostic control, not an admitted E408 plan.
"""
import json,os,shutil,subprocess,sys,time,zipfile
from pathlib import Path
from scripts import ensaio_pos_voz_e407 as E

ROOT=E.ROOT
OUT=ROOT/'stage_documental/e408-proof'
CASE='tibete_avioes'
RUN=48637421190
COMMIT='33a6ceeb21a3'
REF='refs/heads/chatgpt-e408-visual-integrado-20261211'

def write(p,x):p.write_text(json.dumps(x,ensure_ascii=False,indent=2))
def read(p):return json.loads(p.read_text())
def restore():
    from scripts.qa_recuperar_cofre_e405 import LeituraExata,C
    if os.environ.get('GITHUB_REF')!=REF:raise ValueError('E408-PROOF-REF')
    meta=LeituraExata().get('/repos/'+C.REPO)
    if meta.get('private') is not True or meta.get('id')!=1454059520:raise ValueError('COFRE_PRIVADO_NAO_CONFIRMADO')
    imut,stat=E.restaurar_imutavel(CASE,RUN,COMMIT)
    OUT.mkdir(parents=True,exist_ok=True)
    write(OUT/'restore.json',stat)
    print('E408 authenticated restoration completed',flush=True)

def offline_env():
    # Only non-secret execution settings. Do not expose a vault credential to renderer.
    keep=('PATH','HOME','LANG','LC_ALL','TMPDIR','SYSTEMROOT','GITHUB_REF','REMOTION_CHROME','CORINGA_CHROME','REMOTION_DISABLE_TELEMETRY')
    e={k:os.environ[k] for k in keep if k in os.environ}
    e.update(PYTHONPATH=str(ROOT),HTTP_PROXY='http://127.0.0.1:9',HTTPS_PROXY='http://127.0.0.1:9',
             http_proxy='http://127.0.0.1:9',https_proxy='http://127.0.0.1:9',NO_PROXY='localhost,127.0.0.1',
             no_proxy='localhost,127.0.0.1',HF_HUB_OFFLINE='1',CORINGA_E405_CANONICAL='1',
             CORINGA_SEM_COTA_DOCUMENTAL='1',CORINGA_E406_SEM_NOVA_VOZ='1',CORINGA_CI_OFFLINE='1',
             CAIXA_TETO_USD='0',USAR_CLAUDE='0')
    return e

def capture(stage,label):
    from PIL import Image,ImageDraw
    dst=OUT/label;dst.mkdir(exist_ok=True)
    names=('e408-preview-index.json','e408-semantic-schedule.json','e408-preflight-visual.json','text-probe.json',
           'integral.json','plano-adaptativo-e405.json','lacunas-recuperacao-e405.json','voz-reaproveitamento-e406.json',
           'sincronia-medida.json','props.json','identidade-documental.json','plano.json')
    for n in names:
        if (stage/n).is_file():shutil.copyfile(stage/n,dst/n)
    folder=stage/'e408-frames'
    if folder.is_dir():
        shutil.copytree(folder,dst/'frames',dirs_exist_ok=True)
        idx=read(stage/'e408-preview-index.json') if (stage/'e408-preview-index.json').is_file() else []
        groups={}
        for r in idx:groups.setdefault(r['shot'],[]).append(r)
        selected=[v[len(v)//2] for v in groups.values()]
        if selected:
            w,h=216,384;cols=5;sheet=Image.new('RGB',(cols*w,((len(selected)+cols-1)//cols)*(h+24)),(22,22,22));d=ImageDraw.Draw(sheet)
            for i,r in enumerate(selected):
                with Image.open(stage/r['file']) as im:
                    x=(i%cols)*w;y=(i//cols)*(h+24)
                    sheet.paste(im.convert('RGB').resize((w,h)),(x,y))
                    d.text((x+5,y+h+4),r['shot'],fill='white')
            sheet.save(dst/'contact.jpg',quality=88)
    r=read(dst/'e408-preflight-visual.json') if (dst/'e408-preflight-visual.json').is_file() else {}
    return {'geometry_ok':r.get('ok'),'scenes':r.get('scenes',[]),'frames':len(list((dst/'frames').glob('*.jpg')))}

def stills(stage,label,env):
    if not all((stage/n).is_file() for n in ('props.json','identidade-documental.json','plano.json','integral.json')):
        return {'status':'NO_PROPS'}
    p=read(stage/'props.json')
    if p.get('preview') is not True or p.get('private_review_only') is not True or p.get('documentary_text_probe') is not True:
        raise ValueError('E408-PROOF-PROPS')
    g=read(stage/'integral.json');g.update(pronto_para_render_privado=False,publicar=False);write(stage/'integral.json',g)
    for n in ('e408-preview-index.json','e408-semantic-schedule.json','e408-preflight-visual.json','text-probe.json'):
        (stage/n).unlink(missing_ok=True)
    shutil.rmtree(stage/'e408-frames',ignore_errors=True)
    e={**env,'CORINGA_E408_PREFLIGHT':'1','CORINGA_E408_PREFLIGHT_ONLY':'1'}
    r=subprocess.run(['node','scripts/qa_clean_compositor_e4022.mjs',str(stage),'e408-no-film.mp4','0.5'],
                     cwd=ROOT/'motor4',env=e,capture_output=True,text=True,timeout=1500)
    if (stage/'e408-no-film.mp4').exists():raise ValueError('E408-PROOF-UNEXPECTED-FILM')
    result=capture(stage,label)
    # Only the code and a fixed status in public logs; detailed diagnostics private.
    (OUT/label/'renderer-diagnostic.txt').write_text((r.stdout+'\n'+r.stderr)[-16000:])
    return {'status':'GEOMETRY_PASS' if r.returncode==0 and result['geometry_ok'] is True else 'GEOMETRY_BLOCKED',
            'exit':r.returncode,**result}

def prove():
    if os.environ.get('GITHUB_REF')!=REF:raise ValueError('E408-PROOF-REF')
    OUT.mkdir(parents=True,exist_ok=True)
    imut=ROOT/'stage_documental'/f'restaurado-{RUN}'
    m=read(imut/'.manifesto-ensaio.json')
    if (m.get('run_id'),m.get('commit'),m.get('case'))!=(RUN,COMMIT,CASE):raise ValueError('E408-PROOF-SOURCE')
    if any(not (imut/k).is_file() or E.sha(imut/k)!=h for k,h in m['arquivos'].items()):raise ValueError('E408-PROOF-HASH')
    env=offline_env()
    summary={'schema':'coringa.e408.preserved_stills.v1','publish':False,'authorizes_film':False,'source_run':RUN,
             'source_commit':COMMIT,'semantic_approval':False,'human_approval':'PENDING'}
    try:
        stage=E.preparar_trabalho(imut)
        summary['old_cut_current_renderer']=stills(stage,'old-cut',env)
        # Restore fresh work copy for the new canonical rules; don't inherit old verdicts.
        stage=E.preparar_trabalho(imut)
        for _,name,_ in E.ETAPAS:
            if name!='integral.json':(stage/name).unlink(missing_ok=True)
        dm=stage/'voz-preservada'/'duracoes-medidas-e407.json'
        if dm.is_file():env['CORINGA_E407_DURACOES_MEDIDAS']=str(dm)
        r=subprocess.run([sys.executable,'-m','scripts.qa_documentario_integral_e254',str(stage),'--ensaio-pos-voz'],
                         cwd=ROOT,env=env,capture_output=True,text=True,timeout=900)
        diag=OUT/'replan';diag.mkdir(exist_ok=True)
        (diag/'planner-diagnostic.txt').write_text((r.stdout+'\n'+r.stderr)[-16000:])
        g=read(stage/'integral.json') if (stage/'integral.json').is_file() else {}
        capture(stage,'replan')
        summary['canonical_replan']={'exit':r.returncode,'reason':g.get('motivo'),'props_generated':(stage/'props.json').is_file(),
                                    'measured_words':g.get('medicao')=='PALAVRAS_MEDIDAS','conditional':g.get('condicional'),
                                    'capacity_s':g.get('capacidade_s')}
        if r.returncode==0 and (stage/'props.json').is_file() and g.get('ensaio_pos_voz') is True and g.get('condicional') is False and g.get('medicao')=='PALAVRAS_MEDIDAS':
            summary['new_cut']=stills(stage,'replan',env)
        else:summary['new_cut']={'status':'NOT_ELIGIBLE'}
    except Exception as exc:
        summary['error']=type(exc).__name__
        raise
    finally:
        write(OUT/'proof-summary.json',summary)
        # All detailed stills and reports stay in the established private vault.
        with zipfile.ZipFile(OUT/'e408-private-stills.zip','w',compression=zipfile.ZIP_DEFLATED) as z:
            for p in OUT.rglob('*'):
                if p.is_file() and p.suffix!='.zip':z.write(p,p.relative_to(OUT))
        compact={k:{'status':v.get('status'),'frames':v.get('frames'),
                    'blocked_scenes':sum(bool(x.get('failures')) for x in v.get('scenes',[]))}
                 for k,v in summary.items() if isinstance(v,dict)}
        print('E408 proof summary: '+json.dumps(compact),flush=True)
if __name__=='__main__':
    if sys.argv[1:]==['restore']:restore()
    elif sys.argv[1:]==['prove']:prove()
    else:raise SystemExit(2)
