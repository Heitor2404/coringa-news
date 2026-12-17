"""E414: exact, private incremental voice assembly; no GPU submission here."""
import json, wave, zipfile
from pathlib import Path
from scripts import e414_voice_delta as D
from src.voz_voxcpm_e412 import MODEL_ID

def read(path):
    return json.loads(Path(path).read_text())

def write(path, value):
    with Path(path).open("x") as f:
        json.dump(value, f, ensure_ascii=False, indent=2)

def pcm(path):
    with wave.open(str(path), "rb") as f:
        if (f.getnchannels(), f.getsampwidth(), f.getframerate()) != (1, 2, D.REFERENCE_RATE):
            raise ValueError("E414_ASSEMBLY_PCM_FORMAT")
        data = f.readframes(f.getnframes())
    if not data or len(data) % 2:
        raise ValueError("E414_ASSEMBLY_PCM_EMPTY")
    return data

def assemble(archive, request, old_request, generated, out, *, expected_audio=D.OLD_AUDIO):
    # Recompute the plan from the authenticated archive, never trust supplied action flags.
    delta = D.analyze(archive, request, old_request, expected_audio=expected_audio)
    generated, out = Path(generated), Path(out)
    expected = {r["key"] for r in delta["rows"] if r["action"] != "REUSE_EXACT_PCM"}
    if not generated.is_dir() or {p.name for p in generated.iterdir()} != expected:
        raise ValueError("E414_ASSEMBLY_NEW_SET")
    parts, timings, provenance = [], [], []
    with zipfile.ZipFile(archive) as z:
        for row in delta["rows"]:
            k, text = row["key"], row["text"]
            reused = row["action"] == "REUSE_EXACT_PCM"
            if reused:
                b = z.read(k + ".pcm")
                if D.sha(b) != row["pcm_sha256"] or len(b) != 2 * row["frames"]:
                    raise ValueError("E414_ASSEMBLY_REUSED_HASH")
                infer = 0.0
                source = expected_audio
            else:
                root = generated / k
                if not root.is_dir() or root.is_symlink():
                    raise ValueError("E414_ASSEMBLY_NEW_FOLDER")
                wav = root / "voz.wav"
                r, s = read(root / "voz.json"), read(root / "summary.json")
                source = D.sha(wav.read_bytes())
                if (r.get("text") != text or r.get("text_sha256") != D.sha(text.encode())
                    or r.get("audio_sha256") != source or s.get("audio_sha256") != source
                    or r.get("publish") is not False or s.get("publish") is not False
                    or r.get("model") != MODEL_ID or r.get("revision") != D.REVISION or s.get("revision") != D.REVISION
                    or r.get("reference_sha256") != D.REFERENCE_SHA or s.get("reference_sha256") != D.REFERENCE_SHA
                    or r.get("device") != "cuda" or r.get("reference_conditioning") is not True
                    or r.get("inference_steps") != 10 or r.get("tempo_multiplier") != 1
                    or s.get("status") != "SYNTHESIS_COMPLETE_PENDING_ASR"
                    or r.get("experimental_profile") is not False
                    or r.get("rate") != D.REFERENCE_RATE
                    or len(r.get("chunks", [])) != 1 or r["chunks"][0].get("text") != text
                    or r["chunks"][0].get("index") != 0):
                    raise ValueError("E414_ASSEMBLY_NEW_BINDING")
                b = pcm(wav)
                seconds = len(b) / (2 * D.REFERENCE_RATE)
                if any(abs(float(x) - seconds) > .001 for x in
                       (r["duration_s"], s["duration_s"], r["chunks"][0]["duration_s"])):
                    raise ValueError("E414_ASSEMBLY_NEW_DURATION")
                infer = float(r["chunks"][0]["inference_s"])
                if not 0 <= infer < 3600:
                    raise ValueError("E414_ASSEMBLY_NEW_INFERENCE")
            parts.append(b)
            timings.append({"index": row["index"], "text": text, "duration_s": len(b)/(2*D.REFERENCE_RATE),
                            "inference_s": infer, "cache_hit": reused})
            provenance.append({"index": row["index"], "key": k, "pcm_sha256": D.sha(b),
                               "source_audio_sha256": source, "reused": reused})
    gap = b"\0" * (2 * round(.18 * D.REFERENCE_RATE))
    data = gap.join(parts)
    duration = len(data) / (2 * D.REFERENCE_RATE)
    out.mkdir(parents=True, exist_ok=False)
    wav = out / "voz.wav"
    with wave.open(str(wav), "wb") as f:
        f.setnchannels(1); f.setsampwidth(2); f.setframerate(D.REFERENCE_RATE)
        f.writeframes(data)
    if pcm(wav) != data:
        raise ValueError("E414_ASSEMBLY_ROUNDTRIP")
    audio_sha = D.sha(wav.read_bytes())
    common = {"publish": False, "production_authorized": False, "audio_sha256": audio_sha,
              "duration_s": duration, "revision": D.REVISION, "reference_sha256": D.REFERENCE_SHA,
              "assembly_mode": "EXACT_GPU_PCM_DELTA"}
    receipt = {**common, "model": MODEL_ID, "text": request["text"], "text_sha256": request["text_sha256"],
               "chunks": timings, "device": "cuda", "inference_steps": 10, "reference_conditioning": True,
               "experimental_profile": False, "rate": D.REFERENCE_RATE, "tempo_multiplier": 1,
               "voice_identity": request["voice_profile"], "status": "SYNTHESIZED_PENDING_TRANSCRIPTION"}
    summary = {**common, "status": "SYNTHESIS_COMPLETE_PENDING_ASR", "inference_s": sum(t["inference_s"] for t in timings),
               "reused_chunks": delta["reused_chunks"], "new_chunks": delta["new_chunks"]}
    write(out / "voz.json", receipt); write(out / "summary.json", summary)
    status = {"publish": False, "plan_sha256": request["plan_sha256"], "text_sha256": request["text_sha256"],
              "audio_sha256": audio_sha, "duration_s": duration, "reused_chunks": delta["reused_chunks"],
              "new_chunks": delta["new_chunks"], "minimum_met": duration >= 60,
              "status": "MEASURED_PENDING_INDEPENDENT_ASR" if duration >= 60 else "BLOCKED_REAL_VOICE_UNDER_60"}
    write(out / "provenance.json", {**status, "rows": provenance})
    return status
