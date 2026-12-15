"""Render reusable locator motion with an actual moving, source-verified map.
Prototype only: no documentary delivery, no TTS, no semantic coverage.
"""
import hashlib,json,math,subprocess
from pathlib import Path
from PIL import Image,ImageChops,ImageStat
from scripts import qa_e409_localizadores as L

FPS=30
FRAMES=120
CAMERA_END=42
def ease(t):
    t=max(0,min(1,t))
    return t*t*(3-2*t)

def camera(spec,base,i):
    _,_,bounds=base
    final,_=L.viewport(spec['points'],bounds,spec['min_width_deg'])
    width=(final[2]-final[0])*360
    # Keep all points in the geographic viewport and stay inside the real
    # raster. Never move to a larger extent than its own Mercator limits.
    west,south,east,north=bounds
    max_width=min(east-west,(L.merc(south)-L.merc(north))*360*L.W/L.PANEL_H)
    start=min(max_width-1e-5,width*1.18)
    if start<width:raise ValueError('E409-LOCATOR-CAMERA-ROOM')
    w=start+(width-start)*ease(i/CAMERA_END)
    return L.viewport(spec['points'],bounds,w)

def diff(a,b):
    return sum(ImageStat.Stat(ImageChops.difference(a,b)).mean)/3

def render(spec,out):
    base=L.image_base(spec)
    p=out/(spec['id']+'.mp4')
    args=['ffmpeg','-v','error','-y','-f','rawvideo','-pixel_format','rgb24','-video_size',f'{L.W}x{L.H}','-framerate',str(FPS),'-i','-','-an','-c:v','libx264','-preset','fast','-crf','19','-pix_fmt','yuv420p',str(p)]
    samples={};scales=[];widths=[];last=None
    proc=subprocess.Popen(args,stdin=subprocess.PIPE)
    try:
        for i in range(FRAMES):
            box,pixels=camera(spec,base,i)
            widths.append(box[2]-box[0])
            # Reveal markers only after the camera settles, avoiding label
            # repositioning and making each reveal a separate visual action.
            t=(i-CAMERA_END)/FPS
            im,receipt=L.frame(spec,base,box,pixels,t)
            scales.append(receipt['native_scale'])
            if i in (0,21,42,57,72,87,119):
                samples[i]=im.crop((0,L.TOP,L.W,L.BOTTOM)).resize((180,210))
            if i==119:im.save(out/(spec['id']+'-final.png'));last=receipt
            proc.stdin.write(im.tobytes())
    finally:
        proc.stdin.close()
        rc=proc.wait(timeout=90)
    if rc or not p.is_file():raise ValueError('E409-LOCATOR-ENCODE')
    cam=diff(samples[0],samples[42])
    reveals=[round(diff(samples[a],samples[b]),4) for a,b in ((42,57),(57,72),(72,87),(87,119))]
    if cam<.25 or not any(x>.02 for x in reveals) or last['labels']!=len(spec['points']) or max(scales)>1.25:
        raise ValueError('E409-LOCATOR-MOTION-INSUFFICIENT')
    if any(b>a+1e-8 for a,b in zip(widths,widths[1:])):raise ValueError('E409-CAMERA-NONMONOTONIC')
    info=json.loads(subprocess.check_output(['ffprobe','-v','error','-select_streams','v:0','-show_entries','stream=width,height,nb_frames,r_frame_rate','-of','json',str(p)],text=True))['streams'][0]
    if (info['width'],info['height'],int(info['nb_frames']),info['r_frame_rate'])!=(L.W,L.H,FRAMES,'30/1'):raise ValueError('E409-LOCATOR-VIDEO-SHAPE')
    return {'id':spec['id'],'need':spec['need'],'status':'MOTION_PROTOTYPE_PASS','coverage_credit':False,'publish':False,'frames':FRAMES,
            'dimensions':[L.W,L.H],'duration_s':FRAMES/FPS,'max_native_scale':max(scales),'camera_change':round(cam,4),'reveal_changes':reveals,
            'sha256':hashlib.sha256(p.read_bytes()).hexdigest(),'source_sha256':base[1]['sha256'],'label_count':last['labels'],
            'scope':'LOCATOR_NOT_PROPAGATION_OR_CURRENT_BOUNDARY','visual_approval':'PENDING'}
def main():
    q=json.loads(Path('benchmarks/e409/localizadores_comerciais_20261214.json').read_text())
    if q.get('publish') is not False or q.get('coverage_credit') is not False:raise ValueError('E409-SCOPE')
    out=Path('stage_documental/e409-locator-motion');out.mkdir(parents=True,exist_ok=True)
    rows=[];failures=[]
    for spec in q['cases']:
        try:
            rec=render(spec,out);rows.append(rec)
            print('E409 MAP MOTION '+json.dumps(rec,ensure_ascii=True),flush=True)
        except (ValueError,RuntimeError,OSError,subprocess.SubprocessError) as exc:
            # Preserve completed evidence but never archive a partially
            # rendered clip as a pass or declare the batch successful.
            for p in (out/(spec['id']+'.mp4'),out/(spec['id']+'-final.png')):p.unlink(missing_ok=True)
            failures.append({'id':spec['id'],'error':str(exc)[:160]})
            print('E409 MAP BLOCKED '+json.dumps(failures[-1]),flush=True)
        (out/'receipt.json').write_text(json.dumps({'publish':False,'coverage_credit':False,'proofs':rows,'failures':failures},indent=2))
    if failures:raise SystemExit(1)
if __name__=='__main__':main()
