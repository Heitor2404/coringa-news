"""One documentary-wide discovery session. Leads are never evidence.
Reuse metadata and technical scans; keep factual reviews bound to each need.
"""
from copy import deepcopy
from collections import defaultdict
from src.v4.formatos.revisao_documental import relevancia_textual, termos_consulta, incompatibilidade_metadados, ordenar_candidatos
from src.v4.prioridade_fontes_e369 import afinidade

SPECIALISTS={'usgs_pagina','noaa_pagina','nasa','nasa_video','figshare','nist_pagina','inaturalist','smithsonian','loc','met'}
GENERAL={'commons','commons_video','commons_video_retrato','archive_video','openverse'}

def identity(c):
    return (c.get('fonte'),c.get('source_id') or c.get('pagina') or c.get('url'))

class Discovery:
    def __init__(self, *, diretor=False):
        self.cache={}
        self.diretor=diretor
        from src.v4.diretor_editorial_e405 import Rendimento
        self.rendimento=Rendimento()
        self.revisoes_contadas=set()
        self.shas_custeados=set()
        self.consultas_contadas=set()
        self.pool={}
        self.offered=defaultdict(set)
        self.stats=defaultdict(lambda:dict(calls=0,leads=0,empty=0,errors=0,hits=0))
        self.scans={}
        self.scan_hits=0
        self.suspended=set()
        self.seeded=set()
    @staticmethod
    def key(kind,name,query):
        return kind,name,' '.join(query.casefold().split())
    def get(self,kind,name,query):
        key=self.key(kind,name,query)
        if key not in self.cache:return None
        self.stats[name]['hits']+=1
        return deepcopy(self.cache[key])
    def record(self,kind,name,query,raw,*,error=False):
        stat=self.stats[name];stat['calls']+=1
        if error:stat['errors']+=1;return
        self.cache[self.key(kind,name,query)]=deepcopy(raw)
        stat['raw_leads']=stat.get('raw_leads',0)+len(raw)
        # Count yield after normalization rather than raw search noise.
        stat['empty']+=int(not raw)
    def yield_result(self,name,count):
        self.stats[name]['leads']+=count
        self.stats[name]['productive_calls']=self.stats[name].get('productive_calls',0)+int(count>0)
    def add(self,c,need_id=None):
        k=identity(c)
        if not k[1]:return False
        fresh=k not in self.pool
        self.pool.setdefault(k,deepcopy(c))
        # Only retained or actually returned leads count as offered; the
        # pool remains available across the other obligations.
        if need_id is not None:self.offered[need_id].add(k)
        return fresh
    def candidates(self,n,*,video_only=False):
        if n.get('necessidade')=='territorio':return []
        out=[]
        for k,c in self.pool.items():
            if k in self.offered[n['id']] or (video_only or n.get('evidencia_visual')=='movimento') and c.get('tipo')!='video':continue
            if c.get('natureza_preliminar')=='REPRESENTACAO_DECLARADA' or incompatibilidade_metadados(n,c):continue
            score=relevancia_textual(n,c)
            q=n.get('pesquisa') or {}
            text=set(termos_consulta(' '.join(str(c.get(x) or '') for x in ('titulo','descricao','descricao_integral','categories'))))
            overlap=max((len(text&set(termos_consulta(s))) for s in q.get('consultas_en',[])),default=0)
            if score['cobertura']<.5 or overlap<2:continue
            copy=deepcopy(c);copy['origem_descoberta']='POOL_DOCUMENTARIO_PENDENTE_REVISAO'
            out.append(copy)
        ranked=ordenar_candidatos(n,out)
        for c in ranked:self.offered[n['id']].add(identity(c))
        return ranked
    def registrar_busca_documental(self,n,row):
        """Actual E247 source outcomes, not the number of offered leads."""
        if not self.diretor or row.get('cache_metadados'):
            return
        from src.v4.diretor_editorial_e405 import natureza_documental
        fonte=row.get('fonte')
        if not fonte or row.get('estado')=='FONTE_SUSPENSA':
            return
        nat=natureza_documental(n)
        key=(nat,self.key(row.get('tipo'),fonte,row.get('consulta') or ''))
        if key in self.consultas_contadas:
            return
        self.consultas_contadas.add(key)
        self.rendimento.registrar(fonte,nat,consultas=1,
            consultas_vazias=int(not row.get('novos')),adquiriveis=max(0,row.get('promissores',0)),
            falhas_tecnicas=int(row.get('estado')=='FALHA'))

    def registrar_revisao_documental(self,n,c,d):
        """The existing SHA/window-bound inspector remains the authority.
        No second vision call, no promotion of metadata to evidence.
        """
        if not self.diretor or not isinstance(d,dict):
            return
        from src.v4.diretor_editorial_e405 import natureza_documental
        fonte=c.get('fonte')
        if not fonte:
            return
        nat=natureza_documental(n)
        sha=(c.get('aquisicao') or {}).get('sha256')
        jan=c.get('selecao_janela') or {}
        # E407: every inspection and every NEW downloaded byte is a cost of the source.
        ck=('custo',fonte,n['id'],sha or str(c.get('source_id') or c.get('pagina')))
        if ck not in self.revisoes_contadas:
            self.revisoes_contadas.add(ck)
            b=(c.get('aquisicao') or {}).get('bytes')
            novo=fonte!='biblioteca_v3' and sha not in self.shas_custeados
            if sha:self.shas_custeados.add(sha)
            self.rendimento.registrar(fonte,nat,inspecoes=1,bytes=int(b) if novo and type(b) is int and b>0 else 0)
        if (d.get('estado')=='PERTINENTE_PRIVADO' and d.get('necessidade_id')==n['id']
            and d.get('publicar') is False and d.get('direitos_aprovados') is False
            and d.get('revisao_id') and sha):
            key=(n['id'],sha,d['revisao_id'])
            if key in self.revisoes_contadas:
                return
            self.revisoes_contadas.add(key)
            # Still photos have no measured duration; do not invent useful seconds.
            span=jan.get('duracao_s') if c.get('tipo')=='video' else 0
            secs=float(span) if isinstance(span,(int,float)) and 0<span<3600 else 0
            from src.v4.diretor_editorial_e405 import Rendimento
            # Library reuse is credited to the ORIGINAL provider too (its yield survives across runs).
            orig=(c.get('recibo_restaurado') or {}).get('fonte') if fonte=='biblioteca_v3' else None
            for f in ([fonte,orig] if orig and orig!=fonte else [fonte]):
                self.rendimento.registrar(f,nat,aprovados=1,segundos_uteis=secs,valor_demonstrativo=Rendimento.VALOR_GRAU.get(d.get('grau_evidencia') or 'direta',1.0),
                    relevancia_soma=1,reutilizacoes=int(f=='biblioteca_v3'))
        elif d.get('estado') in ('FALHA','FALHA_AQUISICAO','FALHA_VISAO'):
            self.rendimento.registrar(fonte,nat,falhas_tecnicas=1)

    def priority(self,n,kind,name,query):
        # In-domain specialists compete early; weak/out-of-domain routes are
        # deferred, not globally blacklisted. Evidence of yield is session-local.
        strength=afinidade(n,query,name)
        s=self.stats[name]
        yield_rate=s['leads']/max(1,s['calls'])
        mismatch=name in SPECIALISTS and not strength
        # Affinity cannot indefinitely outrank a fresh provider after poor yield.
        # This is scheduling, not a request quota or permanent blacklist.
        weak=s['calls']>=3 and s.get('productive_calls',0)/s['calls']<.34
        base=(int(weak),s['calls'] if weak else 0,int(mismatch),int(s['calls']>0 and s['leads']==0))
        if self.diretor:
            from types import SimpleNamespace
            from src.v4.diretor_editorial_e405 import natureza_documental
            nat=natureza_documental(n)
            prov=SimpleNamespace(nome=name,especialidades=(nat,) if strength else ())
            rank=self.rendimento.prioridade(prov,nat,sum(x['calls'] for x in self.stats.values())+1)
            # Preserve the first four eligibility/diversification terms consumed
            # by the parallel-wave scheduler; the shared director orders eligible routes.
            return (*base,*(-x for x in rank),-min(strength,3),-min(yield_rate,3))
        return (*base,-min(strength,3),-min(yield_rate,3))
    def discover_category(self,case,search,normalize):
        """One new licensed-catalogue metadata query, with the existing pool
        and cache as authority; a recovered cache prevents another request.
        Never returns coverage or approves the discovered bytes.
        """
        from src.v4.formatos.asset_first_e405 import category_queries
        if not case.get('editorial_asset_first'):return None
        provider='commons_video_categoria'
        for query in category_queries(case,self.pool.values()):
            if self.key('video',provider,query) in self.cache or query in self.seeded:continue
            self.seeded.add(query)
            row={'fonte':provider,'consulta':query,'tipo':'video','publicar':False}
            try:
                raw=search(query) or []
                self.record('video',provider,query,raw)
                count=0
                for item in raw:
                    c=normalize(item,'commons_video','video')
                    if c:
                        c['consulta_origem']=query;count+=int(self.add(c))
                self.yield_result(provider,count)
                return {**row,'estado':'OK','novos':count}
            except Exception as exc:
                self.record('video',provider,query,[],error=True)
                return {**row,'estado':'FALHA','tipo_erro':type(exc).__name__,'novos':0}
        return None

    def scan(self,sha,producer):
        if sha in self.scans:self.scan_hits+=1
        else:self.scans[sha]=producer()
        return self.scans[sha]
    def report(self):
        return {'schema':'coringa.discovery.session.v1','publicar':False,'direitos_aprovados':False,
                'provider_stats':dict(self.stats),'unique_queries':len(self.cache),'unique_leads':len(self.pool),
                'technical_scans':len(self.scans),'technical_scan_reuses':self.scan_hits,
                'provider_calls':sum(s['calls'] for s in self.stats.values()),
                'metadata_cache_hits':sum(s['hits'] for s in self.stats.values()),
                'leads_are_evidence':False,'diretor_rendimento_ativo':self.diretor,'rendimento_revisado':self.rendimento.resumo()}

