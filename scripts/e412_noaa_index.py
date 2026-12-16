"""Reuse exact acquired NOAA source; find windows and inspect opening slate, no new download."""
import json,sys
from pathlib import Path
from PIL import Image,ImageDraw
from src.v4.visual_models_e412 import LocalVisual,CorroboratedDetector,observed_track
from src.v4.semantic_index_e412 import index_video,select_candidates,extract_frame,sha
from src.v4.camera_reframe_e412 import plan_vertical

LABELS=["a humpback whale at the surface of the ocean","a whale tail rising above the ocean","a whale jumping out of the water","a whale swimming underwater","open sea with no animals","a person or boat on the ocean","a title card with printed text"]
def run(root,out):
    root,out=Path(root),Path(out);out.mkdir(parents=True,exist_ok=False)
    source=root/"noaa-humpbacks.mp4";receipt=json.loads((root/"receipt.json").read_text())
    if receipt.get("sha256")!="d03612c5788a7d72074d2a42b37625499c66da848a8951af3b96c074b68d9212" or sha(source)!=receipt["sha256"]:raise ValueError("NOAA_SOURCE_HASH")
    sig=LocalVisual("siglip");rows=index_video(source,out/"index",LABELS,sig,interval=4,max_frames=80,expected_sha=receipt["sha256"])
    slate=[extract_frame(source,t,out/f"slate-{t}.jpg") for t in (0,1,3,5,8,12)]
    sheet=Image.new("RGB",(640*2,390*3),(20,20,20));d=ImageDraw.Draw(sheet)
    for i,(t,im) in enumerate(zip((0,1,3,5,8,12),slate)):
        x=i%2*640;y=i//2*390;d.text((x+5,y+5),f"{t}s",fill="white");im.thumbnail((640,360));sheet.paste(im,(x,y+25))
    sheet.save(out/"opening-slate.jpg")
    candidates=select_candidates(rows,LABELS,target_count=4,limit=3,min_separation=8)
    dino=LocalVisual("dino");g=CorroboratedDetector(dino,sig,"whale",["boat","ocean without animals","title card"])
    reviewed=[]
    # Dedupe windows across actions; this remains triage, not a claim of behavior.
    for t in sorted({c["t"] for v in candidates.values() for c in v})[:12]:
        if t<12:continue
        times=[t+j*.5 for j in range(-2,3)]
        if times[-1]>=receipt["duration_s"]-.1:continue
        ims=[extract_frame(source,k,out/f"window-{t:.0f}-{j}.jpg") for j,k in enumerate(times)]
        track=observed_track(ims,g,"whale")
        row={"center_s":t,"sample_times":times,"track":track,"coverage_credit":False}
        if track:
            row["crop"]=plan_vertical(receipt["variant"]["width"],receipt["variant"]["height"],track)
            im=ims[2].copy();draw=ImageDraw.Draw(im);x,y,u,v=track[2][0];draw.rectangle((int(x*im.width),int(y*im.height),int(u*im.width),int(v*im.height)),outline="yellow",width=4);im.save(out/f"focus-{t:.0f}.jpg")
        reviewed.append(row)
    report={"status":"INDEXED_PENDING_SLATE_AND_CANONICAL_REVIEW","source_sha256":receipt["sha256"],"sampled_frames":len(rows),"candidate_windows":candidates,"tracked_windows":reviewed,"dino_revision":dino.revision,"siglip_revision":sig.revision,"coverage_credit":False,"publish":False}
    (out/"report.json").write_text(json.dumps(report,indent=2));print("E412_NOAA_INDEX",json.dumps({"sampled_frames":len(rows),"candidates":sum(map(len,candidates.values())),"tracked":sum(bool(x["track"]) for x in reviewed),"coverage_credit":False}),flush=True)
if __name__=="__main__":run(*sys.argv[1:])
