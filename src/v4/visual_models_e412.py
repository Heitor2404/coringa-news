"""Local visual preselection. Models do not grant evidence or identify historic events."""
import math,time
from pathlib import Path

def pinned(repo):
    from huggingface_hub import HfApi
    info=HfApi().model_info(repo,token=False)
    if not info.sha or not info.card_data or info.card_data.get("license")!="apache-2.0":raise ValueError("MODEL_LICENSE_OR_REVISION")
    return info.sha

class LocalVisual:
    def __init__(self,kind):
        import torch
        from transformers import AutoProcessor,AutoModelForZeroShotObjectDetection,AutoModel
        self.kind=kind;self.torch=torch
        torch.set_num_threads(4)
        self.repo={"dino":"IDEA-Research/grounding-dino-tiny","siglip":"google/siglip2-base-patch16-224"}[kind]
        self.revision=pinned(self.repo)
        self.processor=AutoProcessor.from_pretrained(self.repo,revision=self.revision,trust_remote_code=False)
        cls=AutoModelForZeroShotObjectDetection if kind=="dino" else AutoModel
        self.model=cls.from_pretrained(self.repo,revision=self.revision,trust_remote_code=False,use_safetensors=True).eval().to("cpu")

    def detect(self,image,phrase):
        if self.kind!="dino" or not phrase.strip():raise ValueError("DINO_INPUT")
        p=self.processor(images=image,text=phrase.strip().lower().rstrip(".")+".",return_tensors="pt")
        with self.torch.inference_mode():out=self.model(**p)
        data=self.processor.post_process_grounded_object_detection(out,p.input_ids,threshold=.30,text_threshold=.25,target_sizes=[(image.height,image.width)])[0]
        rows=[]
        for box,score in zip(data["boxes"].tolist(),data["scores"].tolist()):
            b=[max(0,min(1,v/(image.width if i%2==0 else image.height))) for i,v in enumerate(box)]
            if b[0]<b[2] and b[1]<b[3]:rows.append({"bbox":b,"score":score})
        return sorted(rows,key=lambda r:-r["score"])

    def rank(self,images,phrases):
        if self.kind!="siglip" or not images or not phrases:raise ValueError("SIGLIP_INPUT")
        p=self.processor(images=images,text=phrases,padding="max_length",max_length=64,truncation=True,return_tensors="pt")
        with self.torch.inference_mode():out=self.model(**p)
        return out.logits_per_image.sigmoid().tolist()

def overlap(a,b):
    x=max(0,min(a[2],b[2])-max(a[0],b[0]));y=max(0,min(a[3],b[3])-max(a[1],b[1]))
    union=(a[2]-a[0])*(a[3]-a[1])+(b[2]-b[0])*(b[3]-b[1])-x*y
    return x*y/union if union else 0

def observed_track(frames,detector,phrase):
    """Re-detect sampled frames, reject ambiguity/jumps. Do not interpolate missing detections."""
    track=[];prev=None
    for im in frames:
        rows=detector.detect(im,phrase)
        if prev is None:
            if not rows or len(rows)>1 and rows[0]["score"]-rows[1]["score"]<.08:return None
            choice=rows[0]
        else:
            matches=sorted((r for r in rows if overlap(prev,r["bbox"])>=.25),key=lambda r:overlap(prev,r["bbox"]),reverse=True)
            if not matches or len(matches)>1 and overlap(prev,matches[0]["bbox"])-overlap(prev,matches[1]["bbox"])<.10:return None
            choice=matches[0]
        prev=choice["bbox"];track.append([prev])
    return track
