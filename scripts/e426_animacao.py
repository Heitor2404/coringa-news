"""Animação profissional EXISTENTE, licenciada, ligada à frase que ela realmente demonstra. Revisor local, R$ 0.
python -m scripts.e426_animacao <pauta> <entrada|-> <saida>
Rota canônica de sempre (animacoes_externas_e406: licença individual, janela, palco, ponte E314); só muda quem olha.
A composição vertical continua com a trilha de arte: aqui se prova o que o trecho mostra, não se ele está bonito."""
import hashlib,json,os,sys
from pathlib import Path
REGRAS={'type':'object','properties':{**{k:{'enum':['PASS','FAIL']} for k in('fact','action','labels','composition','quality','conceptual')},'observation':{'type':'string','minLength':45,'maxLength':260}},'required':['fact','action','labels','composition','quality','conceptual','observation'],'additionalProperties':False}
def inicios(dur,passo=3.,span=6.):
    n=int((dur-span)//passo)+1;return [round(i*passo,3) for i in range(max(1,n))]
def escolher_janela(original,n,u,rev,fonte):
    """Todas as janelas são olhadas; vale a que DEMONSTRA a frase com mais mudança. Nenhuma serve -> recusa."""
    from scripts.animacoes_externas_e406 import source_info,sha
    from scripts.e426_homologar import quadros_de
    from src.v4.revisor_local_e426 import mudanca
    dur,_=source_info(original);op=[];vistas=[]
    for i,t in enumerate(inicios(dur)):
        fr=quadros_de(original,'video',t,6.)
        if len(fr)<3:continue
        j=rev.julgar(fr,{**n,'evidencia_visual':'movimento'},u['text'],fonte);m=mudanca(fr);w={'id':i,'start':int(t*30)/30,'duration':6.,'samples':[{'source_time':round(t+6*f,3),'sha256':hashlib.sha256(b).hexdigest()} for f,b in zip((.03,.5,.92),fr)]}
        vistas.append({**w,'classe':j['classe'],'motivo':j['motivo'],'ve':j['cego']['main_subject'],'mudanca':round(m,3)});print('E426-JANELA',n['id'],t,j['classe'],j['motivo'],round(m,2),j['cego']['main_subject'][:70],flush=True)
        if j['classe']=='direta':op.append((m if m<.6 else .1,w,j))
    Path('out').mkdir(exist_ok=True);(Path('out')/f"janelas-{n['id']}.json").write_text(json.dumps(vistas,ensure_ascii=False))
    if not op:raise ValueError('E407-EXTERNAL-NO-RELEVANT-WINDOW')
    _,w,j=max(op,key=lambda x:x[0])
    return {'publish':False,'original_sha256':sha(original),'source_duration':dur,'need_id':n['id'],'fact':u['text'],'selected':w,'observation':('Juízo local: '+j['cego']['main_subject']+'; '+j['cego']['visible_action']+'; '+j['juizo']['source_says_it_is']).ljust(45,'.'),'reviewed_windows':vistas,'reviewer':j['modelo']}
def executar(pauta,raiz,saida):
    from scripts.e426_recuperar import entrada,gravar
    from scripts.e426_modelo_local import Local,identidade
    from scripts import animacoes_externas_e406 as AX
    from src.v4 import veto_semantico_e426 as V
    from src.v4.formatos import emenda_factual_e415 as EM
    from src.v4.revisor_local_e426 import Revisor
    from src.v4.aquisicao_documental import Transporte
    saida=Path(saida);r=entrada(pauta,raiz,saida);em=EM.ler(r['case']['id'])
    if em:r,_,_=EM.aplicar(r,em)
    V.limpar(r);vlm=os.environ['VLM'];cache={}
    with Local(vlm,Path('out')/'servidor-anim.log') as l:
        rev=Revisor(lambda im,t,s:l(im,t,s),modelo=identidade(vlm),cache=cache);fonte={}
        orig=AX.licensed
        def lic(c):
            ok=orig(c)
            if ok:fonte.update(titulo=c.get('titulo'),descricao=c.get('descricao') or c.get('descricao_integral'))
            return ok
        AX.licensed=lic
        ask=lambda p,im:l(list(im),p+'\nUse focus null.',REGRAS,max_tokens=500)
        t=Transporte(max_bytes=200_000_000,max_http=80,max_wait=40,max_elapsed=1200)
        try:pk,aud=AX.select(r,{},saida,t,ask=ask,janela=lambda o,n,u,a:escolher_janela(o,n,u,rev,fonte),run=int(os.getenv('GITHUB_RUN_ID') or 1))
        finally:AX.licensed=orig;gravar(saida/'juizos-animacao.json',cache)
    gravar(saida/'complementos-e426.json',list(pk.values()));gravar(saida/'auditoria-animacao.json',aud);gravar(Path('out')/'auditoria-animacao.json',{'pacotes':list(pk.values()),'auditoria':aud})
    pol=Path('motor4/remotion/src/formatos/animation-policy.json');(saida/'animation-policy.json').write_text(pol.read_text())
    print('E426-ANIMACAO',json.dumps({'provadas':sorted(pk),'rotas':[(x['id'],[(c.get('status'),c.get('reason')) for c in x['candidates']][:6]) for x in aud['routes']]},ensure_ascii=False)[:3000],flush=True)
if __name__=='__main__':executar(*sys.argv[1:4])
