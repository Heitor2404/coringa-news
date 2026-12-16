"""E413 — fluxo único e retomável: revisões reais -> mapas -> planejador -> expansões -> MP4 1080x1920.

CPU, sem IA, sem voz, sem publicação, US$ 0. Cada etapa tem cache por conteúdo; refazer só o
que mudou. Pedidos de expansão saem prontos para visual_recovery_jobs, mas NÃO são enviados.
  python -m scripts.e413_consolidar <pasta com revisao.json e originais/> <saida> [--store S] [--sem-render]
"""
import argparse,hashlib,json,os,re,shutil,time
from pathlib import Path

CACHE=Path('stage_atlas/e413-cache')

def ler(p):return json.loads(Path(p).read_text())
def gravar(p,x):
    p=Path(p);p.parent.mkdir(parents=True,exist_ok=True);t=p.with_suffix('.tmp');t.write_text(json.dumps(x,ensure_ascii=False,indent=1,default=str));os.replace(t,p)

def religar(root,destino):
    """Pacote do cofre -> caminhos locais reais; o SHA de cada original continua conferido pelo planejador."""
    root=Path(root).resolve().relative_to(Path.cwd().resolve());t=(root/'revisao.json').read_text()
    for l in sorted(set(re.findall(r'"local_source": *"([^"]+)"',t)),key=len,reverse=True):
        f=root/'originais'/Path(l).name
        if f.is_file():t=t.replace(json.dumps(l),json.dumps(str(f)))
    destino=Path(destino);destino.mkdir(parents=True,exist_ok=True);(destino/'revisao.json').write_text(t)
    for n in ('strict-capacity.json',):
        if (root/n).is_file():shutil.copyfile(root/n,destino/n)
    return json.loads(t)

def mapas(report,*,transporte=None,produtor=None):
    """Mapas já revisados no brief, com reuso pela revisão geográfica exata."""
    from scripts import entregas_integral_e405 as E
    from src.v4.formatos import ponte_mapa_atlas as B
    if not report['case'].get('atlas_reviews'):return {},[]
    def com_cache(n,m,root,op):
        chave=hashlib.sha256(json.dumps([m,n['mostrar'],n['fatos'],'e413-v1'],sort_keys=True,ensure_ascii=False).encode()).hexdigest()[:24];d=CACHE/chave
        base={'necessidade_id':n['id'],'fatos':n['fatos'],'mostrar':n['mostrar'],'origem':'CURADORIA_GEOGRAFICA_VERIFICADA','local_source':str(d/'mapa.mp4'),'atlas_proof':str(d/'comprovante_atlas.json')}
        if (d/'mapa.mp4').is_file() and (d/'comprovante_atlas.json').is_file():
            r={**base,'expected_sha256':B.sha256(d/'mapa.mp4')}
            if not B.validar_comprovante(r):print('E413 MAPA REUTILIZADO',n['id'],flush=True);return r
        if produtor is None and transporte is None:raise ValueError('E413-MAPA-SEM-REDE')
        r=(produtor or (lambda a,b,c,o:E.map_render(a,b,c,transporte())))(n,m,root,op);d.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(r['local_source'],d/'mapa.mp4');shutil.copyfile(r['atlas_proof'],d/'comprovante_atlas.json')
        r={**base,'expected_sha256':B.sha256(d/'mapa.mp4')};e=B.validar_comprovante(r)
        if e:raise ValueError('E413-MAPA-COMPROVANTE '+str(e)[:150])
        return r
    op={'publish':False,'case_id':report['case']['id'],'authorization':{'mode':'private_validation'}}
    ent,audit=E.prepare(report,op,Path('.'),map_producer=com_cache,fetch=None)
    return ent['atlas'],audit['atlas']

def executar(root,out,*,store=None,rede=False,render=True):
    from scripts import e412_integration as I
    from src.v4.formatos.expansao_e413 import Indice
    out=Path(out);out.mkdir(parents=True,exist_ok=True);t0=time.time();tempos={};report=religar(root,out/'review')
    transporte=None
    if rede:
        from src.v4.aquisicao_documental import Transporte
        transporte=lambda:Transporte(max_bytes=128_000_000,max_http=180,max_wait=30,max_elapsed=480)
    atlas,audit=mapas(report,transporte=transporte);tempos['mapas_s']=round(time.time()-t0,1);t=time.time()
    estado=I.compile_render(out/'review',out,atlas=atlas,indice=Indice(store) if store else None,limite_parcial=2700,render=render);tempos['plano_e_render_s']=round(time.time()-t,1)
    gate=ler(out/'strict-gate.json')
    pedidos={f"{report['case']['id'][:24]}-{p['need']}".replace('_','-'):p for p in gate.get('pedidos_expansao',[])}
    gravar(out/'pedido-expansao.json',pedidos)
    estado={**estado,'caso':report['case']['id'],'capacidade_s':gate['capacidade_s'],'lacunas':[(x['id'],x['motivo']) for x in gate['lacunas']],'mapas':audit,'pedidos_expansao':len(pedidos),
            'tempos':tempos,'publish':False,'cost_usd':0}
    gravar(out/'consolidado.json',estado);print('E413',json.dumps(estado,ensure_ascii=False,default=str),flush=True);return estado

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('root');p.add_argument('out');p.add_argument('--store');p.add_argument('--rede',action='store_true');p.add_argument('--sem-render',action='store_true')
    a=p.parse_args();executar(a.root,a.out,store=a.store,rede=a.rede,render=not a.sem_render)
