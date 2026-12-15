"""Recover one E411 private checkpoint with bounded, exact byte verification.
No external media discovery/download, release creation or review approval.
"""
import json
import re
import shutil
import stat
import time
import zipfile
from pathlib import Path
from scripts.e411_source_checkpoint import sha,verify,read

MAX_BYTES=2_000_000_000
MAX_JSON=40_000_000
TAG=re.compile(r"review-e411-integrated-sources-[1-9][0-9]*-[1-9][0-9]*\Z")
SAFE_JSON=re.compile(r"[\w-][\w.-]*\.json\Z")
# The producer archives ALL top-level JSON files, including discovery caches.
# Only the known handoff documents need extraction; optional caches remain
# authenticated inside the original archive, without inflating the worker.
CORE_JSON={"plano-compositor.json","aquisicao.json","brief.json","revisao-dirigida-candidatos.json","resultado.json"}
RETAIN_JSON=CORE_JSON|{"diagnostico.json","diario.json","redacao.json","portfolio-revisavel-e412.json"}
SHA=re.compile(r"[a-f0-9]{64}\Z")

def unpack(archive,dest,manifest_file):
    dest=Path(dest)
    if dest.exists():raise ValueError("E411-RESTORE-DEST-EXISTS")
    manifest=read(manifest_file)
    if (manifest.get("schema")!="coringa.e411.selected_originals.v1" or manifest.get("publish") is not False
            or manifest.get("coverage_credit") is not False):raise ValueError("E411-RESTORE-MANIFEST-SCOPE")
    expected=manifest["originals"]
    if (not isinstance(expected,dict) or not isinstance(manifest.get("missing"),list)
            or len(expected)>400 or any(not SHA.fullmatch(d) or v.get("file")!=d or type(v.get("bytes")) is not int
            or not 0<v["bytes"]<=MAX_BYTES for d,v in expected.items())):raise ValueError("E411-RESTORE-INDEX")
    if sum(v["bytes"] for v in expected.values())!=manifest.get("total_bytes") or manifest["total_bytes"]>MAX_BYTES:
        raise ValueError("E411-RESTORE-BUDGET")
    required=CORE_JSON|{"selected/manifest.json"}
    if "portfolio_sha256" in manifest:required=required|{"portfolio-revisavel-e412.json"}
    tmp=dest.with_name(dest.name+".partial")
    if tmp.exists():raise ValueError("E411-RESTORE-PARTIAL-EXISTS")
    tmp.mkdir(parents=True)
    try:
        with zipfile.ZipFile(archive) as z:
            names=set();media=set();total=0;skipped=[]
            if len(z.infolist())>1000:raise ValueError("E411-RESTORE-ENTRY-LIMIT")
            for info in z.infolist():
                name=info.filename
                if name in names or stat.S_ISLNK(info.external_attr>>16) or info.flag_bits&1 or "\\" in name or any(ord(ch)<32 for ch in name):
                    raise ValueError("E411-RESTORE-UNSAFE-ZIP")
                names.add(name)
                if info.is_dir():
                    if name!="selected/":raise ValueError("E411-RESTORE-UNEXPECTED-DIR")
                    continue
                if name.startswith("selected/") and name!="selected/manifest.json":
                    d=name[len("selected/"):]
                    if d not in expected or info.file_size!=expected[d]["bytes"]:
                        raise ValueError("E411-RESTORE-UNEXPECTED-MEDIA")
                    media.add(d)
                elif name=="selected/manifest.json":
                    if info.file_size>MAX_JSON:raise ValueError("E411-RESTORE-MANIFEST-LIMIT")
                else:
                    if not SAFE_JSON.fullmatch(name) or ".." in name or len(name)>200:
                        raise ValueError("E411-RESTORE-UNEXPECTED-FILE "+repr(name)[:180])
                    if name not in RETAIN_JSON:
                        skipped.append({"name":name,"bytes":info.file_size})
                        continue
                    if info.file_size>MAX_JSON:
                        if name in required:raise ValueError("E411-RESTORE-CORE-JSON-LIMIT "+name+" "+str(info.file_size))
                        skipped.append({"name":name,"bytes":info.file_size})
                        continue
                total+=info.file_size
                if total>MAX_BYTES+200_000_000:raise ValueError("E411-RESTORE-ZIP-BUDGET")
                p=tmp/name;p.parent.mkdir(parents=True,exist_ok=True)
                with z.open(info) as src,p.open("xb") as out:
                    shutil.copyfileobj(src,out,length=1024*1024)
            if not required<=names or media!=set(expected):raise ValueError("E411-RESTORE-INCOMPLETE")
        if sha(tmp/"selected/manifest.json")!=sha(manifest_file):raise ValueError("E411-RESTORE-MANIFEST-SHA")
        q=verify(tmp/"selected",tmp/"plano-compositor.json")
        # Record only names and sizes (no private metadata in public logs).
        (tmp/"restore-inventory.json").write_text(json.dumps({"publish":False,"skipped_optional":skipped},ensure_ascii=False,indent=2))
        print("E411 RESTORE OPTIONAL",json.dumps({"count":len(skipped),"bytes":sum(x["bytes"] for x in skipped)}),flush=True)
        tmp.rename(dest)
        return q
    except Exception:
        shutil.rmtree(tmp)
        raise

def recover(tag,root):
    from scripts import cofre_release_resiliente as C
    from scripts.qa_recuperar_cofre_e405 import LeituraExata,TransporteHistorico
    if not TAG.fullmatch(tag):raise ValueError("E411-RESTORE-TAG")
    root=Path(root);root.mkdir(parents=True,exist_ok=True)
    client=LeituraExata()
    meta=client.get("/repos/"+C.REPO)
    if meta.get("private") is not True or meta.get("id")!=1454059520:raise ValueError("E411-RESTORE-VAULT")
    rel=C.exact_release(tag,C.invoke,time.sleep)
    if rel is None:raise ValueError("E411-RESTORE-SOURCE-NOT-ARCHIVED")
    t=TransporteHistorico(client,rel,tag)
    names={"e411-selected-private.zip","manifest.json"}
    if set(t.listar())!=names:raise ValueError("E411-RESTORE-NOT-A-COMPLETE-SOURCE-PACKAGE")
    if not 0<t.assets["manifest.json"]["size"]<=MAX_JSON or not 0<t.assets["e411-selected-private.zip"]["size"]<=MAX_BYTES+200_000_000:
        raise ValueError("E411-RESTORE-DOWNLOAD-BUDGET")
    for name in sorted(names):
        path=root/name;a=t.assets[name]
        if not path.exists():t.baixar(name,path)
        if path.stat().st_size!=a["size"] or "sha256:"+sha(path)!=a["digest"]:raise ValueError("E411-RESTORE-DOWNLOAD-SHA")
    m=unpack(root/"e411-selected-private.zip",root/"restored",root/"manifest.json")
    result={"case":m["case"],"source_tag":tag,"release_id":rel["id"],"originals":len(m["originals"]),
            "missing":len(m["missing"]),"bytes":m["total_bytes"],"origin_requests":0,
            "skipped_optional":read(root/"restored"/"restore-inventory.json")["skipped_optional"],
            "publish":False,"coverage_credit":False}
    (root/"recovery.json").write_text(json.dumps(result,indent=2))
    print("E411 RECOVERY",json.dumps(result),flush=True)
    return root/"restored"

if __name__=="__main__":
    import sys
    recover(sys.argv[1],Path(sys.argv[2]))
