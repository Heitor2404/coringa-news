"""Ensaio curto do E451 no runner: velocidade e qualidade do redator local e a gramática canônica no servidor real.
python -m scripts.e451_ensaio <estagio restaurado com roteiro-e444.json> <assunto>"""
import json,os,sys,time
from pathlib import Path
def main(raiz,comando):
    from scripts.e426_modelo_local import Local,Texto,identidade
    from scripts.e444_documentario import garantir_ingles
    from src.v4.aquisicao_documental import Transporte
    from src.v4.autonomia_e411 import pesquisa as PQ
    from src.v4 import redacao_e451 as RD,revisor_canonico_e451 as RC
    out=Path('out');raiz=Path(raiz);j=json.loads((raiz/'roteiro-e444.json').read_text());inv=j['inventario'][:90]
    a=PQ.interpretar(comando);w=PQ.Wikipedia(Transporte(max_http=60,max_bytes=40_000_000,max_wait=30,max_elapsed=400).get)
    res=garantir_ingles(PQ.resolver(a,w),a,w);ps=PQ.passagens(res)
    from scripts.e444_documentario import passagens_curtas
    pc=passagens_curtas(ps,inv,res['assunto_en'],15000);cache={};r={'passagens':len(pc),'car':sum(len(p['texto']) for p in pc)};t=time.monotonic()
    with Texto(os.environ['TEXTO'],out/'texto.log',ctx=40960,timeout=3000) as l:
        r['carga_s']=round(time.monotonic()-t);rd=RD.Redator(lambda p,s,m:l([],p,s,max_tokens=m),'qwen3.6-35b-a3b-q2',cache)
        for nome,f in (('consultas',lambda:rd.consultas(res,pc)),('ganchos',lambda:rd.ganchos(res,pc,inv)),('frases',lambda:rd.frases(res,pc,inv,20))):
            t=time.monotonic()
            try:r[nome]=f()
            except Exception as e:r[nome]=type(e).__name__+':'+str(e)[:300]
            r[nome+'_s']=round(time.monotonic()-t);print('E451-ENSAIO',nome,r[nome+'_s'],json.dumps(r[nome],ensure_ascii=False)[:3500],flush=True)
        r['tempos']=l.tempos;r['log']=rd.log
    (out/'ensaio.json').write_text(json.dumps(r,ensure_ascii=False,indent=1))
    from scripts.e426_homologar import quadros_de
    from src.v4.formatos import fila_evidencia_e415 as FE
    from scripts.e412_local_lab import inspect
    rep=json.loads((raiz/'estagio/revisao.json').read_text());tri={n['id']:n for n in rep['triagem']};fe=[];cj={}
    with Local(os.environ['VLM'],out/'vlm.log',ctx=16384,timeout=1500) as l:
        for q in rep['cobertura']:
            for z in q.get('rodadas') or []:
                for c in z['pesquisa']['candidatos']:
                    f=raiz/'estagio/originais'/Path(str(c.get('local_source'))).name
                    if len(fe)>=4 or not f.is_file() or q['necessidade_id'] not in tri:continue
                    c={**c,'local_source':str(f)};t=time.monotonic()
                    try:
                        x=inspect(tri[q['necessidade_id']],{k:v for k,v in c.items() if k!='juizos_locais'},None,lambda p,i:RC.pedir(l,'4B',cj,p,list(i)));fe.append([c['titulo'],x['decisao'].get('estado'),x['decisao'].get('grau_evidencia'),x['decisao'].get('motivo'),x['revisao']['resposta'].get('regiao_contextual')])
                    except Exception as e:fe.append([c['titulo'],type(e).__name__+':'+str(e)[:300]])
                    print('E451-FOTO',round(time.monotonic()-t),fe[-1],flush=True)
        esq=['REGRAS POR JANELA: evidencia_direta sujeito_visivel Correspondencia_acao. Descreva os quadros.']
        t=time.monotonic()
        from PIL import Image
        import io
        fs=[p for p in sorted((raiz/'estagio/originais').iterdir()) if p.suffix=='.jpg'][:3];im=[]
        for p in fs:
            b=io.BytesIO();x=Image.open(p).convert('RGB');x.thumbnail((640,640));x.save(b,'JPEG');im.append(b.getvalue())
        try:print('E451-JANELA',round(time.monotonic()-t),json.dumps(RC.pedir(l,'4B',cj,esq[0],im),ensure_ascii=False)[:900],flush=True)
        except Exception as e:print('E451-JANELA-FALHA',type(e).__name__,str(e)[:500],flush=True)
if __name__=='__main__':main(*sys.argv[1:3])
