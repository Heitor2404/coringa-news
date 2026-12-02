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
    def __init__(self):
        self.cache={}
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
        return (int(weak),s['calls'] if weak else 0,int(mismatch),int(s['calls']>0 and s['leads']==0),-min(strength,3),-min(yield_rate,3))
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
                'leads_are_evidence':False}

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
