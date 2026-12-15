"""Conservative reusable proportions, not a general semantic interpreter.
Match an explicit fraction in the spoken line and a declared source anchor.
The source's meaning and editorial suitability still require review.
"""
import re
import unicodedata
import json
import hashlib
import subprocess
from pathlib import Path
from scripts.e411_art_handoff import valid_url

def norm(s):
    return unicodedata.normalize("NFKD",s).encode("ascii","ignore").decode().lower()

FRACTIONS=[
    (1,2,r"\b(?:metade|um meio)\b",r"\b(?:half|one[- ]half|metade|1/2)\b"),
    (1,3,r"\b(?:um terco|1/3)\b",r"\b(?:one[- ]third|a third|um terco|1/3)\b"),
    (2,3,r"\b(?:dois tercos|2/3)\b",r"\b(?:two[- ]thirds|dois tercos|2/3)\b"),
    (1,4,r"\b(?:um quarto|1/4)\b",r"\b(?:one[- ]quarter|a quarter|um quarto|1/4)\b"),
    (3,4,r"\b(?:tres quartos|3/4)\b",r"\b(?:three[- ]quarters|tres quartos|3/4)\b"),
]

def propose(scene,fact,frames):
    if fact.get("descricao")!=scene.get("texto") or fact.get("id")!=scene["unidade"].split(":")[0]:
        raise ValueError("E411-RATIO-FACT")
    s=norm(scene["texto"])
    if re.search(r"\b(?:nao|menos de|mais de|entre|ate|ou|dobro|aumentou|diminuiu)\b",s):
        return None
    hits=[(n,d,a) for n,d,p,a in FRACTIONS if re.search(p,s)]
    if len(hits)!=1 or not 90<=frames<=240:return None
    n,d,pat=hits[0]
    cur=fact.get("curadoria_documental") or {}
    if cur.get("texto_revisado")!=scene["texto"]:return None
    for source in cur.get("fontes",[]):
        if not valid_url(source.get("url")):continue
        for anchor in source.get("ancoras",[]):
            if isinstance(anchor,str) and re.search(pat,norm(anchor)):
                return {"schema":"coringa.e411.proportion.private.v1","publish":False,"numerator":n,"denominator":d,
                        "approximate":bool(re.search(r"\b(?:cerca de|aproximadamente|quase)\b",s)),
                        "frames":frames,"source":source["url"],"anchor":anchor,
                        "fact":scene["texto"],"unit":scene["unidade"],"coverage_credit":False,
                        "semantic_review":"PENDING"}
    return None

def render(q,dest):
    from scripts.complemento_autonomo_e405 import technical
    dest.mkdir(parents=True,exist_ok=True)
    props=dest/"props.json"; clip=dest/"proportion.mp4"
    props.write_text(json.dumps(q,ensure_ascii=False),encoding="utf8")
    subprocess.run(["npx","--no-install","remotion","render","remotion/src/e411-proportion-index.tsx","ProportionE411",
                    str(clip.resolve()),"--props="+str(props.resolve()),"--codec=h264","--crf=20","--concurrency=1","--log=error"],
                    cwd="motor4",check=True,timeout=360)
    proof=technical(clip,q["frames"])
    with clip.open("rb") as f: digest=hashlib.file_digest(f,"sha256").hexdigest()
    return {"state":"PRIVATE_TECHNICAL_PROOF","sha256":digest,"frames":q["frames"],
            "technical":proof,"coverage_credit":False,"semantic_review":"PENDING"}

def main(root,out):
    out.mkdir(parents=True,exist_ok=True);rows=[]
    for p in sorted(root.rglob("plano-compositor.json")):
        plan=json.loads(p.read_text());b=json.loads(p.with_name("brief.json").read_text())
        if plan.get("publicar") is not False or b.get("publicar") is not False or b["caso"]["id"]!=plan["caso"]:raise ValueError("E411-RATIO-SCOPE")
        facts={f["id"]:f for f in b["caso"]["fatos"]}
        for c in plan["cenas"]:
            for x in c["planos"]:
                if x["tipo"]!="esquema":continue
                q=propose(c,facts[c["unidade"].split(":")[0]],x["ate_q"]-x["de_q"])
                row={"case":plan["caso"],"unit":c["unidade"],"state":"REQUIRES_STRUCTURED_SCHEME","coverage_credit":False}
                if q:
                    try:
                        row.update(render(q,out/plan["caso"]/c["unidade"].replace(":","-")))
                    except (ValueError,RuntimeError,OSError,subprocess.SubprocessError) as e:
                        row.update(state="BLOCKED",reason=str(e)[:400])
                rows.append(row);print("E411 PROPORTION",json.dumps(row,ensure_ascii=False),flush=True)
    (out/"summary.json").write_text(json.dumps({"rows":rows,"publish":False,"coverage_credit":False},ensure_ascii=False,indent=2))
    if any(x["state"]=="BLOCKED" for x in rows):raise SystemExit(1)

if __name__=="__main__":
    import sys
    main(Path(sys.argv[1]),Path(sys.argv[2]))
