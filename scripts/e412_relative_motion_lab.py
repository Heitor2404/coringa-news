"""Independent relative-position controls; never grant documentary coverage."""
import hashlib,io,json,os
from pathlib import Path
from scripts.e412_local_vision import LocalVision,PROFILE,MODEL,MODEL_SHA,VISION_SHA

PROMPT="""E412_OBJECTIVE_RELATIVE_POSITION_V2
Observe the three images in chronological order (0, 1, 2).
For each image identify whether the CENTER of the red ball is left of,
aligned with, or right of the CENTER of the blue post.
Return positions in chronological order. Infer the action from the relative
positions, not the absolute displacement on the screen. Use no_crossing
when the ball stays on the same side throughout, even if the camera moves.
Use uncertain if the evidence is unclear. Do not output coordinates.
Explain briefly based only on the visible sequence."""

def fixtures():
    from PIL import Image,ImageDraw
    cases=[
      ("object_crosses_post",[130,300,470],[300]*3,["left","aligned","right"],"left_to_right"),
      ("camera_translation_only",[130,220,310],[300,390,480],["left"]*3,"no_crossing"),
      ("reverse_crossing",[470,300,130],[300]*3,["right","aligned","left"],"right_to_left"),
      ("camera_translation_right",[470,400,330],[300,230,160],["right"]*3,"no_crossing"),
    ]
    for name,balls,posts,positions,action in cases:
        images=[]
        for ball,post in zip(balls,posts):
            im=Image.new("RGB",(640,360),"#eeeeee");draw=ImageDraw.Draw(im)
            for x in range(-200,841,80):
                x+=post-300
                draw.line((x,0,x,360),fill="#bbbbbb",width=2)
            draw.rectangle((post-10,65,post+10,295),fill="#0055cc")
            draw.ellipse((ball-26,154,ball+26,206),fill="#dd2222")
            b=io.BytesIO();im.save(b,format="JPEG",quality=94);images.append(b.getvalue())
        yield name,images,{"positions":positions,"action":action}

def score(response,expected):
    return response.get("positions")==expected["positions"] and response.get("action")==expected["action"]

SHEET_PROMPT="""E412_OBJECTIVE_CONTACT_SHEET_V3
Three panels labeled 0, 1, 2 from top to bottom. In each panel separately,
compare the horizontal center of the red ball to the blue post.
Return left, aligned, right or uncertain in panel order. No action inference."""

def sheet(images):
    from PIL import Image,ImageDraw
    panel=Image.new("RGB",(680,1116),"white")
    draw=ImageDraw.Draw(panel)
    for i,data in enumerate(images):
        with Image.open(io.BytesIO(data)) as im:
            panel.paste(im.convert("RGB"),(40,372*i))
        draw.text((8,372*i+14),str(i),fill="black")
    out=io.BytesIO();panel.save(out,format="JPEG",quality=94)
    return out.getvalue()

def derive_action(p):
    if p==["left","aligned","right"]:return "left_to_right"
    if p==["right","aligned","left"]:return "right_to_left"
    if p==["left"]*3 or p==["right"]*3:return "no_crossing"
    return "uncertain"

def evaluate(root,modeldir):
    if PROFILE!="4B":raise ValueError("E412-OBJECTIVE-PROFILE")
    root=Path(root);root.mkdir(parents=True,exist_ok=True)
    result={"model":MODEL,"model_sha256":MODEL_SHA,"vision_sha256":VISION_SHA,
            "publish":False,"coverage_credit":False,"production_authorized":False,
            "cloud_vision_calls":0,"controls":[],"status":"STARTED"}
    def save():
        tmp=root/"summary.tmp";tmp.write_text(json.dumps(result,indent=2))
        tmp.replace(root/"summary.json")
    use_sheet=os.getenv('E412_MOTION_CONTACT_SHEET')=='1'
    result['mode']='CONTACT_SHEET_V3' if use_sheet else 'MULTI_IMAGE_V2'
    ask=LocalVision(modeldir,root,max_calls=4)
    save()
    try:
        ask.start()
        for name,images,expected in fixtures():
            row={"id":name,"expected":expected,"images":[],"pass":False}
            for i,raw in enumerate(images):
                file=root/f"{name}-{i}.jpg";file.write_bytes(raw)
                row["images"].append({"name":file.name,"sha256":hashlib.sha256(raw).hexdigest()})
            try:
                if use_sheet:
                    data=sheet(images);(root/f"{name}-sheet.jpg").write_bytes(data)
                    row["sheet_sha256"]=hashlib.sha256(data).hexdigest()
                    raw=ask(SHEET_PROMPT,[data])
                    response={"positions":raw["positions"],"action":derive_action(raw["positions"])}
                    row["raw_response"]=raw
                else:
                    response=ask(PROMPT,images)
                row.update(response=response,state="VALID_SCHEMA",**{"pass":score(response,expected)})
            except Exception as exc:
                row.update(state="UNRESOLVED",reason=type(exc).__name__+":"+str(exc)[:180])
            result["controls"].append(row);save()
            print("E412 OBJECTIVE V2",json.dumps(row),flush=True)
        result["status"]="DIAGNOSTIC_COMPLETE"
    except Exception as exc:
        result.update(status="RUNTIME_FAILED",reason=type(exc).__name__+":"+str(exc)[:180])
        raise
    finally:
        ask.close()
        result["metrics"]={"total":len(result["controls"]),"valid":sum(r.get("state")=="VALID_SCHEMA" for r in result["controls"]),
                           "passed":sum(r["pass"] for r in result["controls"]),"local_calls":ask.calls}
        save();print("E412 OBJECTIVE V2 SUMMARY",json.dumps(result["metrics"]),flush=True)

if __name__=="__main__":
    import sys
    evaluate(sys.argv[1],sys.argv[2])
