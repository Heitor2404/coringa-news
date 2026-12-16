"""Prepare a single private Kaggle notebook submission; never starts it."""
import argparse,json,re,shutil
from pathlib import Path

def prepare(owner,destination,notebook):
    if not re.fullmatch(r"[a-zA-Z0-9_-]{1,64}",owner):raise ValueError("invalid Kaggle username")
    out=Path(destination);out.mkdir(parents=True,exist_ok=False)
    dest=out/"coringa_vace_smoke.ipynb";shutil.copyfile(notebook,dest)
    metadata={"id":owner+"/coringa-vace-smoke","title":"Coringa VACE Smoke","code_file":dest.name,
              "language":"python","kernel_type":"notebook","is_private":True,"enable_gpu":True,
              "enable_internet":True,"machine_shape":"NvidiaTeslaT4","dataset_sources":[],"competition_sources":[],"kernel_sources":[],"model_sources":[]}
    (out/"kernel-metadata.json").write_text(json.dumps(metadata,indent=2))
    return metadata["id"]

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("owner");p.add_argument("destination")
    p.add_argument("--notebook",default="notebooks/coringa_vace_smoke.ipynb")
    a=p.parse_args();print(prepare(a.owner,a.destination,a.notebook))
