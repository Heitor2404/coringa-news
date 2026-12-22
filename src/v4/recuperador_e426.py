"""E426 — recuperação universal de prova visual, sem cota paga e sem texto por pauta.

Para cada frase sem prova: (1) um modelo local propõe registros que a câmera ou um satélite PODEM mostrar,
(2) as rotas abertas já existentes buscam, com licença comercial comprovável, (3) a triagem por metadados
escolhe o que vale baixar, (4) o revisor local julga os quadros e (5) a revisão CANÔNICA, com os mesmos
validadores do motor, precisa concordar. Só então a frase ganha uma necessidade nova e a prova entra no
relatório que o planejador já consome. Nada é aprovado por metadado; nada reprovado é repetido.
"""
import copy,hashlib,json,re,time
from pathlib import Path
from src.v4 import veto_semantico_e426 as VETO
OPCOES={'type':'object','properties':{'things':{'type':'array','minItems':1,'maxItems':3,'items':{'type':'object','properties':{
    'thing_pt':{'type':'string','minLength':3,'maxLength':60},'kind':{'enum':['moving_footage','still_photo','satellite_or_data_image']},
    'queries_en':{'type':'array','minItems':2,'maxItems':3,'items':{'type':'string','minLength':4,'maxLength':45}}},'required':['thing_pt','kind','queries_en'],'additionalProperties':False}}},'required':['things'],'additionalProperties':False}
ESCOLHA={'type':'object','properties':{'picks':{'type':'array','maxItems':5,'items':{'type':'object','properties':{'id':{'type':'integer'},'shot':{'type':'integer'}},'required':['id','shot'],'additionalProperties':False}}},'required':['picks'],'additionalProperties':False}
P_OPCOES="""TOPIC: {tema}
SENTENCE (Portuguese) the narrator says: {fala}
PREVIOUS SENTENCE, for pronouns: {antes}
Name 1 to 3 PHYSICAL THINGS that this sentence is about and that a real photo, film or satellite image can show: the place, animal, machine, object, event or plant named in it. Rules:
- thing_pt: the thing only, 1 to 7 Portuguese words, with its proper name when the sentence or topic has one. No scene, no action added, no brand, date, vehicle or person that the sentence does not mention.
- If the sentence is abstract, name the concrete thing it refers to.
- kind: satellite_or_data_image for regions, seas, weather, temperature or change over years; moving_footage only if the sentence describes movement.
- queries_en: 2 or 3 very short English searches (1 to 3 words plus the proper name), as file titles on Wikimedia Commons.
Already tried without success: {falhou}"""
P_ESCOLHA="""SENTENCE (Portuguese): {fala}
TOPIC: {tema}
WANTED SHOTS: {tiros}
FILES FOUND (title | description):
{lista}
Pick up to 5 files whose own title/description says they show one of the wanted shots. Same kind of thing only: reject files about another device, species, place or event, and reject logos, documents and portraits. Return their id and the index of the shot. Return an empty list if none fits."""

def segundos(texto):return len(re.findall(r'\w+',texto))/2.6

def falas(case):
    from src.v4.formatos import asset_first_e405 as AF
    return {k:v['text'] for k,v in AF.units(case).items()}

def de_unidade(case):
    p=case['editorial_asset_first'];return {**(p.get('complement_units') or {}),**(p.get('review_units') or {})}

def provas(report):
    """{unidade: [(segundos, sha, janela)]} do que está aprovado e não vetado."""
    un=de_unidade(report['case']);out={}
    for r in report['cobertura']:
        k=un.get(r['necessidade_id'])
        for q in r.get('rodadas') or []:
            for c in q['pesquisa']['candidatos']:
                if (c.get('decisao') or {}).get('estado')!='PERTINENTE_PRIVADO':continue
                js=[j for j in c.get('janelas') or [] if (j.get('decisao') or {}).get('estado')=='PERTINENTE_PRIVADO']
                for j in js or [None]:out.setdefault(k,[]).append((float((j or {}).get('pacote',{}).get('duracao_s') or 3.8),(c.get('aquisicao') or {}).get('sha256'),(j or {}).get('pacote',{}).get('inicio_s')))
    return out

