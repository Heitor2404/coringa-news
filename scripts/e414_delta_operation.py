"""Explicit private delta operations; no automatic GPU work or paid vision."""
import json,re,sys
from pathlib import Path

def validate(doc):
    if not isinstance(doc,dict) or doc.get("publish") is not False:
        raise ValueError("E414_OPERATION_PRIVATE")
    mode=doc.get("mode")
    fields={"schema","mode","publish"}
    if doc.get("schema")!="coringa.e414.delta-operation.v1":
        raise ValueError("E414_OPERATION_SCHEMA")
    if mode in ("verify","submit"):
        fields|={"plan_tag","plan_sha256","text_sha256"}
        if not re.fullmatch(r"review-e412-full-hydro-plan-[0-9]+-[0-9]+",str(doc.get("plan_tag",""))):
            raise ValueError("E414_OPERATION_PLAN_TAG")
        for k in ("plan_sha256","text_sha256"):
            if not re.fullmatch(r"[a-f0-9]{64}",str(doc.get(k,""))):raise ValueError("E414_OPERATION_HASH")
    elif mode=="collect":
        fields|={"submission_tag"}
        if not re.fullmatch(r"review-e414-delta-submission-[0-9]+-[0-9]+",str(doc.get("submission_tag",""))):
            raise ValueError("E414_OPERATION_SUBMISSION_TAG")
    else:raise ValueError("E414_OPERATION_MODE")
    if set(doc)!=fields:raise ValueError("E414_OPERATION_FIELDS")
    return doc

def restore_receipt(tag, dest):
    from scripts.qa_recuperar_cofre_e405 import LeituraExata,TransporteHistorico,C
    from scripts.retomar_lancamento_e406 import localizar_por_tag
    client=LeituraExata()
    meta=client.get("/repos/"+C.REPO)
    if meta.get("private") is not True or meta.get("id")!=1454059520:raise ValueError("E414_OPERATION_VAULT")
    t=TransporteHistorico(client,localizar_por_tag(client,tag,paginas=10),tag)
    dest=Path(dest);dest.parent.mkdir(parents=True,exist_ok=True)
    return t.baixar("submission.json",dest)

def main():
    import os
    from scripts import e414_delta_transport as T
    from scripts import e414_voice_assembly as A
    doc=validate(json.loads(Path(sys.argv[1]).read_text()))
    root=Path("stage_documental/e414-operation");root.mkdir(parents=True,exist_ok=False)
    mode=doc["mode"]
    if mode in ("verify","submit"):
        kw=dict(tag=doc["plan_tag"],plan_sha=doc["plan_sha256"],text_sha=doc["text_sha256"])
        ref=sys.argv[2]
        if mode=="verify":
            req,old,archive,delta=T.load_inputs(root/"input",**kw)
            result=T.package(ref,req,delta,root/"input")
        else:
            result=T.submit(ref,root/"input",**kw)
        A.write(root/"operation-status.json",{k:v for k,v in result.items() if k!="expected_keys"})
    else:
        receipt=restore_receipt(doc["submission_tag"],root/"submission.json")
        result=T.collect_remote(receipt,root/"input",root/"voice")
        A.write(root/"operation-status.json",result)
    print("E414_OPERATION_STATUS",json.dumps(A.read(root/"operation-status.json")),flush=True)

if __name__=="__main__":main()
