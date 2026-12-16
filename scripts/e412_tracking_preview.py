"""Real footage proof: reuse index and source, track dense frames and render native camera."""
import json,sys,tempfile,subprocess
from pathlib import Path
from PIL import Image,ImageDraw
from src.v4.semantic_index_e412 import sha
from src.v4.tracking_art_e412 import Sam2Tracker,mask_bbox,camera_route
FPS=16
SOURCE_SHA="d03612c5788a7d72074d2a42b37625499c66da848a8951af3b96c074b68d9212"

def encode(frames,path):
    if not frames:raise ValueError("EMPTY_FRAMES")
    w,h=frames[0].size
    subprocess.run(["ffmpeg","-v","error","-f","rawvideo","-pix_fmt","rgb24","-s",f"{w}x{h}","-r",str(FPS),"-i","pipe:0","-an","-c:v","libx264","-threads","2","-crf","18","-pix_fmt","yuv420p","-movflags","+faststart",str(path)],input=b"".join(im.tobytes() for im in frames),check=True,timeout=90)

def load_frames(src,start,folder):
    folder.mkdir()
    subprocess.run(["ffmpeg","-v","error","-ss",str(start),"-i",str(src),"-vf",f"fps={FPS}","-frames:v","33","-threads","2",str(folder/"%03d.png")],check=True,timeout=45)
    frames=[]
    for p in sorted(folder.glob("*.png")):
        with Image.open(p) as im:frames.append(im.convert("RGB"))
    if len(frames)!=33:raise ValueError("TRACK_SOURCE_WINDOW")
    return frames

def outline(image,box,phase):
    # Brief, anchored emphasis, not a permanent bounding box.
    w,h=image.size;x,y,u,v=box
    if (u-x)*(v-y)>.45 or not .30<=phase<=.70:return image
    im=image.copy();d=ImageDraw.Draw(im)
    a=max(3,round(x*w)-8);b=max(3,round(y*h)-8);c=min(w-4,round(u*w)+8);e=min(h-4,round(v*h)+8)
    if c-a>12 and e-b>12:d.ellipse((a,b,c,e),outline=(255,216,65),width=4)
    return im

def run(source_root,index_root,out):
    source=Path(source_root)/"noaa-humpbacks.mp4";out=Path(out);out.mkdir(parents=True,exist_ok=False)
    idx=json.loads((Path(index_root)/"report.json").read_text())
    if sha(source)!=SOURCE_SHA or idx["source_sha256"]!=SOURCE_SHA:raise ValueError("TRACK_SOURCE_HASH")
    selected=[row for row in idx["tracked_windows"] if row.get("track")]
    if not selected:raise ValueError("NO_TRACKED_WINDOWS")
    report={"source_sha256":SOURCE_SHA,"source_review":"OPENING_SLATE_AND_CANONICAL_REVIEW_PENDING","publish":False,"coverage_credit":False,"windows":[]}
    tracker=Sam2Tracker();report["sam2_revision"]=tracker.revision
    with tempfile.TemporaryDirectory() as tmp:
        for k,row in enumerate(selected[:3]):
            start=row["sample_times"][0]
            anchors={round((t-start)*FPS):box[0] for t,box in zip(row["sample_times"],row["track"],strict=True)}
            frames=load_frames(source,start,Path(tmp)/str(k))
            masks=tracker.track(frames,anchors[0]);boxes=[mask_bbox(m) for m in masks]
            w,h=frames[0].size;route=camera_route(w,h,boxes,anchors)
            result={"start_s":start,"center_s":row["center_s"],"frames":len(frames),"route":route,"dense_boxes":boxes,"anchors":anchors,"coverage_credit":False}
            if route["status"]!="REJECT_TRACK":
                # A source-space inspection video is emitted even if a vertical
                # crop is unsafe. It cannot be mistaken for a completed scene.
                audit=[outline(im,b,i/(len(frames)-1)) for i,(im,b) in enumerate(zip(frames,boxes))]
                encode(audit,out/f"window-{k}-source-audit.mp4")
                if route["status"]=="NATIVE_CROP_PRIVATE_REVIEW":
                    clean=[];emphasis=[]
                    for i,(im,b,crop) in enumerate(zip(frames,boxes,route["crops"],strict=True)):
                        x,y,cw,ch=crop
                        v=im.crop((x,y,x+cw,y+ch)).resize((432,768),Image.Resampling.LANCZOS)
                        clean.append(v)
                        bb=[(b[0]*w-x)/cw,(b[1]*h-y)/ch,(b[2]*w-x)/cw,(b[3]*h-y)/ch]
                        emphasis.append(outline(v,bb,i/(len(frames)-1)))
                    for kind,seq in (("native",clean),("focus",emphasis)):
                        dest=out/f"window-{k}-{kind}-9x16.mp4";encode(seq,dest)
                        result[kind+"_sha256"]=sha(dest)
                    result["preview_only_resolution"]=[432,768]
            report["windows"].append(result)
            (out/"report.json").write_text(json.dumps(report,indent=2))
    counts={s:sum(x["route"]["status"]==s for x in report["windows"]) for s in ("REJECT_TRACK","NEEDS_WAN_OR_INTEGRAL","NATIVE_CROP_PRIVATE_REVIEW")}
    print("E412_DENSE_TRACK",json.dumps({"counts":counts,"sam2_revision":tracker.revision,"coverage_credit":False}),flush=True)
    if counts["REJECT_TRACK"]==len(report["windows"]):raise ValueError("NO_VERIFIED_DENSE_TRACK")
if __name__=="__main__":run(*sys.argv[1:])
