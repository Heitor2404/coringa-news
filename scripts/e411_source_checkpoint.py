"""E411 same-run private source checkpoint. No network or publication.
Run before the acquisition runner is destroyed; restore by SHA, never by
a URL or by trusting paths from a different runner. Review remains pending.
"""
import hashlib
import json
import shutil
from pathlib import Path
from scripts.e411_art_handoff import audit, HEX

def read(p):
    return json.loads(Path(p).read_text(encoding="utf8"))

def sha(p):
    with Path(p).open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()

def checkpoint(root, output):
    root, output = Path(root).resolve(), Path(output).resolve()
    if root == output or root in output.parents or output in root.parents:
        raise ValueError("E411-CHECKPOINT-OUTPUT-SEPARATE")
    plan, acq = read(root/"plano-compositor.json"), read(root/"aquisicao.json")
    handoff = audit(plan, acq)
    refs = read(root/"revisao-dirigida-candidatos.json")
    if refs["caso"] != plan["caso"] or refs.get("publicar") is not False or refs.get("cobertura_por_metadado") is not False:
        raise ValueError("E411-CHECKPOINT-SCOPE")
    picked = {p["sha256"] for c in plan["cenas"] for p in c["planos"] if p["tipo"] in ("photo","video")}
    index = {}
    for group in refs["necessidades"].values():
        for x in group["candidatos"]:
            c=x["candidato"]
            d=c["aquisicao"]["sha256"]
            if d in picked:
                index.setdefault(d,[]).append(c)
    portfolio=root/"portfolio-revisavel-e412.json"
    alternatives=set()
    if portfolio.is_file():
        q=read(portfolio)
        if q.get("publish") is not False or q.get("coverage_credit") is not False or q.get("case")!=plan["caso"]:
            raise ValueError("E412-PORTFOLIO-SCOPE")
        admitted={a["sha256"] for a in acq["originais"]}
        for entry in q["assets"]:
            candidate=entry["candidate"];d=candidate["aquisicao"]["sha256"]
            if d not in admitted or not HEX.fullmatch(d):raise ValueError("E412-PORTFOLIO-ADMISSION")
            index.setdefault(d,[]).append(candidate)
            if d not in picked:alternatives.add(d)
    expected=picked|alternatives
    output.mkdir(parents=True,exist_ok=True)
    records={}
    for d in sorted(expected):
        if not HEX.fullmatch(d):
            raise ValueError("E411-CHECKPOINT-SHA")
        for c in index.get(d,[]):
            raw=Path(c["local_source"])
            # Producer sometimes emits paths relative to repo cwd, sometimes
            # absolute. Accept only resolved files INSIDE this exact run root.
            options=[raw] if raw.is_absolute() else [Path.cwd()/raw,root/raw]
            for candidate in options:
                p=candidate.resolve()
                if root not in p.parents or not p.is_file():
                    continue
                size=p.stat().st_size
                if c["aquisicao"].get("bytes") != size or sha(p)!=d:
                    continue
                dest=output/d
                if dest.is_symlink():
                    raise ValueError("E411-CHECKPOINT-SYMLINK")
                if dest.exists():
                    if dest.stat().st_size!=size or sha(dest)!=d:
                        raise ValueError("E411-CHECKPOINT-EXISTING-BYTES")
                else:
                    tmp=output/(d+".part")
                    shutil.copyfile(p,tmp)
                    if tmp.stat().st_size!=size or sha(tmp)!=d:
                        tmp.unlink(missing_ok=True)
                        raise ValueError("E411-CHECKPOINT-COPY")
                    tmp.replace(dest)
                records[d]={"bytes":size,"file":d,"original_name":p.name,
                            "rights":"PENDING_CANONICAL_REVIEW"}
                break
            if d in records:break
    result={"schema":"coringa.e411.selected_originals.v1","case":plan["caso"],
            "plan_sha256":sha(root/"plano-compositor.json"),"publish":False,
            "coverage_credit":False,"originals":records,"missing":sorted(expected-records.keys()),
            "total_bytes":sum(v["bytes"] for v in records.values())}
    if portfolio.is_file():
        result.update(portfolio_sha256=sha(portfolio),alternative_sha256=sorted(alternatives))
    (output/"manifest.json").write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding="utf8")
    return result

def verify(output,planfile):
    output=Path(output).resolve()
    m=read(output/"manifest.json")
    p=read(planfile)
    if (m["schema"]!="coringa.e411.selected_originals.v1" or m["publish"] is not False
        or m["coverage_credit"] is not False or m["case"]!=p["caso"] or m["plan_sha256"]!=sha(planfile)):
        raise ValueError("E411-CHECKPOINT-MANIFEST")
    expected={x["sha256"] for c in p["cenas"] for x in c["planos"] if x["tipo"] in ("photo","video")}
    if "portfolio_sha256" in m:
        portfolio=Path(planfile).parent/"portfolio-revisavel-e412.json"
        if not portfolio.is_file() or sha(portfolio)!=m["portfolio_sha256"]:raise ValueError("E412-PORTFOLIO-DIGEST")
        q=read(portfolio)
        if q.get("case")!=p["caso"] or q.get("publish") is not False or q.get("coverage_credit") is not False:raise ValueError("E412-PORTFOLIO-SCOPE")
        extra={a["candidate"]["aquisicao"]["sha256"] for a in q["assets"]}-expected
        if sorted(extra)!=m.get("alternative_sha256"):raise ValueError("E412-PORTFOLIO-INVENTORY")
        expected|=extra
    if set(m["originals"])|set(m["missing"])!=expected or set(m["originals"])&set(m["missing"]):
        raise ValueError("E411-CHECKPOINT-INVENTORY")
    if (not isinstance(m["missing"],list) or len(m["missing"])!=len(set(m["missing"]))
            or any(not isinstance(d,str) or not HEX.fullmatch(d) for d in m["missing"])
            or any(type(v.get("bytes")) is not int or v["bytes"]<=0 for v in m["originals"].values())
            or sum(v["bytes"] for v in m["originals"].values())!=m.get("total_bytes")):
        raise ValueError("E411-CHECKPOINT-INVENTORY-TOTAL")
    for d,v in m["originals"].items():
        f=output/d
        if not HEX.fullmatch(d) or v["file"]!=d or f.is_symlink() or not f.is_file() or f.stat().st_size!=v["bytes"] or sha(f)!=d:
            raise ValueError("E411-CHECKPOINT-RESTORE-BYTES")
    return m

if __name__=="__main__":
    import argparse
    ap=argparse.ArgumentParser()
    ap.add_argument("root",type=Path)
    ap.add_argument("output",type=Path)
    ap.add_argument("--verify",action="store_true")
    ap.add_argument("--allow-partial",action="store_true",help="archive verified subset before failing completeness")
    args=ap.parse_args()
    q=verify(args.output,args.root/"plano-compositor.json") if args.verify else checkpoint(args.root,args.output)
    print("E411 SOURCE CHECKPOINT",json.dumps({"case":q["case"],"originals":len(q["originals"]),"missing":len(q["missing"]),"bytes":q["total_bytes"],"publish":False}))
    if q["missing"] and not args.allow_partial:raise SystemExit(1)
