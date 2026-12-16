"""Deterministic pixel evidence for regenerated media, not aesthetic approval."""
import hashlib
from PIL import ImageChops, ImageStat

class CoreAudit:
    def __init__(self,size,count):
        self.size=tuple(size);self.count=count;self.rows=[]
    def add(self,index,original,frame,rect,known,core):
        if index!=len(self.rows) or frame.size!=self.size:raise ValueError("CORE_AUDIT_SEQUENCE")
        x,y,w,h=rect;l,t,r,b=core
        if original.size!=(w,h) or not (x<=known[0]<=l<r<=known[2]<=x+w and y<=known[1]<=t<b<=known[3]<=y+h):raise ValueError("CORE_AUDIT_GEOMETRY")
        a=original.crop((l-x,t-y,r-x,b-y)).convert("RGB");c=frame.crop(core).convert("RGB")
        if a.tobytes()!=c.tobytes():raise ValueError("CORE_AUDIT_PIXEL_MISMATCH")
        # Contrast across the old source boundary, not a semantic or beauty score.
        W,H=self.size
        edges=[]
        for orient,pos,lo,hi in (("x",x,y,y+h),("x",x+w,y,y+h),("y",y,x,x+w),("y",y+h,x,x+w)):
            if orient=="x" and 0<pos<W:
                p=frame.crop((pos-1,lo,pos,hi));q=frame.crop((pos,lo,pos+1,hi))
            elif orient=="y" and 0<pos<H:
                p=frame.crop((lo,pos-1,hi,pos));q=frame.crop((lo,pos,hi,pos+1))
            else:continue
            edges.append(sum(ImageStat.Stat(ImageChops.difference(p.convert("RGB"),q.convert("RGB"))).mean)/3)
        pixels=(r-l)*(b-t)
        self.rows.append({"index":index,"core":list(core),"sha256":hashlib.sha256(a.tobytes()).hexdigest(),"source_pixels":w*h,"core_pixels":pixels,"source_fraction":pixels/(w*h),"canvas_fraction":pixels/(W*H),"old_boundary_mean_delta":round(sum(edges)/len(edges),4) if edges else None})
    def finish(self):
        if len(self.rows)!=self.count or not self.rows:raise ValueError("CORE_AUDIT_INCOMPLETE")
        cores={tuple(row["core"]) for row in self.rows}
        return {"protected_core":list(next(iter(cores))) if len(cores)==1 else None,"protected_core_all_frames_verified":True,"protected_core_fraction_of_source_min":min(r["source_fraction"] for r in self.rows),"protected_core_fraction_of_canvas_min":min(r["canvas_fraction"] for r in self.rows),"core_frame_receipts":self.rows,"old_boundary_metric_is_diagnostic_only":True}
