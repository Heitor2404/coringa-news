"""Provider-neutral visual recovery contract. No inference or spending on import."""
from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path
import json

@dataclass(frozen=True)
class Recovery:
    operation: str
    provider: str
    evidence_credit: bool = False

def plan(*, source_kind, crop_safe, factual_integral, illustration_allowed, available):
    """Availability must be supplied by a verified, authorized runtime."""
    if source_kind not in ("photo", "video", "missing"):
        raise ValueError("unknown source kind")
    if source_kind != "missing" and crop_safe:
        return Recovery("crop", "native")
    if factual_integral:
        return Recovery("integral_or_replace", "native")
    if illustration_allowed:
        routes = {"photo": ("image_outpaint", "image_to_video"),
                  "video": ("video_outpaint",),
                  "missing": ("text_to_video",)}
        for operation in routes[source_kind]:
            for provider in available.get(operation, ()):
                return Recovery(operation, provider)
    return Recovery("replace_or_factual_diagram", "native")

def protected_canvas(width, height, target_width=720, target_height=1280):
    """Integer contain geometry; no original crop. Mask outside rectangle only."""
    if any(type(n) is not int or n <= 0 for n in (width,height,target_width,target_height)):
        raise ValueError("invalid dimensions")
    if width * target_height >= height * target_width:
        w,h=target_width,max(1,height*target_width//width)
    else:
        w,h=max(1,width*target_height//height),target_height
    return ((target_width-w)//2,(target_height-h)//2,w,h)

def composite(original, generated):
    """Pillow RGB frame: return protected original plus generated exterior."""
    from PIL import Image
    if original.mode != "RGB" or generated.mode != "RGB":
        raise ValueError("RGB frames required")
    x,y,w,h=protected_canvas(*original.size,*generated.size)
    source=original.resize((w,h),Image.Resampling.LANCZOS)
    result=generated.copy()
    result.paste(source,(x,y))
    if result.crop((x,y,x+w,y+h)).tobytes()!=source.tobytes():
        raise ValueError("protected region changed")
    # Strict evidence-preserving path. Artistic overlap is a separate candidate.
    return result

def receipt(path, recovery, source_sha=None):
    if recovery.operation in ("video_outpaint","image_outpaint","image_to_video") and not source_sha:
        raise ValueError("source hash required")
    with Path(path).open("rb") as stream:
        digest=sha256()
        for chunk in iter(lambda:stream.read(1024*1024),b""):
            digest.update(chunk)
    return {"sha256":digest.hexdigest(),"source_sha256":source_sha,
            "operation":recovery.operation,"provider":recovery.provider,
            "review":"PENDING","evidence_credit":False,"publish":False}

def prepare_frame(original, target=(480, 864)):
    """Return RGB conditioning frame and L mask (white = generate)."""
    from PIL import Image
    if original.mode != "RGB":
        raise ValueError("RGB frame required")
    x,y,w,h=protected_canvas(*original.size,*target)
    canvas=Image.new("RGB",target)
    canvas.paste(original.resize((w,h),Image.Resampling.LANCZOS),(x,y))
    mask=Image.new("L",target,255)
    mask.paste(0,(x,y,x+w,y+h))
    return canvas,mask

def composite_sequence(originals, generated):
    """Reject mismatched frame counts instead of silently truncating."""
    from itertools import zip_longest
    sentinel=object()
    for a,b in zip_longest(originals,generated,fillvalue=sentinel):
        if a is sentinel or b is sentinel:
            raise ValueError("frame count mismatch")
        yield composite(a,b)

def provider_catalog():
    """Candidates, NOT installed or authorized runtimes."""
    return {
        "wan-vace-1.3b": {"operations":["video_outpaint"],"repository":"https://github.com/ali-vilab/VACE"},
        "wan-vace-fun": {"operations":["video_outpaint"],"repository":"https://github.com/aigc-apps/VideoX-Fun"},
        "wan-ti2v-5b": {"operations":["image_to_video","text_to_video"],"repository":"https://github.com/Wan-Video/Wan2.2"},
        "ltx-video": {"operations":["image_to_video","text_to_video"],"repository":"https://github.com/Lightricks/LTX-Video"},
    }

def verified_availability(runtime_receipts):
    """Only locally verified, explicitly authorized zero-cost profiles.
    Caller must authenticate runtime receipts; this is not attestation.
    """
    result={}
    for provider,profile in provider_catalog().items():
        row=runtime_receipts.get(provider,{})
        if not (row.get("authorized") is True and row.get("smoke_passed") is True
                and row.get("local") is True and type(row.get("cost_usd")) in (int,float)
                and row["cost_usd"] == 0):
            continue
        for op in profile["operations"]:
            result.setdefault(op,[]).append(provider)
    return result