def lacunas(report,nativas=()):
    """Frases que ainda não têm imagem bastante, núcleo primeiro. Mapa conferido conta como nativo."""
    t=falas(report['case']);p=report['case']['editorial_asset_first'];pv=provas(report);usados=set();out=[]
    for k in t:
        cap=0.
        for s,h,j in pv.get(k,[]):
            if (h,j) in usados:continue
            usados.add((h,j));cap+=s
        if k in nativas:cap+=4.6
        falta=segundos(t[k])-cap
        if falta>.25:out.append({'unidade':k,'fala':t[k],'falta_s':round(falta,1),'sem_prova':cap==0,'nucleo':k in p['core_units'],'movimento':k in p['motion_units']})
    return sorted(out,key=lambda x:(not x['nucleo'],not x['sem_prova'],-x['falta_s']))

def comercial(c):
    """Licença comercial comprovável ANTES do download; indefinida, NC, ND e autor desconhecido ficam de fora."""
    from src.v3.biblioteca import classificar_licenca
    if c.get('fonte') in ('nasa_svs','nasa','nasa_video','usgs_pagina','nps_gallery','noaa_pagina','pexels_video','pixabay_video'):return True   # recibo próprio obrigatório na aquisição
    if c.get('fonte')=='archive_video':return c.get('licenca_url') is None or 'publicdomain' in str(c['licenca_url']) or re.search(r'/licenses/by(-sa)?/',str(c['licenca_url'])) is not None
    if re.search(r'\b(unknown|anonymous|desconhecido)\b',str(c.get('credito') or ''),re.I) and 'domain' not in str(c.get('licenca') or '').lower():return False
    return classificar_licenca({'licenca':c.get('licenca') or '','credito':c.get('credito') or ''})['uso_comercial']=='sim'

def semear(aq,candidatos):
    """Originais já verificados por SHA entram como adquiridos: nunca são baixados de novo."""
    from src.v4.autonomia_e411.pesquisa import termos
    n=0
    for c in candidatos:
        k=c.get('pagina') or c.get('url');a=c.get('aquisicao') or {}
        if not k or not a.get('sha256') or not c.get('local_source') or not Path(c['local_source']).is_file() or not comercial(c):continue
        c={x:y for x,y in c.items() if x not in('revisao','decisao','janelas','selecao_janela','visao_lote','exploracao_temporal','juizos_locais')};aq.somar(c,aq.assunto_en)
        t=set(termos(' '.join(str(c.get(x) or '') for x in('titulo','descricao','descricao_integral','source_title','categories'))));aq.pool[k]['c']=c;aq.pool[k]['termos']|=t
        if not any(x['chave']==k for x in aq.ativos):aq.ativos.append({'chave':k,'candidato':c,'analise':{},'janelas':[],'termos':aq.pool[k]['termos'],'pista':aq.pool[k],'need':None});n+=1
    return n

def utilizavel(x,movimento=False):
    """Arquivo do acervo do tema: licença comercial, tipo que o motor decodifica e pixels para 1080x1920."""
    from src.v3.biblioteca import classificar_licenca
    m=str(x.get('mime') or '');vid='video' in m or 'ogg' in m;w,h=x.get('w') or 0,x.get('h') or 0
    if classificar_licenca({'licenca':x.get('lic') or '','credito':(x.get('autor') or '')+' ('+(x.get('lic') or '')+')'})['uso_comercial']!='sim':return False
    # E451: o tamanho do ORIGINAL não elimina o vídeo (o Commons publica derivadas 1080p); menos de 864 px a aquisição recusa sempre
    if vid:return (x.get('s') or 0)>=3 and min(w,h)>=864
    return not movimento and m in('image/jpeg','image/png','image/webp') and min(w,h)>=900 and max(w,h)/max(1,min(w,h))<=2.3

def resolver_commons(tipo,titulo):
    from src.v4 import acervo_v4 as A
    return A.referencias_video_commons({'necessidade':'registro','evidencia_visual':'movimento','referencias_video_commons':[titulo]}) if tipo=='video' else A.referencias_fotos_commons({'necessidade':'registro','referencias_fotos_commons':[titulo]})

