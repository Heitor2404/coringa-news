"""Recover only the failed E254 run's private archives, without origin requests.
Validate exact checkpoint bytes and record absent assets rather than re-acquire.
"""
import json,sys,time,re
from pathlib import Path
from scripts import cofre_release_resiliente as C,recuperar_checkpoints_documentais as R
from scripts.validar_arquivo_documental import validar
from src.v3 import pacote_biblioteca as P

EXPECTED={'estuario':14,'hidro_reversivel':15,'jubartes':14}
RUN=46919749590
# Exact draft IDs independently confirmed by repository API; tag and privacy
# still checked at runtime. Missing case uses catalogue discovery, not guessing.
KNOWN_RELEASES={'estuario':466559267,'hidro_reversivel':466577599}

def recover(case,root):
    root=Path(root);root.mkdir(parents=True,exist_ok=True)
    if case not in EXPECTED:raise ValueError('E405-RECOVERY-CASE')
    meta=R.api('')
    if meta.get('private') is not True or meta.get('id')!=1454059520:raise ValueError('E405-RECOVERY-COFRE')
    tag='review-e254-coverage-'+case.replace('_','-')+f'-{RUN}-1'
    report={'case':case,'source_run':RUN,'tag':tag,'publicar':False,'direitos_aprovados':False,
            'expected_checkpoints':EXPECTED[case],'pacotes':[],'errors':[],'origin_requests':0}
    target=root/'descoberta.json'
    def save():target.write_text(json.dumps(report,ensure_ascii=False,indent=2))
    save()
    if case in KNOWN_RELEASES:
        rel=R.api('/releases/'+str(KNOWN_RELEASES[case]))
        if rel.get('id')!=KNOWN_RELEASES[case] or rel.get('draft') is not True or rel.get('tag_name')!=tag:
            raise ValueError('E405-RECOVERY-RELEASE-SCOPE')
        assets=[]
        for page in range(1,101):
            batch=R.api(f"/releases/{rel['id']}/assets?per_page=100&page={page}")
            if not isinstance(batch,list):raise ValueError('E405-RECOVERY-ASSETS')
            assets.extend(batch)
            if len(batch)<100:break
        else:raise ValueError('E405-RECOVERY-PAGINATION')
        rel={**rel,'assets':assets}
    else:
        rel=C.find_recent(tag,C.invoke,time.sleep,pages=12)
    if rel is None:
        report['errors'].append('RELEASE_NOT_VISIBLE');save();return report
    assets=rel['assets'];names=[a.get('name') for a in assets]
    if len(set(names))!=len(names):raise ValueError('E405-RECOVERY-DUPLICATE')
    byname={a['name']:a for a in assets}
    zips=[a for a in assets if re.fullmatch(r'cm-[0-9a-f]{12}\.zip',a['name'])]
    report.update(release_id=rel['id'],asset_count=len(assets),checkpoint_count=len(zips),
                  assets=[{k:a.get(k) for k in ('name','size','digest')} for a in assets])
    if len(zips)!=EXPECTED[case]:report['errors'].append('CHECKPOINT_COUNT_MISMATCH')
    if 'manifesto-revisoes.jsonl' not in byname:
        report['errors'].append('MISSING_MANIFEST');save();return report
    folder=root/tag
    save()
    try:manifest=R.verified_download(tag,byname['manifesto-revisoes.jsonl'],folder)
    except Exception as exc:
        report['errors'].append('MANIFEST_DOWNLOAD:'+type(exc).__name__+':'+str(exc)[:150]);save();return report
    for a in zips:
        try:
            p=R.verified_download(tag,a,folder)
            validar([manifest,p])
            dest=P.extrair_checkpoint(p,folder/p.stem,expected_sha256=a['digest'][7:])
            report['pacotes'].append(str(dest))
        except Exception as exc:report['errors'].append(a['name']+':'+type(exc).__name__+':'+str(exc)[:150])
        save()
    report['verified_checkpoints']=len(report['pacotes'])
    report['checkpoint_recovery_complete']=len(report['pacotes'])==EXPECTED[case] and not report['errors']
    save()
    print('E405 EXACT RECOVERY',case,'assets',len(assets),'checkpoints',len(report['pacotes']),'expected',EXPECTED[case],'errors',report['errors'],flush=True)
    return report

if __name__=='__main__':recover(sys.argv[1],sys.argv[2])
