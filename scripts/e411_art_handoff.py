"""Private art handoff for E411 metadata, without granting editorial approval.

The input is the actual E411 plan, not a manually authored topic brief. Native
locator candidates use the same Atlas fiscal and Remotion renderer as E410.
A source URL supplied by E411 is a provenance claim, NOT independent review.
No unreviewed native scheme or media gets coverage credit.
"""
import hashlib
import json
import math
import re
import subprocess
from pathlib import Path
from urllib.parse import urlsplit

SCHEMA = "coringa.e411.plano_compositor.v1"
RASTERS = ("bmng_asia_continente", "ne2_asia_leste", "ne2_pacifico", "ne2_mundo")
HEX = re.compile(r"[0-9a-f]{64}\Z")


def valid_url(value):
    if not isinstance(value, str):
        return False
    p = urlsplit(value)
    return p.scheme == "https" and bool(p.hostname) and not p.username and not p.password


def integer(value):
    return type(value) is int


def locator_spec(place):
    if not isinstance(place, dict):
        raise ValueError("E411-ART-MISSING-LOCATION")
    xy = place.get("lonlat")
    label = place.get("titulo")
    if (not isinstance(xy, (tuple, list)) or len(xy) != 2
            or any(type(x) not in (float, int) or not math.isfinite(x) for x in xy)
            or not -180 <= xy[0] <= 180 or not -85 < xy[1] < 85
            or not isinstance(label, str) or not label.strip() or len(label) > 100
            or not valid_url(place.get("fonte"))):
        raise ValueError("E411-ART-LOCATION-PROVENANCE")
    return {"name": label.strip(), "lon": xy[0], "lat": xy[1], "source": place["fonte"]}


def audit(plan, acquisition):
    if plan.get("schema") != SCHEMA or plan.get("publicar") is not False or plan.get("fps") != 30:
        raise ValueError("E411-ART-SCHEMA-OR-SCOPE")
    if acquisition.get("publicar") is not False:
        raise ValueError("E411-ART-ACQUISITION-SCOPE")
    frames = plan.get("quadros")
    if not integer(frames) or frames < 1 or not isinstance(plan.get("cenas"), list):
        raise ValueError("E411-ART-TIMELINE")
    if not isinstance(plan.get("duracao_s"), (int, float)) or abs(plan["duracao_s"] - frames / 30) > .011:
        raise ValueError("E411-ART-DURATION")
    inventory = {}
    for a in acquisition.get("originais", []):
        inventory.setdefault(a.get("sha256"), []).extend(a.get("janelas", []))
    cursor = 0
    rows, used, units = [], {}, set()
    for c in plan["cenas"]:
        start, end = c.get("de_q"), c.get("ate_q")
        unit = c.get("unidade")
        if (not isinstance(unit, str) or unit in units or not integer(start) or not integer(end)
                or start != cursor or end <= start or not c.get("texto") or not c.get("passagens")):
            raise ValueError("E411-ART-SCENE-TIMELINE-OR-FACT")
        units.add(unit)
        pc = start
        for i, p in enumerate(c.get("planos", [])):
            a, b = p.get("de_q"), p.get("ate_q")
            if not integer(a) or not integer(b) or a != pc or b <= a or b > end:
                raise ValueError(f"E411-ART-PLAN-TIMELINE {unit}/{i} {a!r}:{b!r} cursor={pc} end={end}")
            pc = b
            q = b - a
            row = {"unit": unit, "index": i, "frames": q, "type": p.get("tipo"), "action": None,
                   "coverage_credit": False, "publish": False}
            kind = row["type"]
            if kind in ("photo", "video"):
                sha, t, cap = p.get("sha256"), p.get("inicio_na_fonte_s"), p.get("capacidade_s")
                # E411 acquisition janelas_de emits null for still images;
                # a numeric source offset is mandatory only for moving footage.
                # Never coerce null video offsets or grant extra capacity.
                def source_time_ok(value):
                    return (type(value) in (int, float) and math.isfinite(value) and value >= 0
                            if kind == "video" else value is None)

                if (not isinstance(sha, str) or not HEX.fullmatch(sha) or ("inicio_na_fonte_s" not in p or not source_time_ok(t))
                        or type(cap) not in (int, float) or not math.isfinite(cap) or q / 30 > cap + .001):
                    raise ValueError(f"E411-ART-MEDIA-WINDOW {unit}/{i} {kind} start={t!r} cap={cap!r} frames={q}")
                matches = [w for w in inventory.get(sha, [])
                           if "inicio_s" in w and source_time_ok(w["inicio_s"])
                           and (kind == "photo" or abs(w["inicio_s"] - t) < .001)
                           and type(w.get("cap")) in (int, float) and math.isfinite(w["cap"])
                           and w["cap"] + .001 >= q / 30]
                if not matches:
                    row["action"] = "RECOVER_AUTHENTICATED_WINDOW"
                elif c.get("central") and p.get("nivel_triagem") != "COMPATIVEL":
                    row["action"] = "REVIEW_CENTRAL_CONTEXT_ONLY"
                else:
                    row["action"] = "REVIEW_CANONICAL_PIXELS_AND_RIGHTS"
                if kind == "video":
                    if any(t < y - .001 and x < t + q / 30 - .001 for x, y in used.get(sha, [])):
                        row["action"] = "RECOVER_NONOVERLAPPING_WINDOW"
                    used.setdefault(sha, []).append((t, t + q / 30))
                row["sha256"] = sha
                row["framing"] = "PENDING_VERIFIED_ROI"
            elif kind == "atlas_map":
                try:
                    row["point"] = locator_spec(p.get("lugar"))
                    row["action"] = "NATIVE_LOCATOR" if q >= 90 else "REPLAN_SHORT_LOCATOR"
                except ValueError as exc:
                    row["action"] = str(exc)
            elif kind == "esquema":
                # A generic label and prose are not a visual specification.
                # Request explicit fact-bound values, entities and relations.
                row["action"] = "REQUEST_FACT_BOUND_SCHEME"
            else:
                row["action"] = "UNSUPPORTED_VISUAL_TYPE"
            rows.append(row)
        if pc != end:
            raise ValueError("E411-ART-UNCOVERED-FRAMES")
        cursor = end
    if cursor != frames:
        raise ValueError("E411-ART-TOTAL-FRAMES")
    return {"frames": frames, "planned_seconds": frames / 30, "source_state": plan.get("estado"),
            "rows": rows, "canonical_coverage_seconds": None, "publish": False,
            "coverage_credit": False, "human_approval": "PENDING"}


