"""Read only allowlisted diagnostics from a verified preserved private proof.
No image extraction, rendering, new media, voice or provider calls.
Only public registered unit/need IDs, scene ordinals and finite numeric metrics
or enumerated reason codes may be printed. Keep all raw records in the vault.
"""
import hashlib,json,re,subprocess,tempfile,time,zipfile
from pathlib import Path
from collections import Counter
from scripts.diagnostico_resumido_e408 import enum,number,FAILURES,REASONS

TAG='review-e408-quadros-preservados-48842550883-1'
ROOT=Path(__file__).resolve().parents[1]
DIAG=frozenset(('SEM_NECESSIDADE_VINCULADA','SEM_EVIDENCIA_REVISADA','EVIDENCIA_SEM_MOVIMENTO_PARA_ACAO','NAO_SELECIONADA_PELO_PLANO_GLOBAL','CAPACIDADE_OU_DEPENDENCIA','SEM_GANCHO_FILMADO','CAPACIDADE_TEMPORAL_INCOMPATIVEL','DEPENDENCIA_SEMANTICA_AUSENTE','APOIO_SEM_EVIDENCIA_VIZINHA'))
REJECT=frozenset(('E408-CONTEXTO-EDITORIAL-SEM-PROVA','LACUNA_EXPLICATIVA_NAO_ACEITA_CONTEXTO','REVISAO_OU_BYTES_SEM_VINCULO','REPETICAO','QUALIDADE_INSUFICIENTE','FOTO_NAO_PROVA_MOVIMENTO','REVISAR_ACAO_ESPECIFICA','JANELA_INSUFICIENTE','JANELA_FORA_ORIGEM','ATLAS_SEM_VINCULO_GEOGRAFICO','ATLAS_SEM_COMPROVANTE','ATLAS_RELEVO_SEM_PROVA','ATLAS_TEMPO_OU_REPETICAO','COMPLEMENTO_NAO_VALIDADO','CORE_UNVERIFIED','PROCEDENCIA_PENDENTE_COMPATIBILIDADE_FILME','EVIDENCIA_INSUFICIENTE','ValueError','KeyError','TypeError','OSError'))

def brief_ids():
    c=next(c for c in json.loads((ROOT/'benchmarks/e405/validacao_integral_nova.json').read_text())['cases'] if c['id']=='tibete_avioes')
    p=c['editorial_asset_first'];m={**p.get('review_units',{}),**p.get('complement_units',{})}
    return set(m),set(m.values())|set(p['core_units']),m

def compactar(audit,gaps,gate,props,geometry):
    needs,units,m=brief_ids()
    rows=[];shots=props.get('shots',[]);geom={x['id']:x for x in geometry.get('scenes',[])}
    for pos,s in enumerate(shots,1):
        r=geom.get(s.get('id'),{});fails=[enum(x,FAILURES) for x in r.get('failures',[])]
        if not fails:continue
        sid=s.get('id');area=number(r.get('min_area'))
        rows.append({'scene':pos,'need':sid if sid in needs else None,'unit':m.get(sid),
                     'type':enum(s.get('type'),frozenset(('photo','video','animation_clip','atlas_map'))),
                     'area':round(area,3) if area is not None and 0<=area<=1 else None,
                     'observed_roi':bool(s.get('documentary_roi_points') or s.get('photo_crop_preview')),
                     'integral_required':s.get('documentary_integral_required') is True,'failures':fails})
    missing=[k for k in audit.get('missing_core_units',[]) if k in units]
    details=[]
    for it in gaps.get('itens',[]):
        k=it.get('unidade')
        if k not in units:continue
        ns=it.get('necessidades',[])
        details.append({'unit':k,'central':it.get('central') is True,'reason':enum(it.get('motivo'),DIAG),
                        'registered_needs':[n for n in ns if n in needs],'other_needs':sum(n not in needs for n in ns)})
    codes=Counter()
    def walk(v):
        if isinstance(v,dict):
            x=v.get('motivo')
            if isinstance(x,str) and x in REJECT:codes[x]+=1
            for q in v.values():walk(q)
        elif isinstance(v,list):
            for q in v:walk(q)
    walk(gate.get('lacunas',[]));walk(gate.get('diagnostico_direcao',{}))
    return {'missing_core_units':missing,'recovery':details,'blocked_scenes':rows,'rejection_mentions':dict(codes),
            'capacity_s':number(gate.get('capacidade_s')),'reason':enum(gate.get('motivo'),REASONS),
            'registered_units_reported':len(details),'unknown_missing_units':sum(k not in units for k in audit.get('missing_core_units',[]))}

def main():
    from scripts import cofre_release_resiliente as C
    C.confirmar_cofre(C.invoke,time.sleep)
    r=C.exact_release(TAG,C.invoke,time.sleep)
    if not r or r.get('draft') is not True or r.get('tag_name')!=TAG:raise ValueError('E408-DETAIL-RELEASE')
    rows=[a for a in r.get('assets',[]) if a.get('name')=='e408-private-stills.zip']
    if len(rows)!=1:raise ValueError('E408-DETAIL-ASSET')
    a=rows[0]
    if type(a.get('size')) is not int or not 0<a['size']<=250_000_000 or not re.fullmatch('sha256:[0-9a-f]{64}',a.get('digest') or ''):raise ValueError('E408-DETAIL-METADATA')
    with tempfile.TemporaryDirectory() as tmp:
        ret=subprocess.run(['gh','release','download',TAG,'--repo',C.REPO,'--pattern','e408-private-stills.zip','--dir',tmp],capture_output=True,timeout=180)
        if ret.returncode:raise ValueError('E408-DETAIL-DOWNLOAD')
        p=Path(tmp)/'e408-private-stills.zip'
        with p.open('rb') as f:h=hashlib.file_digest(f,'sha256').hexdigest()
        if p.stat().st_size!=a['size'] or 'sha256:'+h!=a['digest']:raise ValueError('E408-DETAIL-HASH')
        with zipfile.ZipFile(p) as z:
            def load(n):
                infos=[i for i in z.infolist() if i.filename==n]
                if len(infos)!=1 or infos[0].file_size>25_000_000:raise ValueError('E408-DETAIL-JSON')
                return json.loads(z.read(infos[0]))
            summary=load('proof-summary.json')
            if summary.get('source_run')!=48637421190 or summary.get('source_commit')!='33a6ceeb21a3' or summary.get('publish') is not False:raise ValueError('E408-DETAIL-SOURCE')
            out=compactar(load('replan/plano-adaptativo-e405.json'),load('replan/lacunas-recuperacao-e405.json'),
                         load('replan/integral.json'),load('old-cut/props.json'),load('old-cut/e408-preflight-visual.json'))
            print('E408 targeted diagnostic: '+json.dumps(out,ensure_ascii=True),flush=True)
if __name__=='__main__':main()
