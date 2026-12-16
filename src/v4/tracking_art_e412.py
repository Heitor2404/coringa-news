"""Bounded real-video segmentation and camera routing. No factual promotion."""
import math
from pathlib import Path

def mask_bbox(mask):
    import numpy as np
    if mask.ndim!=2:raise ValueError("MASK_SHAPE")
    h,w=mask.shape
    y,x=np.nonzero(mask)
    if len(x)<max(16,.0002*w*h) or len(x)>.8*w*h:return None
    return [float(x.min()/w),float(y.min()/h),float((x.max()+1)/w),float((y.max()+1)/h)]

def verify_track(boxes,anchors,*,min_iou=.18):
    from src.v4.visual_models_e412 import overlap
    if not boxes or any(b is None for b in boxes):return "MASK_MISSING"
    if not anchors or 0 not in anchors or len(boxes)-1 not in anchors:return "ANCHOR_CLOCK"
    for i,a in anchors.items():
        if not 0<=i<len(boxes) or overlap(a,boxes[i])<min_iou:return "ANCHOR_DISAGREEMENT"
    for a,b in zip(boxes,boxes[1:]):
        if math.hypot((a[0]+a[2]-b[0]-b[2])/2,(a[1]+a[3]-b[1]-b[3])/2)>.14:return "TRACK_JUMP"
        if overlap(a,b)<.08:return "TRACK_DISCONTINUITY"
    return None

def camera_route(width,height,boxes,anchors,*,preview_height=768):
    from src.v4.camera_reframe_e412 import plan_vertical
    why=verify_track(boxes,anchors)
    if why:return {"status":"REJECT_TRACK","reason":why,"crops":[]}
    # Preserve both the mask and the independently detected extent. Sweep neighboring
    # anchors conservatively rather than using a narrower segmentation as proof.
    protected=[]
    for i,box in enumerate(boxes):
        lo=max(k for k in anchors if k<=i);hi=min(k for k in anchors if k>=i)
        protected.append([box,anchors[lo],anchors[hi]])
    result=plan_vertical(width,height,protected,min_source_height=math.ceil(preview_height/1.25),padding=.012)
    if result["status"]!="CANDIDATE_PRIVATE_REVIEW":
        return {**result,"status":"NEEDS_WAN_OR_INTEGRAL","coverage_credit":False}
    return {**result,"status":"NATIVE_CROP_PRIVATE_REVIEW","output_height":preview_height,
            "source_dimensions":[width,height],"max_upscale":preview_height/result["crops"][0][3],
            "coverage_credit":False,"publish":False}

class Sam2Tracker:
    def __init__(self):
        import torch
        from huggingface_hub import HfApi
        from transformers import Sam2VideoModel,Sam2VideoProcessor
        self.torch=torch;torch.set_num_threads(4)
        self.repo="facebook/sam2.1-hiera-tiny"
        info=HfApi().model_info(self.repo,token=False)
        if not info.sha or not info.card_data or info.card_data.get("license")!="apache-2.0":raise ValueError("SAM2_MODEL_LICENSE")
        self.revision=info.sha
        self.processor=Sam2VideoProcessor.from_pretrained(self.repo,revision=self.revision)
        self.model=Sam2VideoModel.from_pretrained(self.repo,revision=self.revision,use_safetensors=True).to("cpu").eval()

    def track(self,frames,first_box):
        import numpy as np
        if not 5<=len(frames)<=49:raise ValueError("TRACK_LENGTH")
        imgs=[im.resize((640,360)) for im in frames]
        w,h=imgs[0].size
        session=self.processor.init_video_session(video=imgs,inference_device="cpu",dtype=self.torch.float32)
        box=[first_box[0]*w,first_box[1]*h,first_box[2]*w,first_box[3]*h]
        self.processor.add_inputs_to_inference_session(inference_session=session,frame_idx=0,obj_ids=1,input_boxes=[[box]])
        result={}
        with self.torch.inference_mode():
            self.model(inference_session=session,frame_idx=0)
            for out in self.model.propagate_in_video_iterator(session):
                mask=self.processor.post_process_masks([out.pred_masks],original_sizes=[[h,w]],binarize=False)[0]
                a=mask.detach().cpu().numpy().squeeze()
                if a.shape!=(h,w):raise ValueError("SAM2_MASK_DIMENSIONS")
                result[out.frame_idx]=a>0
        if sorted(result)!=list(range(len(frames))):raise ValueError("SAM2_FRAME_COUNT")
        return [result[i] for i in range(len(frames))]
