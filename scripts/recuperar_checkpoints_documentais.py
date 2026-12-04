"""Recover useful private V3 packages from the existing vault, not a new database."""
import hashlib,json,os,re,subprocess,sys
from pathlib import Path
from src.v3 import pacote_biblioteca as P
from src.v4.formatos import reuso_documental as RE

REPO='Heitor2404/coringa-cofre'
def api(path):
    return json.loads(subprocess.check_output(['gh','api','repos/'+REPO+path],timeout=60))
def tokens(s):
    return set(re.findall(r'[a-z0-9]{3,}',str(s).lower()))-{'the','and','with','from','this','that','video','footage','real'}
def relevances(row,needs):
    typ=row.get('tipo')
    words=tokens(' '.join(str(row.get(k) or '') for k in ('titulo','descricao','mostra')))
    scores={}
    for n in needs:
        if n.get('necessidade') not in ('registro','lacuna_explicativa') or (n.get('evidencia_visual')=='movimento' and typ!='video'):continue
        if RE.vinculo_historico(n,row):scores[n['id']]=2
        memory=RE.prioridade_memoria(n,row)
        if memory:scores[n['id']]=max(scores.get(n['id'],0),memory)
        for q in n.get('consultas_en') or []:
            qs=tokens(q)
            if qs:
                nid=n.get('id')
                scores[nid]=max(scores.get(nid,0),len(qs&words)/len(qs))
    return {k:v for k,v in scores.items() if v>0}

def relevance(row,needs):
    return max(relevances(row,needs).values(),default=0)

def priorizar(ranked):
    # Offer each obligation its best lexical candidate before alternatives.
    # This is ordering, never evidence or approval. Keep all alternatives.
    ranked=sorted(ranked,key=lambda x:-max(x[0].values()))
    best={}
    for scores,tag,a in ranked:
        for nid,score in scores.items():
            if nid not in best or score>best[nid][0]:best[nid]=(score,tag,a)
    preferred={(tag,a['name']) for _,tag,a in best.values()}
    return sorted(ranked,key=lambda x:(max(x[0].values())<3, (x[1],x[2]['name']) not in preferred, -max(x[0].values())))
def verified_download(tag,a,root):
    name=a['name'];digest=a.get('digest') or ''
    if not re.fullmatch(r'sha256:[0-9a-f]{64}',digest):raise ValueError('E259-DIGEST')
    if not re.fullmatch(r'(?:cm-[0-9a-f]{12}\.zip|manifesto-revisoes\.jsonl|indice-delta-[0-9]+-[0-9]+\.json)',name):raise ValueError('E259-NOME')
    root.mkdir(parents=True,exist_ok=True)
    subprocess.run(['gh','release','download',tag,'--repo',REPO,'--pattern',name,'--dir',str(root)],check=True,timeout=120)
    p=root/name
    if p.stat().st_size!=a['size'] or P.sha(p)!=digest[7:]:raise ValueError('E259-DOWNLOAD-SHA')
    return p
CATALOGUE_LIMIT=1200

