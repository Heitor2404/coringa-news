"""Live probe for actual previously blocked public NOAA B-roll player; metadata only."""
import json,sys
from pathlib import Path
from src.v4.public_player_e412 import resolve

URL="https://videos.fisheries.noaa.gov/detail/video/3911325489001/b-roll%3A-humpback-whales-and-behavior"

def run(out):
    p=Path(out);p.parent.mkdir(parents=True,exist_ok=True)
    try:
        row=resolve(URL,authorized_public_reference=True)
        row["status"]="VARIANTS_FOUND_PENDING_INDIVIDUAL_RECEIPT" if row["variants"] else "NO_SUPPORTED_VARIANTS"
    except Exception as e:
        row={"page":URL,"status":"PLAYER_UNRESOLVED","error_class":type(e).__name__,"coverage_credit":False,"publish":False,"download_authorized":False}
    p.write_text(json.dumps(row,indent=2))
    print("E412_NOAA_PLAYER",json.dumps(row),flush=True)
    if row["status"]!="VARIANTS_FOUND_PENDING_INDIVIDUAL_RECEIPT":raise RuntimeError(row["status"])
if __name__=="__main__":run(sys.argv[1])
