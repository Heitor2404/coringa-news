"""Restore owner-approved geometry. Authenticate clean source, not publication."""
import base64,hashlib,json
from pathlib import Path
from scripts import qa_exatas_e4013 as Q
ROOT=Path('qa_clean_e402')
def main():
    Q.ROOT=ROOT;Q.main()
    p=json.loads((ROOT/'props.json').read_text())
    assert p['clean'] is True and p['referenceLayout'] is True and not p.get('hero') and not p.get('expanded')
    rows=json.loads((ROOT/'projection.json').read_text())['frames']
    qa=json.loads((ROOT/'qa.json').read_text())
    case=p['plan']['kind']
    if case=='dna':
        overview=[r['overviewBounds'] for r in rows if r['frame']<144]
        assert len(overview)==144 and all(r['stageH']==1280 for r in rows)
        heights=[b[3]-b[1] for b in overview]
        assert min(heights)>=650 and max(heights)<1280
        geometry={'canvas':[0,0,720,1280],'overview_height_px':[min(heights),max(heights)],'focus_pair_px':[min(r['pairSpan'] for r in rows if r['frame']>=179),max(r['pairSpan'] for r in rows if r['frame']>=179)],'caption_overlay_allowed':True,'critical_roi_review':'PENDING'}
    else:
        geometry={'panel':[36,329,684,889],'curve_baselines':[430,590,780],'caption_overlay_allowed':True}
    proof={'schema':'coringa.clean.reference.private.v1','publish':False,'sha256':qa['sha256'],'frames':240,'fps':30,'dimensions':[720,1280],'technical_gate':True,'editorial_text_baked':False,'geometry':geometry,'visual_approval':'PENDING','reference_owner':'2026-11-30; visual geometry only'}
    (ROOT/'reference-proof.json').write_text(json.dumps(proof,indent=2))
    f=ROOT/'portrait-contact.jpg';b=f.read_bytes()
    (ROOT/'contact-envelope.json').write_text(json.dumps({'mime':'image/jpeg','base64':base64.b64encode(b).decode(),'sha256':hashlib.sha256(b).hexdigest()}))
if __name__=='__main__':main()
