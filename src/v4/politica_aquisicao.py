"""Shared private acquisition policy. Preliminary ranking never approves rights or pixels."""
import math,re,unicodedata

MB=1_000_000
PHOTO_CAP=50*MB
VIDEO_CAP=300*MB
VIDEO_HIGH_CAP=600*MB
VIDEO_HARD_CAP=1000*MB
DOCUMENTARY_CAP=3000*MB
DISCOVERY_CAP=600*MB

def positive(v):
    return float(v) if type(v) in (int,float) and math.isfinite(v) and v>0 else None

def tokens(v):
    s=unicodedata.normalize('NFKD',str(v or '').casefold())
    return set(re.findall(r'[a-z0-9]{3,}', ''.join(c for c in s if not unicodedata.combining(c))))-{'the','and','with','from','video','photo','real','para','uma','com','que','mostrar','footage'}

def policy(c,variant=None,need=None):
    v=variant or {};need=need or {}
    queries=(need.get('pesquisa') or need).get('consultas_en') or []
    if c.get('consulta_origem'):queries=[c['consulta_origem'],*queries]
    words=tokens(' '.join(str(c.get(k) or '') for k in ('titulo','descricao','desc','source_title','pagina')))
    groups=[tokens(q) for q in queries if tokens(q)]
    relevance=round(40*max((len(words&q)/len(q) for q in groups),default=.5))
    w=positive(v.get('width') or c.get('largura_declarada'))
    h=positive(v.get('height') or c.get('altura_declarada'))
    quality=20 if w and h and min(w,h)>=1080 else 15 if w and h and min(w,h)>=700 else 5 if w and h else 10
    vertical=15 if w and h and h>=w*1.25 else 8 if w and h else 7
    declared=bool(c.get('recibo_usgs') or c.get('recibo_archive') or c.get('recibo_galeria') or c.get('recibo_cientifico') or c.get('direitos')=='DECLARACAO_INDIVIDUAL_PENDENTE_AUDITORIA')
    source=15 if declared else 8
    size=positive(v.get('size') or c.get('tamanho_declarado'))
    dur=positive(v.get('duration_s') or c.get('duracao_declarada'))
    # Before observation only assume one normal cut, not that the entire original is useful.
    est=3.8 if c.get('tipo')=='foto' else min(3.8,dur) if dur else None
    cost=size/MB/est if size and est else None
    efficiency=10 if cost is not None and cost<=15 else 7 if cost is not None and cost<=50 else 3 if cost is not None else 5
    score=relevance+quality+vertical+source+efficiency
    if c.get('tipo')=='foto':cap=PHOTO_CAP
    elif not groups or not words or not w or not h:cap=VIDEO_CAP
    elif score>=95 and declared:cap=VIDEO_HARD_CAP
    elif score>=85 and declared:cap=VIDEO_HIGH_CAP
    elif score<70:cap=150*MB
    else:cap=VIDEO_CAP
    return {'schema':'coringa.acquisition.policy.v1','score_preliminary':score,
            'components':{'relevance':relevance,'resolution':quality,'vertical':vertical,'source':source,'efficiency':efficiency},
            'file_cap_bytes':cap,'estimated_mb_per_useful_second':cost,
            'metadata_incomplete':not bool(groups and words and w and h and size),
            'declared_provenance':declared,'semantic_approval':False,'rights_approved':False,'publish':False}

def efficiency(received_bytes,useful_seconds):
    b=positive(received_bytes);s=positive(useful_seconds)
    return {'bytes':int(b) if b else 0,'useful_seconds':s or 0,
            'mb_per_useful_second':round(b/MB/s,4) if b and s else None}
