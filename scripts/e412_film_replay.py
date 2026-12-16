"""Recover exact duration from already generated FILM artifact, no inference."""
import json,sys
from pathlib import Path
from scripts.e412_freefield_film import exact_duration
def run(root,out):
    root,out=Path(root),Path(out);out.mkdir(parents=True,exist_ok=False)
    p=json.loads((root/"report.json").read_text())
    r=exact_duration(root/"before.mp4",root/"after.mp4",out/"after-exact.mp4",source_sha=p["source_sha256"],interpolated_sha=p["result_sha256"])
    (out/"report.json").write_text(json.dumps(r,indent=2));print("E412_FILM_EXACT",json.dumps(r),flush=True)
if __name__=="__main__":run(*sys.argv[1:])
