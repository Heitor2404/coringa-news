"""python -m scripts.e426_recuperar <pauta> <entrada|-> <saida> [minutos]
Recupera prova para QUALQUER pauta já roteirizada: revisor local, rotas abertas, licença comercial, R$ 0.
A saída é um estágio completo (revisao.json + originais) que o consolidador e a próxima rodada reutilizam."""
import json,os,shutil,sys,time
from pathlib import Path
ESTAGIOS={'hidro':('hidro_reversivel',48420396631,'cedf6d623e9b'),'tibete':('tibete_avioes',48637421190,'33a6ceeb21a3')}
ASSUNTO={'hidro':'pumped-storage hydroelectricity','tibete':'Tibetan Plateau aviation','aral':'Aral Sea','tonga':'Hunga Tonga eruption 2022','corais':'coral bleaching'}
def ler(p):return json.loads(Path(p).read_text())
def gravar(p,x):p=Path(p);p.parent.mkdir(parents=True,exist_ok=True);p.write_text(json.dumps(x,ensure_ascii=False,default=lambda o:sorted(o) if isinstance(o,set) else str(o)))
def entrada(pauta,raiz,saida):
    """Relatório com caminhos locais; estágio da última rodada vence o checkpoint histórico."""
    from scripts.e426_homologar import indice
    saida=Path(saida);(saida/'originais').mkdir(parents=True,exist_ok=True)
    if raiz!='-' and any(Path(raiz).rglob('revisao.json')):base=sorted(Path(raiz).rglob('revisao.json'),key=lambda p:len(p.parts))[0];ix=indice(raiz)
    else:
        from scripts.qa_recuperar_cofre_e405 import LeituraExata
        from scripts.replay_planejamento_e406 import restaurar
        caso,run,commit=ESTAGIOS[pauta];st,_=restaurar(LeituraExata(),{'schema':'coringa.e406.replay.v1','id':'E426_REC','case':caso,'run_id':run,'commit':commit,'publish':False})
        base=Path(st)/'revisao.json';ix=indice(st)
    r=ler(base);falta=[]
    def f(o):
        if isinstance(o,dict):
            h=(o.get('aquisicao') or {}).get('sha256') if isinstance(o.get('aquisicao'),dict) else None
            if h and o.get('local_source'):
                if h in ix:
                    s=ix[h];ext=Path(str(o['local_source'])).suffix or s.suffix;d=saida/'originais'/(h+ext)
                    if not d.exists():
                        try:os.link(s,d)
                        except OSError:shutil.copyfile(s,d)
                    o['local_source']=str(d)
                else:falta.append(h)
            for v in o.values():f(v)
        elif isinstance(o,list):
            for v in o:f(v)
    f(r.get('cobertura'));print('E426-ENTRADA',pauta,base,'originais',len(ix),'ausentes',len(set(falta)),flush=True);return r
def executar(pauta,raiz,saida,minutos=100):
    from scripts.e426_modelo_local import Local,identidade
    from src.v4 import recuperador_e426 as R,veto_semantico_e426 as V
    from src.v4.revisor_local_e426 import Revisor
    from src.v4.autonomia_e411.aquisicao import Aquisidor
    from src.v4.formatos import emenda_factual_e415 as EM
    t0=time.monotonic();saida=Path(saida);r=entrada(pauta,raiz,saida)
    em=EM.ler(r['case']['id'])
    if em:r,_,rec=EM.aplicar(r,em);gravar(saida/'emenda-e415.json',rec)
    caiu=V.limpar(r);ant=next(iter(sorted(Path(raiz).rglob('juizos-e426.json'))),None) if raiz!='-' else None
    cache=ler(ant) if ant else {};dj=next(iter(sorted(Path(raiz).rglob('diario-e426.json'))),None) if raiz!='-' else None;diario=ler(dj) if dj else []
    nativas={k for n,k in R.de_unidade(r['case']).items() for x in [next((a for a in r['case'].get('atlas_reviews') or [] if a.get('need_id')==n),None)] if x}
    vlm=os.environ['VLM'];cert=Path('benchmarks/e426/homologacao.json');homol=cert.is_file() and ler(cert).get('modelo')==identidade(vlm) and ler(cert).get('aprovado') is True
    print('E426-REVISOR',identidade(vlm),'homologado',homol,'vetos aplicados',len(caiu),'nativas',sorted(nativas),flush=True)
    antes=R.lacunas(r,nativas);aq=Aquisidor(saida,ASSUNTO.get(pauta) or r['case']['editorial_asset_first']['subject_queries'][0],teto_bytes=2_500_000_000)
    with Local(vlm,Path('out')/'servidor.log') as l:
        rev=Revisor(lambda im,t,s:l(im,t,s),modelo=identidade(vlm),cache=cache)
        c=R.Recuperador(r,saida,local=l,revisor=rev,aquisidor=aq,homologado=homol,prazo_s=max(60,minutos*60-(time.monotonic()-t0)),diario=diario)
        try:res=c.rodar(nativas)
        finally:
            gravar(saida/'revisao.json',r);gravar(saida/'juizos-e426.json',cache);gravar(saida/'diario-e426.json',c.log)
        res.update(pauta=pauta,vetadas=caiu,antes=antes,depois=R.lacunas(r,nativas),tempo_s=round(time.monotonic()-t0),modelo_s=round(sum(l.tempos)),chamadas=len(l.tempos),aquisicao=aq.resumo(),homologado=homol)
    usados={(c.get('aquisicao') or {}).get('sha256') for q in r['cobertura'] for z in q.get('rodadas') or [] for c in z['pesquisa']['candidatos']}
    for f in (saida/'originais').iterdir():
        if f.name.split('.')[0] not in usados:f.unlink()      # recusado não ocupa o cofre; o SHA e o motivo ficam no diário
    gravar(saida/'resumo-e426.json',res)
    for n in('resumo-e426.json','diario-e426.json','revisao.json','emenda-e415.json'):
        if (saida/n).is_file():shutil.copyfile(saida/n,Path('out')/n)
    print('E426-RESUMO',json.dumps({k:res[k] for k in('pauta','provados','revisados','tempo_s','modelo_s','chamadas')}),'faltavam',[x['unidade'] for x in antes],'faltam',[x['unidade'] for x in res['depois']],flush=True)
if __name__=='__main__':executar(sys.argv[1],sys.argv[2],sys.argv[3],float(sys.argv[4]) if len(sys.argv)>4 else 100)