def editorial_diagnostic(case,coverage):
    """Identify factual rather than shot-level deficits without silently
    changing the authorized script, accepting unreviewed leads or dropping facts.
    """
    rows={r['necessidade_id']:r for r in coverage}
    needs={n['id']:n for n in case['necessidades']}
    blocks=[]
    for ch in case['chapters']:
        ids=ch['needs']
        good=[i for i in ids if rows.get(i,{}).get('estado')=='CANDIDATO_PRIVADO_REVISADO']
        maps=[i for i in ids if rows.get(i,{}).get('estado')=='DELEGAR_ATLAS']
        missing=[i for i in ids if i not in good+maps]
        facts={f for i in ids for f in needs[i]['fatos']}
        covered={f for i in good for f in needs[i]['fatos']}
        blocks.append({'facts':sorted(facts),'reviewed_needs':good,'atlas_pending':maps,'missing':missing,
            'facts_without_reviewed_media':sorted(facts-covered),
            'action':'REPLANEJAR_COM_EVIDENCIA' if missing else 'VALIDAR_CAPACIDADE_E_DIREITOS'})
    return {'publicar':False,'script_changed':False,'render_authorized':False,'chapters':blocks,
            'policy':'PRESERVAR_FATOS_E_GANCHO; PROPOR_CENAS_ALTERNATIVAS_SEM_PROMOVER_PISTAS'}


