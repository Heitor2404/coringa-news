"""Replay archived originals to generate reviewable, action-bound observation packets.
Generic data-driven intake for private evidence; no origin requests or acceptance."""
import base64,hashlib,json,math,subprocess,sys
from pathlib import Path
from PIL import Image,ImageDraw
from scripts import qa_clean_compositor_e4022 as Q
from scripts.qa_e4024_mixed import acquire
from scripts.qa_documentario_geografia_e219 import frame,probe
from src.v4.formatos import direcao_eventos as D, amostragem_documental as A
ROOT=Path('qa_archive_review')
def write(path,value):path.write_text(json.dumps(value,ensure_ascii=False,indent=2))
def license_from_receipt(receipt):
    """Accept both historical intake and E246 receipt shapes; never infer rights."""
    labels=[receipt[k] for k in ('license','license_declared') if k in receipt]
    nested=(receipt.get('receipt') or {}).get('licenca_declarada')
    if nested is not None:labels.append(nested)
    if not labels or any(not isinstance(v,str) or not v.strip() for v in labels):
        raise ValueError('ARCHIVE_LICENSE_MISSING')
    if len({v.strip().casefold() for v in labels})!=1:
        raise ValueError('ARCHIVE_LICENSE_CONFLICT')
    return labels[0]

def compact_scan(scan):
    return {k:scan[k] for k in ('modo','fps','planos','transicoes','maior_lacuna_s','duracao_varrida_s')} | {
        'tempos_cortes':[q['t'] for q in scan['pares'] if q.get('corte') or q.get('corte_inferido')]}

def main():
    spec=json.loads(Path(sys.argv[1]).read_text())
    if spec.get('publish') is not False:raise ValueError('ARCHIVE_PRIVATE_ONLY')
    ROOT.mkdir(exist_ok=True)
    if Q.gh('api','repos/'+Q.COFRE,'--jq','.private and (.id == 1454059520)')!='true':raise ValueError('ARCHIVE_PRIVATE_REPO')
    assets=[];ids=set();checks=[]
    for a in spec['assets']:
        receipt=Q.read(a['folder'],'acquisition.json')
        assert receipt['sha256']==a['sha256'] and receipt['decode'] is True and not receipt['errors'] and receipt.get('publish') is False
        license=license_from_receipt(receipt)
        p=acquire(a['folder'],a['filename'],a['sha256'],Path('stage_documental/archive-review')/a['id'])
        assert p.stat().st_size==receipt['bytes']
        w,h,d=probe(p);assert [w,h]==receipt['dimensions'] and abs(d-receipt['duration_s'])<.1
        subprocess.run(['ffmpeg','-v','error','-xerror','-i',str(p),'-map','0:v:0','-f','null','-'],check=True)
        scan=A.varrer(p,d,largura_origem=w,altura_origem=h)
        if not scan:raise ValueError('ARCHIVE_SCAN_UNAVAILABLE')
        temporal=compact_scan(scan)
        for win in a['windows']:
            cid=win['id'];s=win['start'];span=win['duration']
            if cid in ids or not 1.4<=span<=8 or s<0 or s+span>d:raise ValueError('ARCHIVE_WINDOW')
            ids.add(cid)
            continuity=A.continuidade_janela(scan,s,span)
            alternatives=[]
            if continuity['estado']=='CORTE_OU_TRANSICAO':
                for left,right in scan['planos']:
                    lo=max(s,left+.25);hi=min(s+span,right-.25)
                    if hi-lo>=1.4 and A.continuidade_janela(scan,lo,hi-lo)['estado']=='SEM_CORTE_DETECTADO':
                        alternatives.append({'start':round(lo,3),'duration':round(hi-lo,3),'requires_new_semantic_review':True})
            checks.append({'id':cid,'continuity':continuity,'alternatives':alternatives})
            fractions=(.12,.5,.86)
            frames=[frame(p,s+span*f,width=640) for f in fractions]
            packet=D.pacote_observacao({'expected_sha256':a['sha256'],'duration_s':d},s,span,frames,fato_id=win['fact_id'],necessidade=win['need'],fracoes=fractions)
            diagnostic=D.diagnosticar_janela(frames)
            board=Image.new('RGB',(960,4*206),'#161616');draw=ImageDraw.Draw(board)
            dense=[round(s+span*(i+.5)/9,6) for i in range(9)]
            samples=[(s+span*f,im,'P') for f,im in zip(fractions,frames)]+[(v,frame(p,v,width=640),'S') for v in dense]
            for i,(v,im,kind) in enumerate(samples):
                im=im.copy().convert('RGB');im.thumbnail((320,180))
                x=i%3*320;y=i//3*206;board.paste(im,(x+(320-im.width)//2,y))
                draw.text((x+5,y+183),f'{kind} {v:.3f}s',fill='white')
            jpg=ROOT/(cid+'.jpg');board.save(jpg,quality=87)
            write(ROOT/(cid+'-envelope.json'),{'mime':'image/jpeg','base64':base64.b64encode(jpg.read_bytes()).decode()})
            write(ROOT/(cid+'-packet.json'),{'publish':False,'asset_id':a['id'],'page':receipt['page'],'credit':receipt['credit'],'license':license,'rights_status':'REVIEW_PENDING','packet':packet,'continuity':continuity,'temporal_scan':temporal,'need_id':win.get('need_id'),'acquisition_sha256':a['sha256'],'diagnostic':diagnostic,'dense_sample_times':dense,'continuous_playback_reviewed':False,'accepted':False})
        assets.append({'id':a['id'],'sha256':a['sha256'],'dimensions':[w,h],'duration_s':d,'windows':len(a['windows'])})
    write(ROOT/'summary.json',{'publish':False,'assets':assets,'windows':len(ids),'origin_http':0,'accepted_windows':0,'continuity_checks':checks,'status':'PENDING_SEMANTIC_REVIEW'})
if __name__=='__main__':main()
