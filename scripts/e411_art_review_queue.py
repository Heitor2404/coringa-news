"""E411: exact per-fact visual review queue from autonomous planning artifacts.
No acquisition, new render, review authorization, or coverage credit here.
The manifest is consumable by an authorized recovery/review worker; raw
producer paths are not trusted and no missing media is considered reviewed.
"""
import hashlib
import json
from pathlib import Path
from collections import Counter
from scripts.e411_art_handoff import audit, valid_url, HEX

SCHEMA = "coringa.e411.art_review_queue.v1"


def read(path):
    return json.loads(Path(path).read_text(encoding="utf8"))


def digest(path):
    with Path(path).open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def packet(plan, acq, brief, candidates, handoff, maproot=None):
    case = brief["caso"]
    case_id = plan["caso"]
    if (brief.get("publicar") is not False or candidates.get("publicar") is not False
            or candidates.get("cobertura_por_metadado") is not False
            or case["id"] != case_id or candidates["caso"] != case_id or handoff["case"] != case_id
            or handoff.get("coverage_credit") is not False):
        raise ValueError("E411-QUEUE-SCOPE")
    current = audit(plan, acq)
    facts = {f["id"]: f for f in case["fatos"]}
    needs = {n["id"]: n for n in case["necessidades"]}
    policy = case["editorial_asset_first"]
    rows = handoff["rows"]
    if [{k: v for k, v in r.items() if k != "native"} for r in rows] != current["rows"]:
        raise ValueError("E411-QUEUE-HANDOFF-DIVERGENCE")
    assets, jobs = {}, []
    k = 0
    for scene in plan["cenas"]:
        unit = scene["unidade"]
        fid = unit.split(":")[0]
        fact = facts[fid]
        cur = fact["curadoria_documental"]
        if fact["descricao"] != scene["texto"] or cur["texto_revisado"] != scene["texto"]:
            raise ValueError("E411-QUEUE-FACT-DIVERGENCE " + unit)
        anchors = [{"url": f["url"], "anchors": f["ancoras"]} for f in cur["fontes"]
                   if valid_url(f["url"]) and isinstance(f.get("ancoras"), list)
                   and f["ancoras"] and all(isinstance(x, str) and x.strip() for x in f["ancoras"])]
        if not anchors:
            raise ValueError("E411-QUEUE-FACT-NO-SOURCE " + unit)
        for p in scene["planos"]:
            row = rows[k]
            job = {"unit": unit, "fact": fid, "speech": scene["texto"], "show": scene["mostrar"],
                   "source_passages": scene["passagens"], "source_anchors": anchors,
                   "fact_review_state": cur["estado"], "frames": [p["de_q"], p["ate_q"]],
                   "kind": row["type"], "action": row["action"],
                   "central": scene["central"], "coverage_credit": False}
            if row["type"] in ("photo", "video"):
                sha = p["sha256"]
                matches = []
                for nid, x in candidates["necessidades"].items():
                    if policy["review_units"].get(nid) != unit or fid not in needs[nid]["fatos"]:
                        continue
                    for item in x["candidatos"]:
                        c = item["candidato"]
                        if c["aquisicao"]["sha256"] != sha or c.get("pagina") != p.get("pagina"):
                            continue
                        t = p["inicio_na_fonte_s"]
                        if not any(abs(s - (t if t is not None else 0)) < .001 for s in item["inicios"]):
                            continue
                        matches.append((nid, c))
                if not matches:
                    job["action"] = "RECOVER_EXACT_CANDIDATE_BINDING"
                else:
                    nid, c = sorted(matches, key=lambda x: x[0])[0]
                    meta = c["aquisicao"]
                    entry = assets.setdefault(sha, {"sha256": sha, "bytes": meta.get("bytes"),
                        "filename": Path(c["local_source"]).name, "references": [], "uses": []})
                    if entry["bytes"] != meta.get("bytes"):
                        raise ValueError("E411-QUEUE-BYTES-DIVERGENCE " + sha)
                    ref = {"page": c.get("pagina"), "media_url": c.get("url"),
                           "acquired_url": meta.get("url_adquirida"), "license_declared": c.get("licenca"),
                           "credit_declared": c.get("credito"), "provider": c.get("fonte")}
                    if ref not in entry["references"]:
                        entry["references"].append(ref)
                    entry["uses"].append({"unit": unit, "need": nid, "start_s": p["inicio_na_fonte_s"],
                                          "frames": p["ate_q"] - p["de_q"]})
                    job.update(need=nid, sha256=sha, original_state="RESTORE_BYTES_BY_SHA",
                               review_state="CANONICAL_REVIEW_REQUIRED",
                               source_offset_s=p["inicio_na_fonte_s"], framing="REVIEWED_ROI_REQUIRED",
                               visual_need=needs[nid]["mostrar"])
            elif row["type"] == "atlas_map":
                locators = [n for n in case.get("atlas_reviews", []) if
                            policy["complement_units"].get(n["need_id"]) == unit and
                            n["fatos"] == [fid] and n["case_id"] == case_id]
                native = row.get("native") or {}
                if len(locators) == 1 and native.get("status") == "PRIVATE_DIAGNOSTIC_LOCATOR":
                    loc = locators[0]
                    pt = row["point"]
                    if (loc["fonte_localizacao"] != pt["source"] or
                        any(abs(a - b) > .000011 for a, b in zip(loc["atlas"]["lonlat"], [pt["lon"], pt["lat"]]))):
                        raise ValueError("E411-QUEUE-LOCATION-DIVERGENCE " + unit)
                    if maproot is None:
                        raise ValueError("E411-QUEUE-MAP-ARTIFACT-MISSING")
                    folder = Path(maproot) / str(k)
                    clip, receipt = folder / "mapa.mp4", read(folder / "comprovante_atlas.json")
                    sha = native["sha256"]
                    if (not HEX.fullmatch(sha) or digest(clip) != sha or receipt["video_sha256"] != sha
                            or receipt["quadros_decodificados"] != row["frames"]
                            or receipt["renderer"] != "ATLAS/Formato/PalcoMapa/MapLibre"
                            or native["source_pixels"]["pass"] is not True):
                        raise ValueError("E411-QUEUE-MAP-RECEIPT")
                    job.update(need=loc["need_id"], sha256=sha, visual_need=loc["mostrar"],
                               action="REUSE_VERIFIED_NATIVE_PENDING_FACT_REVIEW",
                               artifact_path=str(clip), geographic_source=pt["source"])
                else:
                    job["action"] = "RECOVER_EXACT_LOCATOR_BINDING"
            elif row["type"] == "esquema":
                job.update(action="BUILD_FACT_BOUND_SCHEME",
                    specification_required=["visual_entities", "explicit_relations", "source_anchor_per_claim",
                                            "scale_or_not_to_scale", "timed_visual_beats"],
                    unsupported_claims="DO_NOT_INVENT", editorial_review="REQUIRED_BEFORE_RENDER")
            jobs.append(job)
            k += 1
    return {"schema": SCHEMA, "case": case_id, "source_state": plan["estado"],
            "publish": False, "coverage_credit": False, "canonical_review": "PENDING",
            "jobs": jobs, "unique_originals": assets,
            "counts": dict(Counter(j["action"] for j in jobs))}


