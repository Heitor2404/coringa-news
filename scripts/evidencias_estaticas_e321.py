"""Private, exact-speech static explanatory evidence for the assisted pilot.
The general E254 already has static media support; this is only its curatorial replay.
"""
import json, re, sys, subprocess
from pathlib import Path
from PIL import Image
from scripts.recuperar_checkpoints_documentais import api,REPO
from src.v3.pacote_biblioteca import sha

def read(p):return json.loads(Path(p).read_text())

def validate_config(cfg):
    if cfg.get('schema')!='coringa.reviewed-static.private.v1' or cfg.get('publish') is not False or not isinstance(cfg.get('cuts'),list):
        raise ValueError('E321-ESTATICO-ESCOPO')
    cuts={c['shot']:c for c in cfg['cuts']}
    if len(cuts)!=len(cfg['cuts']) or len({c['sha256'] for c in cuts.values()})!=len(cuts):
        raise ValueError('E321-ESTATICO-REPETICAO')
    return cuts

def validate_media(m,cut):
    p=Path(m['local_source'])
    if (m.get('media_type')!='photo' or m.get('evidence_scope')!='STATIC_ONLY' or m.get('rights_status')!='REVIEW_PENDING'
        or m.get('id')!=cut['source'] or m.get('label')!=cut['label'] or m.get('expected_sha256')!=cut['sha256']
        or not re.fullmatch('[a-f0-9]{64}',cut['sha256']) or m.get('license')!='Public domain'
        or not m.get('page','').startswith('https://www.usgs.gov/media/images/') or not m.get('credit')
        or p.parts[:1]!=('stage_documental',) or '..' in p.parts or p.is_absolute() or not p.is_file() or sha(p)!=cut['sha256']):
        raise ValueError('E321-ESTATICO-FONTE')
    with Image.open(p) as im:
        if list(im.size)!=[m['width'],m['height']] or min(im.size)<600:raise ValueError('E321-ESTATICO-DIMENSOES')
        im.verify()
    return m

def shot_for(cut,m,words,chapter,start,end):
    speech=' '.join(w['w'] for w in words if w['s']<end and w['e']>start)
    if (cut.get('chapter')!=chapter or cut.get('speech')!=speech or cut.get('kind')!='photo'
        or not cut.get('review_ref') or not cut.get('observed') or not cut.get('lead') or not 1.4-1e-6<=end-start<=3.8+1e-6):
        raise ValueError('E321-ESTATICO-FALA')
    validate_media(m,cut)
    shot={'id':cut['shot'],'type':'photo','asset':m['id'],'start':start,'end':end,
            'photo_framing':'integral','lead':cut['lead'],'headline':m['label'],'subject':m['subject'],
            'source_display':m['credit'],'evidence':'representative','cues':[{'at':.2,'label':cut['lead']}]}
    if cut.get('reveal') is not None:
        import math
        from src.v4.formatos import progressao_estatica_e322 as R
        reveal=cut['reveal']
        anchors=[w for w in words if start<=w['s']<end and w['w']==reveal['anchor_word']]
        if len(anchors)!=1:raise ValueError('E322-ANCORA-FALA')
        at=math.ceil((anchors[0]['s']-start)*30-1e-6)/30
        shot['static_fact_reveal']={'schema':'coringa.static.reveal.private.v1','publicar':False,
            'shot':cut['shot'],'sha256':cut['sha256'],'review_ref':cut['review_ref'],
            'at':at,'label':reveal['label'],'bbox':reveal['bbox'],'observation':reveal['observation']}
        if 'detail_zoom' in reveal:shot['static_fact_reveal']['detail_zoom']=reveal['detail_zoom']
        shot['cues'].append({'at':at,'label':reveal['label']})
        R.validar(shot,m,m['expected_sha256'],private=True)
    return shot

def releases_exatas(tags,*,fetch=None,max_pages=30,familias=(320,323)):
    """Resolve pinned private draft tags, never depend on a recent-only catalogue.
    Direct REST lookup first; drafts can be absent from that endpoint.
    Fallback scans bounded pages of 100, stopping when all tags are located.
    """
    fetch=fetch or api
    if not familias or any(type(f) is not int or f<1 or f>9999 for f in familias):raise ValueError('E321-ESTATICO-FAMILIA')
    pattern=r'review-e(?:'+'|'.join(map(str,familias))+r')-[0-9]+-[0-9]+'
    if not tags or any(not re.fullmatch(pattern,t) for t in tags):
        raise ValueError('E321-ESTATICO-RELEASE')
    if type(max_pages) is not int or not 1<=max_pages<=30:raise ValueError('E321-ESTATICO-PAGINACAO')
    found={}
    def accept(row):
        if isinstance(row,dict) and row.get('tag_name') in tags and row.get('draft') is True:
            found[row['tag_name']]=row
    for tag in sorted(tags):
        try:accept(fetch('/releases/tags/'+tag))
        except subprocess.CalledProcessError:pass
    if set(found)!=tags:
        for page in range(1,max_pages+1):
            batch=fetch('/releases?per_page=100&page='+str(page))
            if not isinstance(batch,list):raise ValueError('E321-ESTATICO-CATALOGO')
            for row in batch:accept(row)
            if set(found)==tags or len(batch)<100:break
    if set(found)!=tags:raise ValueError('E321-ESTATICO-RELEASE-AUSENTE '+','.join(sorted(tags-set(found))))
    return found