def render_locator(row, dest):
    from PIL import Image
    from io import BytesIO
    from src.v4.formatos import plano as A, ponte_mapa_atlas as B
    from scripts import qa_documentario_geografia_e219 as G
    from scripts.qa_e409_native_commercial import plan
    from scripts.qa_e409_wide_source_pixels import expected, score

    frames = row["frames"]
    span = frames / 30
    errors = []
    for raster in RASTERS:
        spec = {"raster": raster, "points": [row["point"]]}
        try:
            ch, atlas, geo = plan(spec, span=span)
            break
        except (ValueError, KeyError, TypeError, OSError) as exc:
            errors.append(str(exc)[:180])
    else:
        raise ValueError("E411-ART-NO-RASTER " + str(errors[-2:]))
    dest.mkdir(parents=True, exist_ok=True)
    old = G.MAP
    G.MAP = dest
    try:
        clip, proof = G.mapclip(ch, span, plano_resolvido=atlas, documentary_layout=True)
    finally:
        G.MAP = old
    receipt = json.loads(proof.read_text())
    if (receipt.get("quadros_decodificados") != frames or receipt.get("video_sha256") != B.sha256(clip)
            or receipt.get("renderer") != "ATLAS/Formato/PalcoMapa/MapLibre"):
        raise ValueError("E411-ART-NATIVE-RECEIPT")
    cam = A.camera_em(atlas["palco"], .2)
    ws = 512 * 2 ** cam["zoom"]
    box = [160, 500, 920, 1420]
    q = {"safe_slot": box, "center_merc": [
        cam["fx"] + ((box[0] + box[2]) / 2 - cam["ancora"][0]) / ws,
        cam["fy"] + ((box[1] + box[3]) / 2 - cam["ancora"][1]) / ws], "zoom": cam["zoom"]}
    raw = subprocess.check_output(["ffmpeg", "-v", "error", "-ss", "0.2", "-i", str(clip),
                                  "-frames:v", "1", "-f", "image2pipe", "-vcodec", "png", "pipe:1"], timeout=30)
    pix = score(Image.open(BytesIO(raw)).convert("RGB").crop(tuple(box)), expected(spec, q))
    if not pix["pass"]:
        raise ValueError("E411-ART-PIXELS " + str(pix))
    result = {"status": "PRIVATE_DIAGNOSTIC_LOCATOR", "frames": frames, "sha256": receipt["video_sha256"],
              "raster": raster, "geographic_source_review": "PENDING", "source_pixels": pix,
              "coverage_credit": False, "publish": False, "geometry": geo}
    B.jwrite(dest / "handoff.json", result)
    return result


def main():
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("input", type=Path)
    ap.add_argument("output", type=Path)
    ap.add_argument("--render-maps", action="store_true")
    args = ap.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    plans = sorted(args.input.rglob("plano-compositor.json"))
    if not plans:
        raise SystemExit("E411-ART-NO-REAL-PLANS")
    reports = []
    failed = False
    for number, file in enumerate(plans):
        raw = file.read_bytes()
        try:
            result = audit(json.loads(raw), json.loads(file.with_name("aquisicao.json").read_text()))
            result["plan_sha256"] = hashlib.sha256(raw).hexdigest()
            result["case"] = json.loads(raw).get("caso")
            if args.render_maps:
                for i, row in enumerate(result["rows"]):
                    if row["action"] == "NATIVE_LOCATOR":
                        try:
                            row["native"] = render_locator(row, args.output / str(number) / str(i))
                        except (ValueError, RuntimeError, KeyError, TypeError, OSError, subprocess.SubprocessError) as exc:
                            row["native"] = {"status": "BLOCKED", "reason": str(exc)[:400]}
                            failed = True
        except (ValueError, TypeError, KeyError, OSError) as exc:
            result = {"status": "BLOCKED", "reason": str(exc)[:300], "input": str(file.relative_to(args.input))}
            failed = True
        reports.append(result)
        print("E411 ART HANDOFF", json.dumps({"input": str(file.relative_to(args.input)),
              "state": result.get("source_state", result.get("status")), "frames": result.get("frames"),
              "actions": {a: sum(r["action"] == a for r in result.get("rows", []))
                          for a in sorted({r["action"] for r in result.get("rows", [])})},
              "native": [r["native"] for r in result.get("rows", []) if "native" in r],
              "reason": result.get("reason"), "coverage_credit": False}, ensure_ascii=False), flush=True)
    (args.output / "summary.json").write_text(json.dumps({"reports": reports, "publish": False,
        "coverage_credit": False, "human_approval": "PENDING"}, ensure_ascii=False, indent=2))
    if failed:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
