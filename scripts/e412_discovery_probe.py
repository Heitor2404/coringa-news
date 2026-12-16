"""Small live metadata probe, each provider failure stays explicit."""
import json
from pathlib import Path
from src.v4.aquisicao_documental import Transporte
from src.v4.descoberta_extra_e412 import loc_video,peertube
def run(path):
    report={}
    for fn,queries in ((loc_video,("hydroelectric dam","aviation")), (peertube,("hydroelectric power","whale"))):
        for q in queries:
            t=Transporte(max_http=1,max_bytes=3_000_000,max_wait=25)
            try:
                rows=fn(t,"video",q);result={"status":"OK","count":len(rows),"leads":rows}
            except Exception as exc:result={"status":"ERROR","error":type(exc).__name__,"reason":str(exc)[:180]}
            report[fn.__name__+":"+q]=result
            print(fn.__name__,q,result["status"],result.get("count"),result.get("reason"),flush=True)
    p=Path(path);p.parent.mkdir(parents=True,exist_ok=True);p.write_text(json.dumps(report,ensure_ascii=False,indent=2))
    if not any(x["status"]=="OK" and x["count"]>0 for x in report.values()):raise RuntimeError("NO_LIVE_DISCOVERY_PROVEN")
if __name__=="__main__":
    import sys
    run(sys.argv[1])
