"""Authenticate the last directed recovery and make its approved originals replayable.
Read-only vault access, no origin acquisition, provider, narration or renderer.
"""
import hashlib,json,os,re,zipfile
from pathlib import Path,PurePosixPath
from scripts import qa_e409_lote_dirigido as D
from scripts import qa_e409_instalacao_real as M
from scripts.qa_recuperar_cofre_e405 import LeituraExata,C

RELEASE=482488545
TAG='review-e409-directed-49427933171-1'
ASSET=882468204
SHA='916467449fee85cba490d75cf23a6b9042b639c3df1a288c5cd8ad655dc30106'
SIZE=6465939

def restore_archive(archive,root=D.OUT):
    root=Path(root)
    with zipfile.ZipFile(archive) as z:
        files=z.infolist()
        if len(files)>100 or sum(i.file_size for i in files)>125_000_000:
            raise ValueError('E409-RECOVERY-ARCHIVE-LIMIT')
        names={i.filename:i for i in files}
        if len(names)!=len(files):raise ValueError('E409-RECOVERY-DUPLICATE')
        def get(name,limit):
            i=names.get(name)
            if not i or i.is_dir() or not 0<i.file_size<=limit:
                raise ValueError('E409-RECOVERY-MEMBER')
            return z.read(i)
        raw={n:get(n,10_000_000) for n in ('acquisition.json','review.json')}
        a,q=(json.loads(raw[n]) for n in ('acquisition.json','review.json'))
        binding=a.get('base_report_sha256')
        if (a.get('publish') is not False or q.get('publish') is not False
                or not isinstance(binding,str) or not re.fullmatch('[0-9a-f]{64}',binding)
                or q.get('base_report_sha256')!=binding
                or q.get('calls')!=2 or q.get('stopped') is not True):
            raise ValueError('E409-RECOVERY-REPORT')
        valid=[x for x in a['rows'] if x['status']=='BYTES_VERIFIED_SEMANTICS_PENDING']
        approved=[e for e in q['events'] if e['status']=='PERTINENTE_PRIVADO']
        if len(valid)!=2 or len(approved)!=1:raise ValueError('E409-RECOVERY-COUNTS')
        originals={}
        def key(c):
            return (c.get('source_id'),c.get('fonte'),(c.get('aquisicao') or {}).get('sha256'))
        for row in valid:
            c=row['candidate']; sha=c['aquisicao']['sha256']
            p=Path(c['local_source'])
            try:member=p.relative_to(D.OUT).as_posix()
            except ValueError:raise ValueError('E409-RECOVERY-PATH') from None
            parts=PurePosixPath(member).parts
            if len(parts)<2 or parts[0]!='originais' or '..' in parts or '\\' in member:
                raise ValueError('E409-RECOVERY-PATH')
            data=get(member,120_000_000)
            if hashlib.sha256(data).hexdigest()!=sha:raise ValueError('E409-RECOVERY-HASH')
            originals[member]=data
        for e in approved:
            if not any(row['need']==e['need'] and key(row['candidate'])==key(e['candidate'])
                       and row['candidate']['local_source']==e['candidate']['local_source'] for row in valid):
                raise ValueError('E409-RECOVERY-APPROVAL-BINDING')
        for name,data in {**raw,**originals}.items():
            p=root/name
            if not p.resolve().is_relative_to(root.resolve()):raise ValueError('E409-RECOVERY-PATH')
            if p.exists() and p.read_bytes()!=data:raise ValueError('E409-RECOVERY-OVERWRITE')
            p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(data)
        return {'verified_originals':len(valid),'approved':len(approved),'calls':q['calls'],
                'stopped':q['stopped'],'rows':[{'need':x['need'],'status':x['status']} for x in a['rows']],
                'review':[{'need':x['need'],'status':x['status'],'reason_type':x.get('reason')} for x in q['events']],
                'approved_need':approved[0]['need'],'publish':False}

def restore():
    import tempfile
    M.guard()
    client=LeituraExata()
    meta=client.get('/repos/'+C.REPO)
    if meta.get('private') is not True or meta.get('id')!=1454059520:
        raise ValueError('E409-RECOVERY-PRIVATE')
    rel=client.get(f'/repos/{C.REPO}/releases/{RELEASE}')
    if rel.get('id')!=RELEASE or rel.get('tag_name')!=TAG or rel.get('draft') is not True:
        raise ValueError('E409-RECOVERY-RELEASE')
    assets=[a for a in rel['assets'] if a.get('id')==ASSET and a.get('name')=='directed-private.zip']
    if len(assets)!=1 or assets[0].get('digest')!='sha256:'+SHA or assets[0].get('size')!=SIZE:
        raise ValueError('E409-RECOVERY-ASSET')
    with tempfile.TemporaryDirectory() as tmp:
        p=Path(tmp)/'directed.zip';client.asset(assets[0],p)
        if hashlib.sha256(p.read_bytes()).hexdigest()!=SHA:raise ValueError('E409-RECOVERY-ARCHIVE-SHA')
        return restore_archive(p)

def replay(stage):
    """Use as extra= in the offline lab after restoring the same base.
    D.merge revalidates exact base hash, original SHA, license and semantic decision.
    """
    return D.merge(stage)

if __name__=='__main__':
    print('E409 recovered directed checkpoint:',json.dumps(restore(),ensure_ascii=True),flush=True)
