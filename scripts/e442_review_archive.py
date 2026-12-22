"""Recover the exact factual vector review and opening diagnosis, with no inference."""
import hashlib,json,sys,zipfile
from pathlib import Path

TAG='review-e442-exact-review-50324394299-1'
PINNED={'e440.zip':'bcdebc3f7cdb89dbb742693c5e20efb61b7c5a1eb4151970ee68ccaa05e23bbb',
        'e441.zip':'40ef3d7f173662cd86703170c8536b922d94ece31f08e95774dcfc51bc44802d'}
def read_member(folder,name,member):
    p=Path(folder)/name
    if hashlib.sha256(p.read_bytes()).hexdigest()!=PINNED[name]:raise ValueError('E442_ARCHIVE_HASH')
    with zipfile.ZipFile(p) as z:
        names=[n for n in z.namelist() if n==member or n.endswith('/'+member)]
        if len(names)!=1:raise ValueError('E442_ARCHIVE_MEMBER')
        if z.getinfo(names[0]).file_size>4_000_000:raise ValueError('E442_ARCHIVE_LIMIT')
        return json.loads(z.read(names[0]))

def verify(folder):
    old=read_member(folder,'e440.zip','e440-review.json')
    replay=read_member(folder,'e441.zip','e440-review.json')
    plan=read_member(folder,'e441.zip','plano-adaptativo-e405.json')
    for k in ('scopes','factual_receipt_sha256','weights_sha256','reviews','accepted_private'):
        if old[k]!=replay[k]:raise ValueError('E442_REPLAY_DIVERGENCE '+k)
    if old.get('publish') is not False or replay.get('coverage_credit') is not False or replay.get('model_calls')!=0:raise ValueError('E442_REPLAY_SCOPE')
    opening=plan['opening_diagnostic_e441']
    return old,{'publish':False,'coverage_credit':False,'source_run':50324394299,
        'reviewed_units':old['accepted_private'],'opening':opening,'missing_core':plan['missing_core_units'],
        'reason':plan['reason'],'minimum_s':60,'voice_authorized':False}

def recover(folder):
    from scripts.restaurar_geometria_e436 import transport
    root=Path(folder);root.mkdir(parents=True,exist_ok=True)
    t=None
    for name in PINNED:
        p=root/name
        if not p.exists():
            if t is None:t=transport(TAG)
            t.baixar(name,p)
    return verify(root)[0]

if __name__=='__main__':
    root=Path(sys.argv[1])
    _,handoff=verify(root)
    (root/'opening-handoff.json').write_text(json.dumps(handoff,indent=2,ensure_ascii=False))
    print('E442_ARCHIVE_VERIFIED',json.dumps(handoff,ensure_ascii=False),flush=True)
