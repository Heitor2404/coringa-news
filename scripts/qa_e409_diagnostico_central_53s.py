"""Read only the exact authenticated 53s laboratory diagnostics; never replan."""
import json,tempfile,zipfile
from pathlib import Path
from scripts.qa_recuperar_cofre_e405 import LeituraExata,C
from scripts.qa_e409_instalacao_real import guard

def main():
    guard();cl=LeituraExata()
    m=cl.get('/repos/'+C.REPO)
    if m.get('private') is not True or m.get('id')!=1454059520:raise ValueError('E409-PRIVATE')
    rel=cl.get('/repos/'+C.REPO+'/releases/482488545')
    if rel.get('id')!=482488545 or rel.get('draft') is not True or rel.get('tag_name')!='review-e409-directed-49427933171-1':
        raise ValueError('E409-RELEASE')
    a=[x for x in rel['assets'] if x['id']==882468205 and x['name']=='e409-integrated-review.zip'
       and x['size']==3345387 and x['digest']=='sha256:2c650569bd798deb7636e6fa5d8bd11b1fdd48b409ecfdfa521c4d6faace818d']
    if len(a)!=1:raise ValueError('E409-ASSET')
    with tempfile.TemporaryDirectory() as tmp:
        p=Path(tmp)/'lab.zip';cl.asset(a[0],p)
        with zipfile.ZipFile(p) as z:
            def get(name):
                n='e409-integrated-lab/'+name
                if n not in z.namelist():return {}
                i=z.getinfo(n)
                if not 0<i.file_size<=15_000_000:raise ValueError('E409-DIAG-LIMIT')
                return json.loads(z.read(i))
            audit=get('replan/plano-adaptativo-e405.json')
            gaps=get('replan/lacunas-recuperacao-e405.json')
            summary=get('lab-summary.json')
            if summary.get('publish') is not False or summary.get('source_run')!=48637421190 or summary.get('replan',{}).get('capacity_s')!=53:
                raise ValueError('E409-DIAG-SCOPE')
            def skipped(a):
                return [{k:x.get(k) for k in ('unit','reason','depends_on')} for x in a.get('skipped_units',[])
                        if isinstance(x,dict) and x.get('unit') in ('f1:2','f2:1','f2:2','f11:1')]
            print('E409 CORE DIAG '+json.dumps({'audit_fields':list(audit),'gap_fields':list(gaps),
              'reason':audit.get('reason'),'f2_skips':skipped(audit),
              'selected_units':audit.get('selected_units'),'reviewed_units':audit.get('reviewed_units'),
              'missing_core_units':audit.get('missing_core_units'),
              'feasible_capacity_s':audit.get('feasible_capacity_s'),
              'verified_capacity_s':audit.get('verified_capacity_s'),
              'diagnostico_unidades':audit.get('diagnostico_unidades')},ensure_ascii=True),flush=True)
if __name__=='__main__':main()