class Recuperador:
    def __init__(self,report,raiz,*,local,revisor,aquisidor,homologado=False,prazo_s=6000,relogio=time.monotonic,diario=None,acervo=(),resolver=None,janelas=None):
        self.r,self.raiz,self.local,self.rev,self.aq=report,Path(raiz),local,revisor,aquisidor
        self.janelas=janelas;self.conta={};self.homologado=homologado;self.fim=relogio()+prazo_s;self.relogio=relogio;self.log=diario if diario is not None else []
        self.acervo=[x for x in acervo if utilizavel(x)];self.resolver=resolver or resolver_commons
        self.tema=report['case'].get('tema') or '';self.vistos={(x['unidade'],x['sha256'],x.get('inicio'),x.get('tiro')) for x in self.log if x.get('sha256')}
        self.usos={h for v in provas(report).values() for _,h,_ in v}
    def nota(self,**k):self.log.append(k);print('E426',json.dumps(k,ensure_ascii=False,default=str)[:420],flush=True)
    def opcoes(self,l,falhou):
        """Primeiro o que a pauta já pedia (com as consultas dela); depois só a COISA citada na frase, sem cena inventada."""
        un=de_unidade(self.r['case']);o=[]
        for n in self.r['triagem']:
            if un.get(n['id'])!=l['unidade'] or n.get('necessidade')!='registro' or n['id'].startswith('e426-'):continue
            m=str(n['mostrar']).split('| Frase factual')[0].strip(' |.');q=[x for x in (n.get('pesquisa') or {}).get('consultas_en') or [] if 3<len(x)<=80]
            if m.startswith('Registro real que demonstre') or not q or m in falhou:continue
            o.append({'shot_pt':m,'kind':'moving_footage' if n.get('evidencia_visual')=='movimento' else 'still_photo','queries_en':q[:3]})
        t=falas(self.r['case']);ks=list(t);i=ks.index(l['unidade']);antes=t[ks[i-1]] if i else '-'
        for x in self.local([],P_OPCOES.format(tema=self.tema,fala=l['fala'],antes=antes,falhou='; '.join(falhou) or 'nothing'),OPCOES,max_tokens=400)['things']:
            m='Mostrar '+x['thing_pt'].strip(' .')
            if m not in falhou and m not in [y['shot_pt'] for y in o]:o.append({'shot_pt':m,'kind':x['kind'],'queries_en':x['queries_en']})
        if l['movimento']:o=sorted(o,key=lambda x:x['kind']!='moving_footage')
        return o[:5]
    def escolher(self,l,tiros,chaves):
        if not chaves:return []
        lista='\n'.join(f"{i}: {str(self.aq.pool[k]['c'].get('titulo'))[:110]} | {re.sub('<[^>]+>',' ',str(self.aq.pool[k]['c'].get('descricao') or ''))[:170]}" for i,k in enumerate(chaves))
        p=self.local([],P_ESCOLHA.format(fala=l['fala'],tema=self.tema,tiros=json.dumps([{'i':i,'shot':t['shot_pt'],'kind':t['kind']} for i,t in enumerate(tiros)],ensure_ascii=False),lista=lista),ESCOLHA,max_tokens=300)['picks']
        out=[]
        for x in p:
            if 0<=x['id']<len(chaves) and 0<=x['shot']<len(tiros) and chaves[x['id']] not in [a for a,_ in out]:out.append((chaves[x['id']],tiros[x['shot']]))
        return out
    def do_acervo(self,l,tiros):
        """Títulos do acervo do tema (qualquer língua) escolhidos pelo sentido, não por palavra igual."""
        from src.v4.autonomia_e411.pesquisa import termos
        alvo={t[:5] for t in termos(' '.join(q for x in tiros for q in x['queries_en']))}
        def nota(x):tt={t[:5] for t in termos(x['t'])};td={t[:5] for t in termos(x.get('desc'))};return 2*len(alvo&tt)+len(alvo&td)
        usados={str((c or {}).get('pagina') or '').rsplit('File:',1)[-1].replace('_',' ') for c in [p['c'] for p in self.aq.pool.values()] if (c or {}).get('pagina') in self.aq.tentados}
        op=sorted((x for x in self.acervo if utilizavel(x,l['movimento']) and x['t'][5:] not in usados),key=lambda x:-nota(x))[:48]
        if not op:return []
        lista='\n'.join(f"{i}: {x['t'][5:][:95]} | {str(x.get('desc') or '')[:120]}" for i,x in enumerate(op));out=[]
        for p in self.local([],P_ESCOLHA.format(fala=l['fala'],tema=self.tema,tiros=json.dumps([{'i':i,'shot':t['shot_pt'],'kind':t['kind']} for i,t in enumerate(tiros)],ensure_ascii=False),lista=lista),ESCOLHA,max_tokens=300)['picks']:
            if not(0<=p['id']<len(op) and 0<=p['shot']<len(tiros)):continue
            x=op[p['id']];vid=not str(x['mime']).startswith('image')
            try:cs=self.resolver('video' if vid else 'foto',x['t'])
            except Exception as e:self.nota(etapa='AQUISICAO',unidade=l['unidade'],titulo=x['t'],motivo='RESOLVER '+type(e).__name__+' '+str(e)[:80]);continue
            for c in cs[:1]:
                k=c.get('pagina') or c.get('url')
                if not comercial(c) or k in [a for a,_ in out]:continue
                self.aq.somar(c,self.aq.assunto_en);out.append((k,tiros[p['shot']]))
        return out
    def necessidade(self,l,tiro,n):
        k=l['unidade'];mov=tiro['kind']=='moving_footage' or l['movimento']
        same=next((x for x in self.r['triagem'] if x['fatos']==[k.split(':')[0]] and x.get('sujeito')),{})
        i='e426-'+k.replace(':','-')+'-'+hashlib.sha256((tiro['shot_pt']+str(n)).encode()).hexdigest()[:6]
        return {'id':i,'necessidade':'registro','fatos':[k.split(':')[0]],'sujeito':same.get('sujeito') or self.tema,'mostrar':tiro['shot_pt'].rstrip('. ')+' | Frase factual: '+l['fala']+' | Exigir evidência direta.',
            'evidencia_visual':'movimento' if mov else 'estatica','papel_visual':'acao' if mov else 'detalhe','exigir_evidencia_direta':True,'exigir_legibilidade':True,'preferir_imersao_vertical':True,
            'pesquisa':{'consultas_en':tiro['queries_en'],'consultas':[],'consultas_precisas':[]}}
    def anexar(self,need,unidade,c):
        from src.v4.formatos import asset_first_e405 as AF
        r=self.r;AF._anexar(r['case'],r['triagem'],[need]);r['case']['editorial_asset_first'].setdefault('review_units',{})[need['id']]=unidade
        r['cobertura'].append({'necessidade_id':need['id'],'fatos':need['fatos'],'estado':'CANDIDATO_PRIVADO_REVISADO','publicar':False,'pronto_para_render':False,'tentativas':1,
            'rodadas':[{'rodada':1,'pesquisa':{'id':need['id'],'buscas':[],'candidatos':[c]},'cobertura':{'tentativas':1,'trilha':[]}}],'selecionado':[c['fonte'],c.get('source_id') or c['url']]})
        VETO.opcoes(r)
    def provar(self,l,tiro,c,meta,f,inicio,n,aceitar_contexto=False):
        """Juízo local + revisão canônica. Devolve (estado, motivo, candidato, necessidade)."""
        # E451: foto é um julgamento; vídeo tenta a janela dada e, se ela cair, as outras janelas de mais mudança do MESMO
        # original. Cada janela passa pelo juízo e pela revisão canônica: aprovação de uma nunca vale para outra.
        inis=[inicio]
        if c.get('tipo')!='foto':
            from src.v4.formatos import fila_evidencia_e415 as FE
            busca=self.janelas or (lambda x:FE.janelas(x,maximo=3))
            try:outros=[t for t in busca({'aquisicao':meta,'local_source':str(f)}) or [] if inicio is None or abs(t-inicio)>=2]
            except Exception:outros=[]
            inis=([inicio] if inicio is not None else [])+outros[:2] or [0.0]
        pior=None
        for ini in inis:
            try:r=self._provar(l,tiro,c,meta,f,ini,n,aceitar_contexto)
            except ValueError as e:r=('FALHA_REVISAO',type(e).__name__+':'+str(e)[:160],None,None)
            if r[0] in ('PROVADO','VETADO'):return r
            pior=pior or r
        return pior
    def _provar(self,l,tiro,c,meta,f,inicio,n,aceitar_contexto):
        from scripts.e426_homologar import quadros_de
        need=self.necessidade(l,tiro,n);c=copy.deepcopy(c);c.update(aquisicao=meta,local_source=str(f))
        v=VETO.motivo(need,c)
        if v:return 'VETADO',v,None,None
        fr=quadros_de(f,c['tipo'],inicio or 0)
        if not fr:return 'SEM_QUADRO','',None,None
        if c['tipo']=='foto' and need['evidencia_visual']=='movimento':need.update(evidencia_visual='estatica',papel_visual='detalhe')
        j=self.rev.julgar(fr,need,l['fala'],c);c.setdefault('juizos_locais',[]).append({'sha256':meta['sha256'],'inicio_s':inicio,'pedido':need['mostrar'],'classe':j['classe'],'motivo':j['motivo'],'modelo':j['modelo'],'versao':j['versao'],'homologado':self.homologado,'cego':j['cego'],'juizo':j['juizo']})
        # E444: frase NÃO central pode ser coberta por imagem verdadeira do assunto (contexto), como o planejador canônico já admite
        if j['classe']=='contexto' and aceitar_contexto and not l['nucleo'] and j['motivo']=='SO_CONTEXTO_VERDADEIRO':need.update(papel_visual='contexto')
        elif j['classe']!='direta':return 'RECUSADO_LOCAL',j['motivo']+' | '+str(j['juizo'].get('problem'))[:120],None,None
        c=self.canonica(need,c,inicio);d=c.get('decisao') or {}
        if d.get('estado')!='PERTINENTE_PRIVADO':return 'RECUSADO_CANONICO',d.get('motivo'),None,None
        if l['nucleo'] and d.get('grau_evidencia')!='direta':return 'RECUSADO_CANONICO','CONTEXTO_NAO_PROVA_FRASE_CENTRAL',None,None
        return 'PROVADO',d.get('grau_evidencia'),c,need
    def canonica(self,need,c,inicio):
        """Os validadores canônicos, com o modelo local respondendo no formato deles (E451: `revisor_canonico_e451`)."""
        from scripts.e412_local_lab import inspect
        from src.v4 import revisor_canonico_e451 as RC
        ask=lambda prompt,imagens:RC.pedir(self.local,self.rev.modelo,self.rev.cache,prompt,list(imagens),contar=self.conta)
        j=c.get('juizos_locais');r=inspect(need,{k:v for k,v in c.items() if k!='juizos_locais'},inicio,ask);r['juizos_locais']=j;r['revisor']='local_e426';return r
    def rodar(self,nativas=(),rodadas=3,por_frase=4,so=None):
        from src.v4.formatos import fila_evidencia_e415 as FE
        falhou={}
        for rodada in range(rodadas):
            ls=[x for x in lacunas(self.r,nativas) if so is None or x['unidade'] in so];ganhou=0
            self.nota(etapa='LACUNAS',rodada=rodada,total=len(ls),nucleo=[x['unidade'] for x in ls if x['nucleo']],falta_s=round(sum(x['falta_s'] for x in ls),1))
            if not ls:break
            for l in ls:
                if self.relogio()>self.fim:self.nota(etapa='PRAZO');return self.resumo()
                try:ganhou+=self.frase(l,falhou.setdefault(l['unidade'],[]),por_frase,FE)
                except Exception as e:self.nota(etapa='FALHA',unidade=l['unidade'],motivo=type(e).__name__+':'+str(e)[:200])
            if not ganhou and rodada:break
        return self.resumo()
    def frase(self,l,falhou,por_frase,FE):
        tiros=self.opcoes(l,falhou)
        if not tiros:return 0
        qs=list(dict.fromkeys(q for t in tiros for q in t['queries_en']))[:9]
        tipos=('video','foto') if not l['movimento'] else ('video',)
        # acervo do tema primeiro: metadados já em mãos, sem nova busca; a busca por palavra completa o que faltar
        doac=self.do_acervo(l,tiros);chaves=[]
        if len(doac)<2:self.aq.buscar(qs,tipos)
        for q in qs:chaves+= [k for k in self.aq.fila([q],l['movimento'])[:7] if k not in chaves]
        # acervo já baixado concorre primeiro: zero download, e o que sobrou de uma frase pode provar outra
        prontos=[a['chave'] for a in self.aq.ativos if a['candidato']['aquisicao']['sha256'] not in self.usos and (a['candidato']['tipo']=='video' or not l['movimento']) and self.aq.afinidade(a['termos'],qs+[self.aq.assunto_en])>=.5]
        chaves=list(dict.fromkeys(prontos[:10]+chaves));chaves=[k for k in chaves if comercial(self.aq.pool[k]['c'])][:26]
        pk=doac+[x for x in self.escolher(l,tiros,[k for k in chaves if k not in [a for a,_ in doac]]) ]
        self.nota(acervo=len(doac),etapa='BUSCA',unidade=l['unidade'],tiros=[t['shot_pt'] for t in tiros],achados=len(chaves),escolhidos=[str(self.aq.pool[k]['c'].get('titulo'))[:60] for k,_ in pk])
        falta=l['falta_s'];ganho=0
        for k,tiro in pk[:por_frase+2]:
            if falta<=.25 or self.relogio()>self.fim:break
            c=self.aq.pool[k]['c'];a=next((x for x in self.aq.ativos if x.get('chave')==k),None)
            if a is None:self.aq.adquirir([k],{'id':l['unidade'],'necessidade':'registro','mostrar':tiro['shot_pt'],'evidencia_visual':'estatica'});a=next((x for x in self.aq.ativos if x.get('chave')==k),None)
            if a is None:self.nota(etapa='AQUISICAO',unidade=l['unidade'],titulo=c.get('titulo'),motivo=(self.aq.tentados.get(k) or {}).get('motivo'));continue
            c=a['candidato'];meta,f=c['aquisicao'],c['local_source']
            if meta['sha256'] in self.usos:self.nota(etapa='REPETIDO',unidade=l['unidade'],titulo=c.get('titulo'));continue
            ini=[None] if c['tipo']=='foto' else (FE.janelas({'aquisicao':meta,'local_source':str(f)},maximo=3) or [])
            for n,t in enumerate(ini):
                v=(l['unidade'],meta['sha256'],t,tiro['shot_pt'])
                if v in self.vistos:continue
                self.vistos.add(v)
                try:e,m,cc,need=self.provar(l,tiro,c,meta,f,t,n)
                except Exception as x:e,m,cc,need='FALHA_REVISAO',type(x).__name__+':'+str(x)[:160],None,None
                self.nota(etapa='REVISAO',unidade=l['unidade'],titulo=str(c.get('titulo'))[:80],pagina=c.get('pagina'),sha256=meta['sha256'],inicio=t,estado=e,motivo=m,tiro=tiro['shot_pt'])
                if e=='PROVADO':
                    self.anexar(need,l['unidade'],cc);self.usos.add(meta['sha256']);falta-=3.8;ganho+=1
                    if falta<=.25:break
                elif e=='RECUSADO_LOCAL' and c['tipo']!='foto' and 'FONTE_DECLARA' in m:break
        if not ganho:falhou.extend(t['shot_pt'] for t in tiros)
        return ganho
    def revalidar(self,herdadas=False):
        """Aceite anterior passa pela regra atual.

        Sem `herdadas`, só os aceites locais de rodada anterior (juízo guardado reusado). Com `herdadas`,
        TODA prova já aprovada (inclusive pelo revisor remoto) é julgada de novo pelo revisor homologado:
        run 50196261775 levou ao Tibete "San Jose Airplane Window" e "Airplane flying over the Alps" como
        prova DIRETA (subúrbio da Califórnia sob "avião sobre montanhas do Tibete"). Contexto continua
        contexto: só cai o que o juízo recusa, ou a "direta" que o juízo rebaixa.
        """
        from scripts.e426_homologar import quadros_de
        un=de_unidade(self.r['case']);t=falas(self.r['case']);tri={n['id']:n for n in self.r['triagem']};caiu=[]
        for q in self.r['cobertura']:
            if q['necessidade_id'] not in tri:continue
            for z in q.get('rodadas') or []:
                for c in z['pesquisa']['candidatos']:
                    d=c.get('decisao') or {}
                    if d.get('estado')!='PERTINENTE_PRIVADO':continue
                    if not c.get('juizos_locais') and not herdadas:continue
                    if not c.get('local_source') or not Path(c['local_source']).is_file():continue
                    grau=(c.get('selecao_janela') or {}).get('grau_evidencia') or d.get('grau_evidencia') or 'direta'
                    ini=(c['juizos_locais'][-1].get('inicio_s') if c.get('juizos_locais') else (c.get('selecao_janela') or {}).get('source_in_seconds')) or 0
                    j=self.rev.julgar(quadros_de(c['local_source'],c['tipo'],ini),tri[q['necessidade_id']],t.get(un.get(q['necessidade_id']),''),c)
                    reg={'sha256':(c.get('aquisicao') or {}).get('sha256'),'inicio_s':ini,'pedido':tri[q['necessidade_id']].get('mostrar'),'classe':j['classe'],'motivo':j['motivo'],
                         'modelo':j['modelo'],'versao':j['versao'],'homologado':self.homologado,'cego':j['cego'],'juizo':j['juizo'],'revalidacao':True}
                    c.setdefault('juizos_locais',[]).append(reg)
                    if j['classe']=='direta' or (j['classe']=='contexto' and grau=='contexto'):continue
                    c['decisao']={**d,'estado':'INSUFICIENTE','motivo':'E426-REVALIDACAO','detalhe':j['motivo']};c.pop('selecao_janela',None)
                    for w in c.get('janelas') or []:
                        if w.get('decisao'):w['decisao']={**w['decisao'],'estado':'INSUFICIENTE'}
                    q.pop('selecionado',None);q['estado']='LACUNA_PENDENTE';caiu.append(q['necessidade_id'])
                    self.nota(etapa='REVALIDACAO',necessidade=q['necessidade_id'],titulo=c.get('titulo'),grau=grau,classe=j['classe'],motivo=j['motivo'])
        if caiu:
            from src.v4 import veto_semantico_e426 as V
            V.opcoes(self.r)
        return caiu
    def resumo(self):
        ls=lacunas(self.r);return {'publicar':False,'lacunas':ls,'provados':sum(x.get('estado')=='PROVADO' for x in self.log),'revisados':sum(x.get('etapa')=='REVISAO' for x in self.log),'cont':dict(self.aq.cont),'juizos_reusados':self.rev.reusos}

