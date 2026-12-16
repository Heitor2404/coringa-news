"""Bounded CPU real footage visual pilot: positive/negative subject and tracking."""
import json,sys,time,tempfile,urllib.request
from pathlib import Path
from PIL import Image
from scripts.visual_recovery_mp4 import decode
from src.v4.visual_models_e412 import LocalVisual,observed_track
from src.v4.camera_reframe_e412 import plan_vertical

def run(out):
    out=Path(out);out.mkdir(parents=True,exist_ok=False)
    with tempfile.TemporaryDirectory() as d:
        p=Path(d)/"flower.mp4"
        with urllib.request.urlopen("https://mdn.github.io/shared-assets/videos/flower.mp4",timeout=30) as r:data=r.read(8*1024*1024+1)
        if len(data)>8*1024*1024:raise ValueError("SOURCE_LIMIT")
        p.write_bytes(data);decode(p,Path(d)/"frames",33,True)
        files=sorted((Path(d)/"frames").glob("*.png"))[::8]
        frames=[Image.open(f).convert("RGB") for f in files]
        start=time.monotonic();dino=LocalVisual("dino")
        pos=[dino.detect(im,"flower") for im in frames];neg=[dino.detect(im,"airplane") for im in frames]
        track=observed_track(frames,dino,"flower")
        dino_s=time.monotonic()-start;rev=dino.revision
        (out/"dino-partial.json").write_text(json.dumps({"revision":rev,"positive_boxes":pos,"negative_boxes":neg,"track":track,"elapsed_s":dino_s,"coverage_credit":False},indent=2))
        del dino
        start=time.monotonic();sig=LocalVisual("siglip")
        scores=sig.rank(frames,["a close up photo of a flower","a photo of an airplane","a photo of a power plant"])
        result={"status":"PENDING_REPRESENTATIVE_VALIDATION","source":"MDN flower.mp4","dino_revision":rev,"siglip_revision":sig.revision,"positive_boxes":pos,"negative_boxes":neg,"track":track,"siglip_scores":scores,"dino_s":dino_s,"siglip_s":time.monotonic()-start,"coverage_credit":False,"publish":False}
        if track:
            result["native_crop"]=plan_vertical(*frames[0].size,track)
            from PIL import ImageDraw
            sheet=Image.new("RGB",(frames[0].width,frames[0].height*len(frames)))
            for i,(im,[box]) in enumerate(zip(frames,track)):
                draw=ImageDraw.Draw(im);draw.rectangle(tuple(int(v*(im.width if j%2==0 else im.height)) for j,v in enumerate(box)),outline="yellow",width=5)
                sheet.paste(im,(0,i*im.height))
            sheet.save(out/"tracking.jpg")
        (out/"report.json").write_text(json.dumps(result,indent=2));print("E412_VISUAL_MODELS",json.dumps(result),flush=True)
        if not any(pos) or any(neg) or not all(row[0]>max(row[1:]) for row in scores):raise ValueError("CONTROL_NOT_PASSED")

if __name__=="__main__":run(sys.argv[1])
