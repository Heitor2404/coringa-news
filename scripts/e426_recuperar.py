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
def executar(pauta,raiz,saida,minutos=100,parte=0,partes=1):
    from src.v4 import veto_semantico_e426 as V
    from src.v4.formatos import emenda_factual_e415 as EM
    t0=time.monotonic();saida=Path(saida);r=entrada(pauta,raiz,saida)
    em=EM.ler(r['case']['id'])
    if em:r,_,rec=EM.aplicar(r,em);gravar(saida/'emenda-e415.json',rec)
    ach=lambda n:next(iter(sorted(Path(raiz).rglob(n))),None) if raiz!='-' else None
    cache=ler(ach('juizos-e426.json')) if ach('juizos-e426.json') else {};diario=ler(ach('diario-e426.json')) if ach('diario-e426.json') else []
    return recuperar(r,saida,ASSUNTO.get(pauta) or r['case']['editorial_asset_first']['subject_queries'][0],max(60,minutos*60-(time.monotonic()-t0)),pauta=pauta,cache=cache,diario=diario,parte=int(parte),partes=int(partes))

def recuperar(r,saida,assunto,prazo_s,*,pauta,cache=None,diario=None,sementes=(),parte=0,partes=1):
    """Motor único: vale para pauta restaurada do cofre e para pauta que acabou de nascer de um comando."""
    from scripts.e426_modelo_local import Local,identidade
    from src.v4 import recuperador_e426 as R,veto_semantico_e426 as V
    from src.v4.revisor_local_e426 import Revisor
    from src.v4.autonomia_e411.aquisicao import Aquisidor
    from src.v4.formatos import fila_evidencia_e415 as FE
    t0=time.monotonic();saida=Path(saida);cache={} if cache is None else cache;caiu=V.limpar(r)
    for n in [*r['triagem'],*r['case']['necessidades']]:
        if n['id'].startswith('e426-') and n['papel_visual']=='contexto':n['papel_visual']='detalhe'      # foto de frase central precisa ser detalhe para contar
    V.opcoes(r)
    at={a.get('need_id') for a in r['case'].get('atlas_reviews') or []};nativas={k for n,k in R.de_unidade(r['case']).items() if n in at}
    vlm=os.environ['VLM'];cert=Path('benchmarks/e426/homologacao.json');homol=cert.is_file() and ler(cert).get('modelo')==identidade(vlm) and ler(cert).get('aprovado') is True
    antes=R.lacunas(r,nativas);so=None if partes==1 else {x['unidade'] for x in antes[parte::partes]};aq=Aquisidor(saida,assunto,teto_bytes=2_500_000_000)
    n=R.semear(aq,[x['c'] for x in FE.acervo(r).values()]+list(sementes))
    print('E426-REVISOR',identidade(vlm),'homologado',homol,'vetos aplicados',len(caiu),'nativas',sorted(nativas),'acervo semeado',n,flush=True)
    ac=Path('benchmarks/e426/acervo')/f'{pauta}.json'
    if ac.is_file():tema=ler(ac)
    else:
        from scripts.e426_sonda import do_tema
        p=r['case']['editorial_asset_first'];tema=do_tema([assunto,*(p.get('subject_queries') or [])[:3],*[q for n in r['triagem'] for q in ((n.get('pesquisa') or {}).get('consultas_en') or [])[:1]][:8]]);gravar(saida/'acervo-tema.json',tema)
    print('E426-ACERVO-TEMA',len(tema['arquivos']),'utilizáveis',sum(R.utilizavel(x) for x in tema['arquivos']),flush=True)
    with Local(vlm,Path('out')/'servidor.log') as l:
        rev=Revisor(lambda im,t,s:l(im,t,s),modelo=identidade(vlm),cache=cache)
        c=R.Recuperador(r,saida,local=l,revisor=rev,aquisidor=aq,homologado=homol,prazo_s=prazo_s,diario=diario,acervo=tema['arquivos'])
        try:
            c.revalidar();res=c.rodar(nativas,so=so)
        finally:
            gravar(saida/'revisao.json',r);gravar(saida/'juizos-e426.json',cache);gravar(saida/'diario-e426.json',c.log)
        res.update(pauta=pauta,vetadas=caiu,antes=antes,depois=R.lacunas(r,nativas),tempo_s=round(time.monotonic()-t0),modelo_s=round(sum(l.tempos)),chamadas=len(l.tempos),aquisicao=aq.resumo(),homologado=homol)
    usados={(c.get('aquisicao') or {}).get('sha256') for q in r['cobertura'] if partes==1 or q['necessidade_id'].startswith('e426-') for z in q.get('rodadas') or [] for c in z['pesquisa']['candidatos']}      # parte paralela só guarda o que achou
    for f in (saida/'originais').iterdir():
        if f.name.split('.')[0] not in usados:f.unlink()      # recusado não ocupa o cofre; o SHA e o motivo ficam no diário
    gravar(saida/'resumo-e426.json',res)
    for n in('resumo-e426.json','diario-e426.json','revisao.json','emenda-e415.json'):
        if (saida/n).is_file():shutil.copyfile(saida/n,Path('out')/n)
    print('E426-RESUMO',json.dumps({k:res[k] for k in('pauta','provados','revisados','tempo_s','modelo_s','chamadas')}),'faltavam',[x['unidade'] for x in antes],'faltam',[x['unidade'] for x in res['depois']],flush=True);return res