def listar_releases(max_releases=CATALOGUE_LIMIT):
    # Bounded catalogue pagination; count manifests separately from release rows.
    if type(max_releases) is not int or not 1<=max_releases<=CATALOGUE_LIMIT:raise ValueError('E259-LIMITE-RELEASES')
    size=min(100 if max_releases>=100 else 20,max_releases);rows=[]
    for page in range(1,(max_releases+size-1)//size+1):
        batch=api('/releases?per_page='+str(size)+'&page='+str(page))
        if not isinstance(batch,list):raise ValueError('E259-LISTA')
        rows.extend(batch)
        if len(batch)<size:break
    return rows[:max_releases]


def ordenar_releases(releases,case_id=None):
    # Prefer prior executions of the same brief before unrelated archives.
    # Draft API ordering is not necessarily chronological.
    slug=str(case_id or '').replace('_','-')
    prefixes=['review-e254-coverage-'+slug+'-','review-e405-refs-'+slug+'-','review-e405-local-review-'+slug+'-']
    def key(rel):
        tag=rel.get('tag_name','')
        match=next((m for prefix in prefixes if (m:=re.fullmatch(re.escape(prefix)+r'(\d+)-(\d+)',tag))),None) if slug else None
        return (0,-int(match[1]),-int(match[2])) if match else (1,0,0)
    return sorted(releases,key=key)

def discover(needs,root,*,max_releases=CATALOGUE_LIMIT,max_bytes=100_000_000,max_packages=None,max_manifest_bytes=None,case_id=None,exclude_versions=(),skip_tags=()):
    # Catalogue metadata is accounted separately; the default must not
    # starve older evidence simply because newer archives grew. Retain the
    # per-file validation and optional explicit legacy budget.
    if max_manifest_bytes is not None and (type(max_manifest_bytes) is not int or max_manifest_bytes<=0):raise ValueError('E259-LIMITE-MANIFESTOS')
    # Scale the package count with the actual obligations, within the same byte budget.
    if max_packages is None:max_packages=max(6,min(36,2*len(needs)))
    if type(max_packages) is not int or not 1<=max_packages<=100:raise ValueError('E259-LIMITE-PACOTES')
    root=Path(root);meta=api('')
    if meta.get('private') is not True or meta.get('id')!=1454059520:raise ValueError('E259-COFRE')
    releases=ordenar_releases(listar_releases(max_releases),case_id);ranked=[];events=[];spent=0;metadata_spent=0;manifests=0;pacotes_vistos=set();manifest_cache={};manifest_reuses=0
    # P17: persistent incremental index; releases already indexed with the same
    # package digests are ranked from the index without downloading manifests.
    from src.v4 import indice_acervo_e405 as IX
    def localizar():
        from scripts.cofre_release_resiliente import exact_release,invoke
        import time as _t
        return exact_release(IX.TAG,invoke,_t.sleep)
    docs=[]
    try:
        docs=IX.baixar_deltas(releases,lambda tag,a:verified_download(tag,a,root/'indice'/tag),localizar=localizar if os.getenv('GITHUB_ACTIONS')=='true' else None)
        idx=IX.carregar(docs)
    except (OSError,ValueError,subprocess.SubprocessError,KeyError) as e:
        # An incomplete/corrupt index never blocks recovery: fall back to manifests.
        idx={};docs=[];events.append({'motivo':'INDICE_INDISPONIVEL','erro':type(e).__name__})
    novos={};index_hits=0
    for rel in releases:
        tag=rel.get('tag_name','')
        if tag in skip_tags or rel.get('draft') is not True or not re.fullmatch(r'review-[a-z0-9-]+',tag):continue
        assets={a['name']:a for a in rel.get('assets',[])}
        manifest=assets.get('manifesto-revisoes.jsonl')
        if not manifest and any(re.fullmatch(r'cm-[0-9a-f]{12}\.zip',k) for k in assets):
            events.append({'tag':tag,'motivo':'MANIFESTO_AUSENTE_COM_PACOTES'})
        pacotes={(k,a.get('digest') or tag) for k,a in assets.items() if re.fullmatch(r'cm-[0-9a-f]{12}\.zip',k)}
        if not pacotes:continue
        # A stable original ID is not an immutable review package. Only skip
        # identical ZIP digests; a later review of the same bytes may add proof.
        if pacotes<=pacotes_vistos:
            events.append({'tag':tag,'motivo':'PACOTES_JA_CATALOGADOS'});continue
        if IX.indexado(idx,rel):
            rows=[(r['id'],sc) for r in idx[tag]['linhas'] if (sc:=relevances(r,needs))]
            ranked.extend((scores,tag,assets[mid+'.zip']) for mid,scores in rows if 0<assets[mid+'.zip']['size']<=P.MAX_TOTAL+10_000_000)
            pacotes_vistos|=pacotes;index_hits+=1;continue
        if not manifest or not 0<manifest['size']<=8_000_000:continue
        folder=root/tag
        try:
            digest=manifest.get('digest') or ''
            key=(digest,manifest['size']) if re.fullmatch(r'sha256:[0-9a-f]{64}',digest) else None
            if key is not None and key in manifest_cache:
                rows=manifest_cache[key];manifest_reuses+=1
            else:
                if max_manifest_bytes is not None and metadata_spent+manifest['size']>max_manifest_bytes:continue
                metadata_spent+=manifest['size']
                p=verified_download(tag,manifest,folder);manifests+=1
                # Store only rows relevant to this request, not the whole catalogue.
                rows=[];all_rows=[]
                for line in p.read_text(encoding='utf8').splitlines():
                    row=json.loads(line);all_rows.append(row)
                    mid=row.get('id','')
                    if not re.fullmatch(r'cm-[0-9a-f]{12}',mid):continue
                    scores=relevances(row,needs)
                    if scores:rows.append((mid,scores))
                if key is not None:manifest_cache[key]=rows
                novos[tag]=IX.entrada(rel,all_rows)
            local=[]
            for mid,scores in rows:
                asset=assets.get(mid+'.zip')
                if not asset or not re.fullmatch(r'cm-[0-9a-f]{12}',mid) or not 0<asset['size']<=P.MAX_TOTAL+10_000_000:continue
                local.append((scores,tag,asset))
            ranked.extend(local)
            # Only a successfully parsed catalogue can suppress later copies.
            pacotes_vistos|=pacotes
        except (OSError,ValueError,subprocess.SubprocessError,KeyError) as e:events.append({'tag':tag,'motivo':type(e).__name__})
    dirs=[];seen={};versions=set(exclude_versions);complementary=0
    skipped={'duplicado':0,'limite_pacotes':0,'limite_bytes':0}
    for scores,tag,a in priorizar(ranked):
        mid=a['name'][:-4]
        version=(mid,a.get('digest') or tag)
        previous=seen.get(mid,{})
        # A different package can preserve an additional exact-need review or
        # acquired-but-unreviewed lead for the same original. Do not download
        # lexical-only duplicates or repeat the same ZIP.
        adds_scope=any(v>=2.5 and v>previous.get(nid,0) for nid,v in scores.items())
        if version in versions or (mid in seen and not adds_scope):
            skipped['duplicado']+=1;continue
        if len(dirs)>=max_packages:skipped['limite_pacotes']+=1;continue
        if spent+a['size']>max_bytes:skipped['limite_bytes']+=1;continue
        try:
            spent+=a['size']
            p=verified_download(tag,a,root/tag)
            dest=P.extrair_checkpoint(p,root/tag/mid,expected_sha256=a['digest'][7:])
            dirs.append(str(dest));versions.add(version)
            complementary+=int(mid in seen)
            seen[mid]={nid:max(scores.get(nid,0),previous.get(nid,0)) for nid in set(scores)|set(previous)}
            events.append({'id':mid,'tag':tag,'score':max(scores.values()),'prioridades_por_necessidade':scores, 'pista_historica':any(v==2 for v in scores.values()),'estado':'PACOTE_LOCAL_VERIFICADO'})
        except (OSError,ValueError,subprocess.SubprocessError,KeyError) as e:events.append({'id':mid,'motivo':type(e).__name__})
    delta_path=base_path=None
    if novos and os.getenv('GITHUB_RUN_ID'):
        # Jobs in the same matrix share run/attempt, not their index content.
        # Encode the case's stable hash as a separate numeric suffix, keeping
        # the existing two-number append-only filename contract.
        attempt=os.getenv('GITHUB_RUN_ATTEMPT','1')
        if case_id and os.getenv('E405_CASE'):
            attempt+=str(int(hashlib.sha256(case_id.encode()).hexdigest(),16)).zfill(78)
        run_id=os.environ['GITHUB_RUN_ID']+'-'+attempt
        name,delta=IX.novo_delta(novos,run_id)
        delta_path=root/'indice'/name;delta_path.parent.mkdir(parents=True,exist_ok=True)
        delta_path.write_text(json.dumps(delta,ensure_ascii=False))
        lidos=[n for n,_ in docs if n and not IX.ordem(n)[2]]
        if len(lidos)+1>IX.COMPACTAR_APOS:
            base=next((d for n,d in docs if n and IX.ordem(n)[2]),{})
            bname,bdoc=IX.nova_base({**idx,**novos},sorted(set(base.get('inclui') or [])|set(lidos)|{name},key=IX.ordem),run_id)
            base_path=root/'indice'/bname;base_path.write_text(json.dumps(bdoc,ensure_ascii=False))
    return {'indice':{'releases_indexadas':len(idx),'releases_do_indice':index_hits,'releases_novas_indexadas':len(novos),'delta':str(delta_path) if delta_path else None,'base':str(base_path) if base_path else None,'documentos_lidos':len(docs)},
            'pacotes':dirs,'releases_examinadas':len(releases),'limite_releases':max_releases,'catalogue_limit_reached':len(releases)>=max_releases,'manifestos_lidos':manifests,'manifestos_reutilizados':manifest_reuses,'candidatos_ranqueados':len(ranked),'originais_distintos':len(seen),'pacotes_complementares_por_escopo':complementary,'limite_pacotes':max_packages,'nao_restaurados':skipped,'bytes_reservados':spent+metadata_spent,'bytes_pacotes_reservados':spent,'bytes_manifestos_reservados':metadata_spent,'limite_bytes_pacotes':max_bytes,'limite_bytes_manifestos':max_manifest_bytes,'eventos':events,'publicar':False,'direitos_aprovados':False}
def main():
    spec=json.loads(Path(sys.argv[1]).read_text());case=next(c for c in spec['cases'] if c['id']==sys.argv[2])
    if spec.get('publish') is not False:raise ValueError('E259-PRIVADO')
    root=Path(sys.argv[3]);root.mkdir(parents=True,exist_ok=True)
    # The previous exact archives are independent of the general catalogue ranking.
    # Rehydrate them first for the authorized comparison; never request origin media.
    exact=None;versions=set();skip=set()
    if case['id'] in ('estuario','hidro_reversivel','jubartes'):
        from scripts.recuperar_run_e405 import recover,LATEST_RUN,LATEST_ANIMAL_RUN,ASSET_FIRST_ANIMAL_RUN
        try:
            exact=recover(case['id'],root/'exact',source_run=LATEST_ANIMAL_RUN if case['id']=='jubartes' else LATEST_RUN)
            paths={Path(d).name for d in exact.get('pacotes',[])}
            versions={(a['name'][:-4],a['digest']) for a in exact.get('assets',[])
                      if a['name'].endswith('.zip') and a['name'][:-4] in paths and a.get('digest')}
            if exact.get('checkpoint_recovery_complete'):skip.add(exact['tag'])
        except Exception as exc:
            exact={'pacotes':[],'errors':[type(exc).__name__+':'+str(exc)[:180]],'publicar':False}
    extra=None
    if case['id']=='jubartes':
        try:
            extra=recover(case['id'],root/'exact-asset-first',source_run=ASSET_FIRST_ANIMAL_RUN)
            paths={Path(d).name for d in extra.get('pacotes',[])}
            versions.update((a['name'][:-4],a['digest']) for a in extra.get('assets',[])
                            if a['name'].endswith('.zip') and a['name'][:-4] in paths and a.get('digest'))
            if extra.get('checkpoint_recovery_complete'):skip.add(extra['tag'])
        except Exception as exc:
            extra={'pacotes':[],'errors':[type(exc).__name__+':'+str(exc)[:180]],'publicar':False}
    try:
        report=discover(case['necessidades'],root,case_id=case['id'],exclude_versions=versions,skip_tags=skip)
    except Exception as exc:
        if not exact or not exact.get('pacotes'):raise
        report={'pacotes':[],'eventos':[{'motivo':'CATALOGO_COMPLEMENTAR_INDISPONIVEL','erro':type(exc).__name__}],'publicar':False,'direitos_aprovados':False}
    if exact is not None:
        report['recuperacao_exata']={k:v for k,v in exact.items() if k!='assets'}
        report['pacotes']=list(dict.fromkeys(exact.get('pacotes',[])+report['pacotes']))
    if extra is not None:
        report['recuperacao_asset_first']={k:v for k,v in extra.items() if k!='assets'}
        report['pacotes']=list(dict.fromkeys(report['pacotes']+extra['pacotes']))
    (root/'descoberta.json').write_text(json.dumps(report,ensure_ascii=False,indent=2))
    print('E259 PACOTES',len(report['pacotes']))
if __name__=='__main__':main()