def download_asset_exato(rel,name,folder,limit,*,expected=None,runner=None,sleep=None):
    """Bounded retries for transient private archive transport only.
    Never trust a partial file, retry integrity failures, or query the original source.
    """
    import os,tempfile,time
    runner=runner or subprocess.run;sleep=sleep or time.sleep
    if rel.get('draft') is not True or not re.fullmatch(r'review-e[0-9]+-[0-9]+-[0-9]+',str(rel.get('tag_name',''))) or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9._-]{0,200}',name):
        raise ValueError('E321-ESTATICO-ASSET-ESCOPO')
    matches=[a for a in rel.get('assets',[]) if a.get('name')==name]
    if len(matches)!=1:raise ValueError('E321-ESTATICO-ASSET-AUSENTE')
    a=matches[0];digest=a.get('digest','')
    if not re.fullmatch(r'sha256:[0-9a-f]{64}',str(digest)) or (expected is not None and digest!='sha256:'+expected) or not 0<a['size']<=limit:
        raise ValueError('E321-ESTATICO-ASSET-META')
    folder=Path(folder);folder.mkdir(parents=True,exist_ok=True);p=folder/name
    def verify(f):
        if f.is_symlink() or not f.is_file() or f.stat().st_size!=a['size'] or 'sha256:'+sha(f)!=digest:
            raise ValueError('E321-ESTATICO-SHA')
    if p.exists() or p.is_symlink():verify(p);return p
    for attempt in range(3):
        with tempfile.TemporaryDirectory(prefix='.restore-',dir=folder) as tmp:
            result=runner(['gh','release','download',rel['tag_name'],'--repo',REPO,'--pattern',name,'--dir',tmp],
                          capture_output=True,text=True,check=False,timeout=120)
            if result.returncode==0:
                f=Path(tmp)/name;verify(f);os.replace(f,p);return p
            # Do not log signed URLs or credentials. Only the classified status.
            match=re.search(r'HTTP(?: status)?[ :]+([0-9]{3})',str(result.stderr or ''),re.I)
            code=int(match.group(1)) if match else None
            if attempt==2 or code not in (429,500,502,503,504):
                raise ValueError('E321-ESTATICO-TRANSPORTE-'+str(code or 'UNKNOWN'))
        sleep(1+2*attempt)
    raise AssertionError('E321-ESTATICO-UNREACHABLE')

def restore(cfg,out,root):
    cuts=validate_config(cfg)
    tags={c.get('release',cfg['release']) for c in cuts.values()}
    if any(not re.fullmatch(r'review-e(?:320|323)-\d+-\d+',tag) for tag in tags):raise ValueError('E321-ESTATICO-RELEASE')
    meta=api('')
    if meta.get('private') is not True or meta.get('id')!=1454059520:raise ValueError('E321-ESTATICO-COFRE')
    releases=releases_exatas(tags)
    root=Path(root);root.mkdir(parents=True,exist_ok=True);out=Path(out)
    def download(tag,name,limit):
        return download_asset_exato(releases[tag],name,root/tag,limit)
    receipts={tag:read(download(tag,'evidencias.json',2_000_000)) for tag in tags}
    if any(r.get('publish') is not False for r in receipts.values()):raise ValueError('E321-ESTATICO-PRIVADO')
    result={}
    for c in cuts.values():
        tag=c.get('release',cfg['release'])
        m=next(r['media'] for r in receipts[tag]['records'] if r['status']=='BYTES_VERIFIED' and r['media']['id']==c['source'])
        filename=Path(m['local_source']).name
        if not re.fullmatch(c['sha256']+r'\.(jpg|png|webp)',filename):raise ValueError('E321-ESTATICO-NOME')
        m={**m,'local_source':str(download(tag,filename,26_000_000))}
        result[m['id']]=validate_media(m,c)
    (out/'static-restaurado.json').write_text(json.dumps({'publish':False,'acquired':result},ensure_ascii=False,indent=2))
if __name__=='__main__':restore(read(sys.argv[1]),sys.argv[2],sys.argv[3])