def topic_seeds(needs):
    """Find repeated English phrases across obligations. A broad discovery
    query supplements exact-action queries, not the underlying fact review."""
    import re
    from collections import Counter
    counts=Counter()
    for n in needs:
        if n.get('necessidade')=='territorio':continue
        phrases=set()
        for q in (n.get('pesquisa') or {}).get('consultas_en',[]):
            tokens=re.findall(r'[a-z0-9]+',q.casefold())
            for size in (2,3):
                for i in range(len(tokens)-size+1):
                    p=tuple(tokens[i:i+size])
                    if len(set(termos_consulta(' '.join(p))))>=2:phrases.add(p)
        counts.update(phrases)
    return [' '.join(p) for p,c in sorted(counts.items(),key=lambda x:(-x[1],-len(x[0]),x[0])) if c>=3]

def seed_for(session,n,needs):
    q=n.get('pesquisa') or {}
    # One broad search per coherent phrase and media type, not per scene.
    # Prefer the most common phrase that this need actually mentions.
    typ='video' if n.get('evidencia_visual')=='movimento' or n.get('preferencia_midia')=='video_preferencial' else 'mixed'
    words=[set(termos_consulta(x)) for x in q.get('consultas_en',[])]
    for phrase in topic_seeds(needs):
        if not any(set(termos_consulta(phrase))<=w for w in words):continue
        if (typ,phrase) in session.seeded:return None
        session.seeded.add((typ,phrase));return phrase
    return None