def main():
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("inputs", type=Path)
    ap.add_argument("art", type=Path)
    ap.add_argument("out", type=Path)
    args = ap.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    summary = read(args.art / "summary.json")
    if summary.get("coverage_credit") is not False or summary.get("publish") is not False:
        raise ValueError("E411-QUEUE-ART-SCOPE")
    inputs = sorted(args.inputs.rglob("plano-compositor.json"))
    if not inputs or len(inputs) != len(summary["reports"]):
        raise ValueError("E411-QUEUE-INPUT-COUNT")
    results, failed = [], False
    for p in inputs:
        try:
            matched = [(i, r) for i, r in enumerate(summary["reports"]) if r.get("plan_sha256") == digest(p)]
            if len(matched) != 1:
                raise ValueError("E411-QUEUE-PLAN-SHA")
            i, r = matched[0]
            data = packet(read(p), read(p.with_name("aquisicao.json")), read(p.with_name("brief.json")),
                          read(p.with_name("revisao-dirigida-candidatos.json")), r, args.art / str(i))
            (args.out / (data["case"] + ".json")).write_text(json.dumps(data, ensure_ascii=False, indent=2))
            result = {"case": data["case"], "unique_originals": len(data["unique_originals"]),
                      "uses": sum(len(x["uses"]) for x in data["unique_originals"].values()),
                      "counts": data["counts"], "coverage_credit": False}
        except (ValueError, KeyError, TypeError, OSError) as exc:
            result = {"input": str(p.relative_to(args.inputs)), "error": str(exc)[:500]}
            failed = True
        results.append(result)
        print("E411 ART QUEUE", json.dumps(result, ensure_ascii=False), flush=True)
    (args.out / "summary.json").write_text(json.dumps({"results": results, "publish": False,
                                                      "coverage_credit": False}, ensure_ascii=False, indent=2))
    if failed:
        raise SystemExit(1)

if __name__ == "__main__":
    main()
