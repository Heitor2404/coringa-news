"""python -m scripts.e426_homologar quadros <pauta> <saida> | rodar <gabarito> <modelo> <parte> <partes> <saida> | medir <saida...>
O gabarito (benchmarks/e426/gabarito.json) guarda só rótulo, texto e SHA; os quadros saem dos originais do cofre."""
import json,sys,time
from pathlib import Path
from src.v4.revisor_local_e426 import Revisor
def indice(*raizes):
    """{sha: arquivo}; original partido em .parte-NNN é remontado uma vez."""
    import hashlib,re
    out={};partes={}
    for r in raizes:
        for f in Path(r).rglob('*'):
            m=re.match(r'([0-9a-f]{64})(\.[a-z0-9]+)?(?:\.parte-(\d+))?$',f.name)
            if not m or not f.is_file():continue
            if m[3]:partes.setdefault((f.parent,m[1],m[2]),[]).append(f)
            else:out.setdefault(m[1],f)
    for (d,h,e),fs in partes.items():
        if h in out:continue
        b=b''.join(x.read_bytes() for x in sorted(fs))
        if hashlib.sha256(b).hexdigest()==h:
            t=Path('/tmp/e426-partes');t.mkdir(exist_ok=True);(t/(h+(e or ''))).write_bytes(b);out[h]=t/(h+(e or ''))
    return out
def quadros_de(arquivo,tipo,inicio,span=3.8):
    import cv2,subprocess,tempfile
    r=[]
    if tipo=='foto':ims=[cv2.imread(str(arquivo))]
    else:
        ims=[]
        for a in(.03,.5,.92):
            o=Path(tempfile.mkdtemp())/'q.png';subprocess.run(['ffmpeg','-v','error','-y','-ss',str(inicio+a*span),'-i',str(arquivo),'-frames:v','1',str(o)],check=False)
            if o.is_file():ims.append(cv2.imread(str(o)))
    ims=[i for i in ims if i is not None]
    for m in ims:
        k=min(1,(896 if len(ims)==1 else 640)/max(m.shape));m=cv2.resize(m,None,fx=k,fy=k,interpolation=cv2.INTER_AREA);r.append(cv2.imencode('.jpg',m,[cv2.IMWRITE_JPEG_QUALITY,90])[1].tobytes())
    return r
def quadros(pauta,out):
    out=Path(out);out.mkdir(parents=True,exist_ok=True)
    if pauta=='hidro':
        from scripts.qa_recuperar_cofre_e405 import LeituraExata
        from scripts.replay_planejamento_e406 import restaurar
        restaurar(LeituraExata(),{'schema':'coringa.e406.replay.v1','id':'E426_GABARITO','case':'hidro_reversivel','run_id':48420396631,'commit':'cedf6d623e9b','publish':False})
    ix=indice('entrada','stage_documental') if Path('stage_documental').exists() else indice('entrada');r=[]
    for x in json.loads(Path('benchmarks/e426/gabarito.json').read_text()):
        if x['pauta']!=pauta:continue
        if x['sha256'] not in ix:print('E426-SEM-ORIGINAL',x['id'],flush=True);continue
        x['quadros']=[]
        for k,b in enumerate(quadros_de(ix[x['sha256']],x['tipo'],x.get('inicio_s') or 0)):(out/f"{x['id']:03d}_{k}.jpg").write_bytes(b);x['quadros'].append(f"{x['id']:03d}_{k}.jpg")
        if x['quadros']:r.append(x)
    (out/'gabarito.json').write_text(json.dumps(r,ensure_ascii=False));print('E426-GABARITO',pauta,len(r),flush=True)
def rodar(g,m,i,n,out,ids=''):
    from scripts.e426_modelo_local import Local,identidade
    g,out=Path(g),Path(out);out.mkdir(parents=True,exist_ok=True);itens=[x for x in json.loads((g/'gabarito.json').read_text()) if not ids or str(x['id']) in ids.split(',')][int(i)::int(n)];r=[]
    with Local(m,out/'servidor.log') as l:
        rev=Revisor(lambda im,t,s:l(im,t,s),modelo=identidade(m))
        for x in itens:
            t=time.monotonic()
            try:j=rev.julgar([(g/q).read_bytes() for q in x['quadros']],x['need'],x['fala'],x['fonte'])
            except Exception as e:j={'classe':'falha','motivo':type(e).__name__+':'+str(e)[:120]}
            if sys.argv[1]=='simples':
                from src.v4.revisor_local_e426 import texto_fonte
                try:j={**j,**{'simples':rev.simples([(g/q).read_bytes() for q in x['quadros']],x['need'],x['fala'],texto_fonte(x['fonte']))}};print('E426S',x['id'],x['verdade'],j['simples']['aceita'],j['simples']['imagem']['requested_thing_is_what_the_picture_shows'],j['simples']['texto']['relation'],j['simples']['engano']['conflict'],flush=True)
                except Exception as e:print('E426S',x['id'],'falha',e,flush=True)
            r.append({'id':x['id'],'pauta':x['pauta'],'necessidade':x['necessidade'],'verdade':x['verdade'],'s':round(time.monotonic()-t,1),**{k:j.get(k) for k in('classe','motivo','cego','juizo','confere','simples','modelo')}})
            (out/'resultado.json').write_text(json.dumps(r,ensure_ascii=False,indent=1));print('E426',x['id'],x['verdade'],j['classe'],j['motivo'],r[-1]['s'],flush=True)
def medir(rs,aceita=('direta',)):
    ok=[r for r in rs if r['classe']!='falha'];ac=[r for r in ok if r['classe'] in aceita];vp=[r for r in ac if r['verdade']=='sustenta'];p=[r for r in ok if r['verdade']=='sustenta']
    return {'itens':len(rs),'falhas':len(rs)-len(ok),'aceitos':len(ac),'aceitos_errados':len(ac)-len(vp),'precisao':round(len(vp)/len(ac),3) if ac else None,'recuperacao':round(len(vp)/len(p),3) if p else None}
if __name__=='__main__':
    if sys.argv[1]=='quadros':quadros(*sys.argv[2:4])
    elif sys.argv[1] in('rodar','simples'):rodar(*sys.argv[2:8])
    else:
        rs=[r for p in sys.argv[2:] for r in json.loads(Path(p).read_text())];print(json.dumps({'direta':medir(rs),'direta+contexto':medir(rs,('direta','contexto'))}))
