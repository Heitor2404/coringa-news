"""Read-only verification of both real E416/E417 videos with E418.
No new render, GPU, AI or publication. Do not turn technical PASS into art PASS.
"""
import json,sys
from pathlib import Path
from scripts import media_contract_e418 as M
from scripts.qa_recuperar_cofre_e405 import LeituraExata,TransporteHistorico,C
from scripts.retomar_lancamento_e406 import localizar_por_tag
from scripts.e417_reflow import TAG,VIDEO_SHA,PROPS_SHA
FIXED='review-e417-reflow-50120904909-1'
FIXED_SHA='e2a293acb1ba1e54fa84982ef8ccc82aef9628efae28f1bdbeee54642a5ca023'

def run(root):
    root=Path(root);root.mkdir(parents=True,exist_ok=False)
    report={'publish':False,'art_approval':False,'status':'RESTORING_EXACT_ARCHIVES','cost_usd':0}
    def save():
        (root/'status.json').write_text(json.dumps(report,indent=2));print('E418_REAL_AUDIT',json.dumps(report),flush=True)
    save()
    c=LeituraExata();m=c.get('/repos/'+C.REPO)
    if m.get('private') is not True or m.get('id')!=1454059520:raise ValueError('E418_PRIVATE_VAULT')
    def restore(tag,n,d):
        return TransporteHistorico(c,localizar_por_tag(c,tag,paginas=10),tag).baixar(n,root/d)
    p=restore(TAG,'props.json','props.json');a=restore(TAG,'filme.mp4','original.mp4')
    b=restore(FIXED,'candidate.mp4','candidate.mp4');s=restore(FIXED,'status.json','prior-status.json')
    prior=json.loads(s.read_text())
    if (M.digest(p),M.digest(a),M.digest(b))!=(PROPS_SHA,VIDEO_SHA,FIXED_SHA) or prior.get('publish') is not False or prior.get('approved') is not False or prior.get('candidate_sha256')!=FIXED_SHA:raise ValueError('E418_ARCHIVE_BINDING')
    props=json.loads(p.read_text());frames=M.timeline(props['shots'],props['duracao'])[-1][2]
    report.update(status='VERIFYING_ORIGINAL',remaining_art_errors=prior['remaining_errors']);save()
    try:
        # Historical input is assessed independently of the current encoder.
        # It still must have all frames and correct timing; incompatible pixel
        # formats are disclosed as legacy, never accepted for final output.
        report['original']=M.verify(a,frames,strict_sar=False,archive_only=True)
        report['status']='VERIFYING_CANDIDATE';save()
        report['candidate']=M.verify(b,frames)
        report['status']='REAL_ARCHIVED_MEDIA_CONTRACT_PASS' if report['original']['status']=='PASS' else 'REAL_TIMELINE_PASS_LEGACY_ORIGINAL_CANDIDATE_FORMAT_PASS'
        save()
    except Exception as exc:
        report.update(status='MEDIA_CONTRACT_FAILED',error=str(exc));save();raise
if __name__=='__main__':run(sys.argv[1])