def juntar(pauta,raiz,saida,pastas):
    """Base restaurada + partes paralelas -> um estágio só, com todos os originais usados."""
    from src.v4 import recuperador_e426 as R,veto_semantico_e426 as V
    from src.v4.formatos import emenda_factual_e415 as EM
    from scripts.e426_homologar import indice
    saida=Path(saida);r=entrada(pauta,raiz,saida);em=EM.ler(r['case']['id'])
    if em:r,_,rec=EM.aplicar(r,em);gravar(saida/'emenda-e415.json',rec)
    V.limpar(r);qs=[];cache={};diario=[]
    for p in sorted(Path(pastas).iterdir()):
        j=next(iter(sorted(p.rglob('revisao.json'))),None)
        if j:qs.append(ler(j))
        for n,alvo in(('juizos-e426.json',cache),('diario-e426.json',diario)):
            f=next(iter(sorted(p.rglob(n))),None)
            if f:(alvo.update if isinstance(alvo,dict) else alvo.extend)(ler(f))
    r,rec=R.juntar(r,qs);ix=indice(pastas)
    for q in r['cobertura']:
        if q['necessidade_id'].startswith('e426-'):
            for z in q['rodadas']:
                for c in z['pesquisa']['candidatos']:
                    h=c['aquisicao']['sha256'];d=saida/'originais'/(h+Path(c['local_source']).suffix)
                    if not d.exists():shutil.copyfile(ix[h],d)
                    c['local_source']=str(d)
    for n,x in(('revisao.json',r),('juizos-e426.json',cache),('diario-e426.json',diario),('juncao-e426.json',rec)):gravar(saida/n,x)
    print('E426-JUNCAO',pauta,json.dumps(rec,ensure_ascii=False)[:800],'faltam',[x['unidade'] for x in R.lacunas(r)],flush=True);return r
def revalidar_estagio(pauta,estagio):
    """E426: toda prova herdada do estágio passa pelo revisor local homologado (no lugar, sem baixar nada)."""
    from scripts.e426_modelo_local import Local,identidade
    from src.v4 import recuperador_e426 as R
    from src.v4.revisor_local_e426 import Revisor
    e=Path(estagio);r=ler(e/'revisao.json');vlm=os.environ['VLM'];cache=ler(e/'juizos-e426.json') if (e/'juizos-e426.json').is_file() else {}
    cert=Path('benchmarks/e426/homologacao.json');homol=cert.is_file() and ler(cert).get('modelo')==identidade(vlm) and ler(cert).get('aprovado') is True
    t0=time.monotonic()
    with Local(vlm,Path('out')/'servidor.log') as l:
        rev=Revisor(lambda im,t,s:l(im,t,s),modelo=identidade(vlm),cache=cache)
        c=R.Recuperador(r,e,local=l,revisor=rev,aquisidor=None,homologado=homol,prazo_s=0,diario=[],acervo=[])
        caiu=c.revalidar(herdadas=True)
    gravar(e/'revisao.json',r);gravar(e/'juizos-e426.json',cache);res={'pauta':pauta,'caiu':caiu,'notas':c.log,'tempo_s':round(time.monotonic()-t0),'chamadas':len(l.tempos)}
    gravar(e/'revalidacao-e426.json',res);gravar(Path('out')/'revalidacao-e426.json',res);print('E426-REVALIDACAO',json.dumps({k:v for k,v in res.items() if k!='notas'},ensure_ascii=False),flush=True)

if __name__=='__main__':
    if sys.argv[1]=='juntar':juntar(*sys.argv[2:6])
    elif sys.argv[1]=='revalidar':revalidar_estagio(*sys.argv[2:4])
    else:executar(sys.argv[1],sys.argv[2],sys.argv[3],float(sys.argv[4]) if len(sys.argv)>4 else 100,*sys.argv[5:7])