def juntar(base,partes):
    """Une provas achadas em paralelo. A mesma imagem nunca prova duas frases: vale a central e, depois, a primeira."""
    r=copy.deepcopy(base);usos={h for v in provas(r).values() for _,h,_ in v};tem={n['id'] for n in r['triagem']};nuc=set(r['case']['editorial_asset_first']['core_units']);novos=[];fora=[]
    for q in partes:
        un=de_unidade(q['case']);tri={n['id']:n for n in q['triagem']}
        for row in q['cobertura']:
            i=row['necessidade_id']
            if not i.startswith('e426-') or i in tem:continue
            ok=[c for z in row.get('rodadas') or [] for c in z['pesquisa']['candidatos'] if (c.get('decisao') or {}).get('estado')=='PERTINENTE_PRIVADO']
            if ok:novos.append((un[i] not in nuc,un[i],tri[i],ok[0]))
    x=Recuperador.__new__(Recuperador);x.r=r
    for _,k,n,c in sorted(novos,key=lambda y:y[0]):
        h=c['aquisicao']['sha256']
        if h in usos or n['id'] in {m['id'] for m in r['triagem']}:fora.append({'unidade':k,'sha256':h,'titulo':c.get('titulo')});continue
        usos.add(h);x.anexar(n,k,c)
    return r,{'juntadas':len(novos)-len(fora),'repetidas':fora}
