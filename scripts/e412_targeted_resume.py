"""One scoped continuation of the real E412 recovery, with no Gemini key,
no new review authorization, no full render, no repeated attempted units."""
import json,zipfile
from pathlib import Path
from scripts.e411_restore import recover
from scripts.e412_resume import recover_report
from scripts.e412_targeted_recovery import restore_targeted,acquire_gaps
from scripts.e412_integration import save

TAG="review-e412-integrated-49634429732-1"
def run(root):
    root=Path(root);root.mkdir(parents=True,exist_ok=True)
    review=root/"review";review.mkdir(exist_ok=True)
    report=recover_report(root/"prior-review",TAG)
    with zipfile.ZipFile(root/"prior-review"/"e412-integrated.zip") as z:
        n="review/strict-capacity.json"
        if z.namelist().count(n)!=1 or not 0<z.getinfo(n).file_size<=2_000_000:raise ValueError("E412-TARGET-CAPACITY")
        strict=json.loads(z.read(n))
    save(review/"revisao.json",report);save(review/"strict-capacity.json",strict)
    prior=restore_targeted(TAG,root/"targeted")
    if prior["case"]!=strict["case"] or strict["case"]!=report["case"]["id"]:raise ValueError("E412-TARGET-CASE")
    save(root/"targeted"/"manifest.json",prior)
    restored=recover("review-e411-integrated-sources-49576173688-1",root/"checkpoint")
    result=acquire_gaps(restored,review,root,root/"targeted",prior=prior)
    save(root/"summary.json",{"publish":False,"coverage_credit":False,"voice":False,"status":"TARGETED_RECOVERY_COMPLETE_PRODUCTION_STILL_BLOCKED",
        "strict_capacity_s":strict["capacity_s"],"missing_core":strict["missing_core"],"review_calls":0,"result":result})
    print("E412 TARGETED RESUME",json.dumps(result),flush=True)

if __name__=="__main__":
    import sys
    run(sys.argv[1])
