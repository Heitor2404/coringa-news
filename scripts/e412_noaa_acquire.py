"""Acquire the previously blocked NOAA source once, private review only."""
import json,sys
from pathlib import Path
from src.v4.public_player_e412 import acquire_noaa_broll
from scripts.e412_public_player_probe import URL
def run(out):
    out=Path(out);out.mkdir(parents=True,exist_ok=False)
    try:
        row=acquire_noaa_broll(URL,out/"noaa-humpbacks.mp4",authorized_public_reference=True)
    except Exception as e:
        # Never emit a signed URL or raw extractor exceptions.
        row={"status":"ACQUISITION_NOT_PROVEN","error_class":type(e).__name__,"reason":str(e)[:120] if type(e).__name__ in ("AquisiçãoErro","ValueError") and "https://" not in str(e) else "see stage","publish":False,"coverage_credit":False}
    (out/"receipt.json").write_text(json.dumps(row,indent=2));print("E412_NOAA_ACQUISITION",json.dumps(row),flush=True)
    if row["status"]!="ACQUIRED_PENDING_SLATE_RIGHTS_AND_CANONICAL_REVIEW":raise RuntimeError("ACQUISITION_NOT_PROVEN")
if __name__=="__main__":run(sys.argv[1])
