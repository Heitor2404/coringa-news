"""Repeat failing control without relaxing DINO, plus independent unseen controls."""
import json,sys,time,tempfile,urllib.request
from pathlib import Path
from PIL import Image
from scripts.visual_recovery_mp4 import decode
from src.v4.visual_models_e412 import LocalVisual,CorroboratedDetector,observed_track
from src.v4.camera_reframe_e412 import plan_vertical

def run(out):
    out=Path(out);out.mkdir(parents=True,exist_ok=False)
    from skimage import data as images
    t=time.monotonic()
    dino=LocalVisual("dino");sig=LocalVisual("siglip")
    report={"status":"PENDING_REPRESENTATIVE_VALIDATION","dino_revision":dino.revision,"siglip_revision":sig.revision,"controls":[],"coverage_credit":False,"publish":False}
    def save():
        (out/"report.json").write_text(json.dumps(report,indent=2))
    def control(name,im,target,others,expected):
        gate=CorroboratedDetector(dino,sig,target,others)
        rows=gate.detect(im,target)
        row={"control":name,"target":target,"expected":expected,"pass":bool(rows)==expected,**gate.last}
        report["controls"].append(row);save()
        return rows
    with tempfile.TemporaryDirectory() as d:
        p=Path(d)/"flower.mp4"
        with urllib.request.urlopen("https://mdn.github.io/shared-assets/videos/flower.mp4",timeout=30) as r:b=r.read(8*1024*1024+1)
        if len(b)>8*1024*1024:raise ValueError("SOURCE_LIMIT")
        p.write_bytes(b);decode(p,Path(d)/"frames",33,True)
        frames=[Image.open(f).convert("RGB") for f in sorted((Path(d)/"frames").glob("*.png"))[::8]]
        for i,im in enumerate(frames):
            control("flower:"+str(i),im,"flower",["airplane","power plant"],True)
            control("flower:"+str(i),im,"airplane",["flower","power plant"],False)
        # Track only candidates surviving independent verification.
        from PIL import ImageDraw
        gate=CorroboratedDetector(dino,sig,"flower",["airplane","power plant"])
        track=observed_track(frames,gate,"flower");report["track"]=track
        if track:
            report["native_crop"]=plan_vertical(*frames[0].size,track)
            sheet=Image.new("RGB",(frames[0].width,frames[0].height*len(frames)))
            for i,(im,[box]) in enumerate(zip(frames,track)):
                draw=ImageDraw.Draw(im);draw.rectangle(tuple(int(v*(im.width if j%2==0 else im.height)) for j,v in enumerate(box)),outline="yellow",width=5)
                sheet.paste(im,(0,i*im.height))
            sheet.save(out/"tracking.jpg")
        save()
    # Different real photos; not the calibration video. No positive evidence credit.
    for name,array,target,negative,other in [
        ("astronaut",images.astronaut(),"astronaut","cat","cup of coffee"),
        ("coffee",images.coffee(),"cup of coffee","airplane","cat"),
        ("cat",images.chelsea(),"cat","astronaut","cup of coffee")]:
        im=Image.fromarray(array).convert("RGB")
        control(name,im,target,[negative,other],True)
        control(name,im,negative,[target,other],False)
    controls=report["controls"]
    report.update(elapsed_s=time.monotonic()-t,passed=sum(r["pass"] for r in controls),total=len(controls),false_positive=sum(not r["expected"] and not r["pass"] for r in controls),false_negative=sum(r["expected"] and not r["pass"] for r in controls))
    save()
    print("E412_CORROBORATION",json.dumps({k:v for k,v in report.items() if k!="controls"}),flush=True)
    if not all(r["pass"] for r in controls) or not report.get("track"):raise ValueError("CONTROL_NOT_PASSED")
if __name__=="__main__":run(sys.argv[1])
