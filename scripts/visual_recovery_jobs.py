"""Fila de geração visual a custo zero: cache -> Kaggle (cota gratuita) -> CPU -> adiar.

Reaproveita o contrato do ChatGPT (prepare/finalize, máscaras e recomposição dos
pixels originais). Só usa capacidade gratuita declarada; sem cota, a tarefa é ADIADA
com rota nativa segura. Todo resultado sai PENDING, sem crédito factual.
"""
import argparse, base64, contextlib, csv, fcntl, hashlib, json, os, re, shutil, subprocess, sys, time, urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path
from scripts.visual_recovery_contract import plan

HERE = Path(__file__).resolve().parent
WEIGHTS = json.loads((HERE / "visual_recovery_weights.json").read_text())
SIZE = {"outpaint": (432, 768), "animate": (576, 1024)}
PROFILE = {"leve": (480, 832), "nativo": (704, 1280)}  # leve: reserva em CPU; nativo: resolução de treino, só GPU
FPS = {"outpaint": 16, "animate": 24}
MAX_FRAMES = {"outpaint": 81, "animate": 121}
# Margem sob a cota do provedor: nunca consumir a franquia inteira.
LIMITS = {"kaggle": {"week_hours": 20.0, "job_hours": 1.5, "reserve_hours": 2.0},
          "cpu": {"week_hours": 40.0, "job_hours": 5.5, "reserve_hours": 0.0}}
Q8 = "fastwan-ti2v-5b-q8_0.gguf"
EMBEDDED = ["visual_recovery_jobs.py", "visual_recovery_wan_runtime.py", "visual_recovery_contract.py",
            "visual_recovery_executor.py", "visual_recovery_mp4.py", "visual_recovery_harmonize.py", "visual_recovery_weights.json", "visual_recovery_regenerate.py", "visual_recovery_engine.json"]


POST = 4  # versão do acabamento


class Unavailable(RuntimeError): """Provedor sem capacidade gratuita agora; tenta o próximo."""
class Paused(RuntimeError): """Progresso salvo; a próxima execução continua."""


def digest(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""): h.update(b)
    return h.hexdigest()


def write_json(path, data):
    path = Path(path); path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp"); tmp.write_text(json.dumps(data, ensure_ascii=False, indent=1)); os.replace(tmp, path)


def run(*args, timeout=None, **kw): return subprocess.run([str(a) for a in args], check=True, timeout=timeout, **kw)


def normalize(req):
    op = req.get("operation")
    if op not in SIZE: raise ValueError("operation deve ser outpaint ou animate")
    n = req.get("frames", 33)
    if type(n) is not int or n % 4 != 1 or not 5 <= n <= MAX_FRAMES[op]: raise ValueError("frames deve ser 4n+1 no limite")
    if not str(req.get("prompt", "")).strip(): raise ValueError("prompt vazio")
    if req.get("factual_integral"): raise ValueError("prova factual integral não pode ser completada por IA")
    if not req.get("license"): raise ValueError("licença da fonte obrigatória")
    prof = req.get("profile")
    if prof and (prof not in PROFILE or op != "animate"): raise ValueError("perfil inválido")
    blend = req.get("blend", "regenera" if op == "outpaint" else None)
    if op == "outpaint" and blend not in ("regenera", "estrito"): raise ValueError("blend deve ser regenera ou estrito")
    crop = req.get("crop")
    if crop is not None and not (len(crop) == 4 and all(type(v) is int and v >= 0 for v in crop) and crop[0] and crop[1]):
        raise ValueError("crop = [largura, altura, x, y]")
    return {"operation": op, "prompt": " ".join(req["prompt"].split()), "frames": n, "seed": int(req.get("seed", 42)),
            "source_sha256": req["source_sha256"], "start": float(req.get("start", 0)), "crop": crop,
            "license": req["license"], "size": list(PROFILE[prof] if prof else SIZE[op]), **({"profile": prof} if prof else {}), **({"blend": "regenera"} if blend == "regenera" else {})}


def job_key(req, weights=WEIGHTS):
    """Muda com qualquer entrada, peso ou revisão; nunca com o provedor."""
    ident = {"req": {k: v for k, v in req.items() if k != "license"}, "weights": weights[req["operation"]]["files"],
             "engine": weights["sdcpp"]["revision"] if req["operation"] == "animate" else "diffusers-vace-rcm-v1"}
    return hashlib.sha256(json.dumps(ident, sort_keys=True).encode()).hexdigest()[:32]


class Store:
    """Cache por conteúdo, estado por tarefa e livro de cotas com reserva atômica."""
    def __init__(self, root): self.root = Path(root); self.root.mkdir(parents=True, exist_ok=True)
    def job(self, key): p = self.root / "jobs" / key; p.mkdir(parents=True, exist_ok=True); return p
    def state(self, key):
        p = self.root / "jobs" / key / "state.json"; return json.loads(p.read_text()) if p.exists() else {}
    def set(self, key, **data): s = {**self.state(key), **data}; write_json(self.job(key) / "state.json", s); return s

    def cached(self, key):
        d = self.root / "cache" / key
        try: r = json.loads((d / "receipt.json").read_text())
        except (OSError, ValueError): return None
        out = d / "output.mp4"
        if not out.is_file() or digest(out) != r.get("sha256") or r.get("post") != POST: return None  # corrompido ou acabamento antigo
        return {**r, "path": str(out), "cache_hit": True}

    def put(self, key, output, receipt):
        d = self.root / "cache" / key; d.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(output, d / "output.tmp"); os.replace(d / "output.tmp", d / "output.mp4")
        write_json(d / "receipt.json", {**receipt, "sha256": digest(d / "output.mp4"), "key": key}); return self.cached(key)

    @contextlib.contextmanager
    def ledger(self):
        with open(self.root / "ledger.lock", "w") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            p = self.root / "ledger.json"; data = json.loads(p.read_text()) if p.exists() else []
            yield data; write_json(p, data)

    def reserve(self, provider, key, remaining=None, now=None):
        now = now or datetime.now(timezone.utc); lim = LIMITS[provider]
        with self.ledger() as rows:
            mine = [r for r in rows if r["provider"] == provider and datetime.fromisoformat(r["at"]) > now - timedelta(days=7)]
            if any(r["key"] == key and r["state"] == "reserved" for r in mine): return  # mesma tarefa: não cobra de novo
            used = sum(r["hours"] for r in mine)
            if used + lim["job_hours"] > lim["week_hours"]: raise Unavailable(f"{provider}: teto semanal próprio ({used:.1f} h)")
            if remaining is not None and remaining < lim["job_hours"] + lim["reserve_hours"]:
                raise Unavailable(f"{provider}: restam {remaining:.1f} h da cota gratuita")
            rows.append({"provider": provider, "key": key, "at": now.isoformat(), "hours": lim["job_hours"], "state": "reserved", "cost_usd": 0})

    def settle(self, provider, key, hours):
        with self.ledger() as rows:
            for r in rows:
                if r["provider"] == provider and r["key"] == key and r["state"] == "reserved": r.update(hours=round(hours, 3), state="settled")


# ---------- preparação e execução (idênticas em CPU e Kaggle) ----------

def prepare_source(req, source, work):
    """Recorte/trecho editorial explícito, sem perda; hash da fonte conferido antes."""
    if digest(source) != req["source_sha256"]: raise ValueError("SHA da fonte diverge")
    w, h = req["size"]; crop = "crop={}:{}:{}:{}:exact=1".format(*req["crop"]) if req["crop"] else None
    if req["operation"] == "outpaint":
        out = work / "source.mp4"
        vf = ",".join(filter(None, [crop, f"fps={FPS['outpaint']}", f"scale='min(iw,{w * 2})':-2:flags=lanczos"]))
        run("ffmpeg", "-v", "error", "-nostdin", "-y", "-ss", req["start"], "-i", source, "-vf", vf, "-frames:v", req["frames"],
            "-an", "-c:v", "libx264", "-crf", 10, "-pix_fmt", "yuv420p", out, timeout=300)
    else:
        out = work / "source.png"
        vf = ",".join(filter(None, [crop, f"scale={w}:{h}:force_original_aspect_ratio=increase:flags=lanczos", f"crop={w}:{h}"]))
        run("ffmpeg", "-v", "error", "-nostdin", "-y", "-i", source, "-vf", vf, "-frames:v", 1, out, timeout=120)
    return out


def fetch_weights(op, root):
    """Baixa na revisão fixa e confere SHA-256; uma marca evita refazer o hash."""
    from huggingface_hub import HfApi, hf_hub_download, snapshot_download
    paths = {}
    for repo, rev, name, expected in WEIGHTS[op]["files"]:
        if op == "animate" and name.startswith("transformer/") and (Path(root) / Q8).exists(): continue  # já quantizado
        folder = Path(root) / repo.replace("/", "--")
        if op == "outpaint" and repo.startswith("Wan-AI/"):
            snapshot_download(repo, revision=rev, local_dir=folder, allow_patterns=["*.json", "tokenizer/*"])
        p = Path(hf_hub_download(repo, name, revision=rev, local_dir=folder))
        if expected is None:  # pino pendente: exige ao menos o SHA publicado e o registra
            info = HfApi().model_info(repo, revision=rev, files_metadata=True)
            expected = next(s.lfs.sha256 for s in info.siblings if s.rfilename == name)
            print(json.dumps({"event": "fixar_peso", "repo": repo, "rev": info.sha, "file": name, "sha256": expected}), flush=True)
        mark = p.with_name(p.name + ".ok")
        if not (mark.exists() and mark.read_text() == expected):
            if digest(p) != expected: p.unlink(); raise ValueError(f"SHA do peso diverge: {name}")
            mark.write_text(expected)
        paths[name] = p
    return paths


def prebuilt_sdcpp(root, device):
    """Binário pronto, fixado por SHA e testado antes do uso. None = compilar como antes."""
    man = HERE / "visual_recovery_engine.json"
    if not man.exists(): return None
    man = json.loads(man.read_text())
    if man["revision"] != WEIGHTS["sdcpp"]["revision"]: return None
    flags = Path("/proc/cpuinfo").read_text() if Path("/proc/cpuinfo").exists() else ""
    name = "cuda13-sm75" if device == "cuda" else "cpu-avx512" if all(f" {x}" in flags for x in ("avx512f", "avx512bw", "avx512vl", "avx512_vnni")) else "cpu-avx2"
    b = man["builds"].get(name)
    if not b: return None
    cli = Path(root) / "motor" / name / "sd-cli"
    try:
        if not (cli.exists() and digest(cli) == b["sha256"]):
            import lzma
            cli.parent.mkdir(parents=True, exist_ok=True); xz = cli.with_suffix(".xz"); fetch({"source_url": b["url"]}, xz)
            if digest(xz) != b["xz_sha256"]: raise ValueError("SHA do motor pronto diverge")
            cli.write_bytes(lzma.decompress(xz.read_bytes())); xz.unlink(); cli.chmod(0o755)
            if digest(cli) != b["sha256"]: raise ValueError("SHA do motor diverge")
        subprocess.run([str(cli), "--help"], env=engine_env(), check=True, capture_output=True, timeout=60)
        print(json.dumps({"event": "motor_pronto", "build": name}), flush=True); return cli
    except (OSError, ValueError, subprocess.SubprocessError) as e:
        print(json.dumps({"event": "motor_pronto_indisponivel", "build": name, "reason": f"{type(e).__name__}: {e}"[:200]}), flush=True); return None


def engine_env():
    """Reaproveita as bibliotecas CUDA que o PyTorch do ambiente já instalou."""
    import site
    roots = [Path(p) / "nvidia" for p in {*site.getsitepackages(), site.getusersitepackages()}]
    libs = [str(d) for r in roots if r.is_dir() for d in sorted(r.glob("*/lib")) if any(d.glob("*.so*"))]
    return {**os.environ, "LD_LIBRARY_PATH": ":".join([*filter(None, [os.environ.get("LD_LIBRARY_PATH")]), *libs])}


def build_sdcpp(root, device):
    if ready := prebuilt_sdcpp(root, device): return ready
    src = Path(root) / "sdcpp"; cli = src / "build" / "bin" / "sd-cli"; conf = WEIGHTS["sdcpp"]
    if cli.exists(): return cli
    shutil.rmtree(src, ignore_errors=True); src.mkdir(parents=True)
    git = lambda *a: run("git", "-C", src, *a, timeout=600)
    git("init", "-q"); git("fetch", "-q", "--depth", 1, conf["repo"], conf["revision"]); git("checkout", "-q", "FETCH_HEAD")
    git("submodule", "update", "-q", "--init", "--depth", 1, "ggml", "thirdparty/libwebm", "thirdparty/libwebp")
    extra = []
    if device == "cuda":
        # Contêiner traz só libcuda.so.1 (do driver); o CMake procura libcuda.so.
        found = [Path(m) for m in re.findall(r"=> (\S*libcuda\.so\.1)", subprocess.run(["ldconfig", "-p"], capture_output=True, text=True).stdout)]
        for d in [*os.environ.get("LD_LIBRARY_PATH", "").split(":"), "/usr/local/nvidia/lib64", "/usr/lib64-nvidia", "/usr/lib/x86_64-linux-gnu"]:
            if d and (Path(d) / "libcuda.so.1").exists(): found.append(Path(d) / "libcuda.so.1")
        if not found: raise RuntimeError("libcuda.so.1 ausente")
        link = src / "driver" / "libcuda.so"; link.parent.mkdir(); link.symlink_to(found[0])
        extra = ["-DSD_CUDA=ON", "-DCMAKE_CUDA_ARCHITECTURES=75", "-DSD_CUDA_CUTLASS_PATH=", f"-DCUDA_cuda_driver_LIBRARY={link}"]
    run("cmake", "-S", src, "-B", src / "build", "-DCMAKE_BUILD_TYPE=Release", "-DSD_BUILD_SERVER=OFF",
        *extra, timeout=600, stdout=subprocess.DEVNULL)
    run("cmake", "--build", src / "build", "-j", os.cpu_count() or 2, "--target", "sd-cli", timeout=3600, stdout=subprocess.DEVNULL)
    return cli


def animate_command(cli, w, req, image, out, device, frames=None):
    """Preset oficial FastWan: 3 passos, LCM em flow, CFG 1 (sem prompt negativo)."""
    a = [cli, "-M", "vid_gen", "--diffusion-model", w["q8"], "--vae", w["VAE/Wan2.2_VAE.safetensors"], "--t5xxl", w["umt5-xxl-encoder-Q8_0.gguf"],
         "-i", image, "-p", req["prompt"], "--sampling-method", "lcm", "--steps", 3, "--cfg-scale", 1, "--sigmas", "1,0.757,0.522,0",
         "-W", req["size"][0], "-H", req["size"][1], "--video-frames", frames or req["frames"], "--fps", FPS["animate"], "-s", req["seed"],
         "--diffusion-fa", "--vae-tiling", "--vae-tile-size", "256x256", "-o", out / "%05d.png"]
    if req.get("profile") == "leve": a += ["--tae", w["tae"]]
    return [str(x) for x in a + (["--offload-to-cpu"] if device == "cuda" else ["--mmap"])]


def encode(folder, out, fps):
    run("ffmpeg", "-v", "error", "-nostdin", "-y", "-framerate", fps, "-pattern_type", "glob", "-i", f"{folder}/*.png", "-an",
        "-c:v", "libx264", "-crf", 12, "-preset", "slow", "-pix_fmt", "yuv420p", "-movflags", "+faststart", out, timeout=600)


def generate(req, source, work, device, weights_root, budget=None):
    """Inferência efetiva. Retomável: cada fase pronta é pulada."""
    t0 = time.time(); left = lambda: None if budget is None else max(60, int(budget - (time.time() - t0)))
    work = Path(work); raw = work / "raw.mp4"
    if raw.exists(): return raw
    marks = []; mark = lambda n: (marks.append([n, round(time.time() - t0, 1)]), write_json(work / "timings.json", marks))
    cli = build_sdcpp(weights_root, device) if req["operation"] == "animate" else None; mark("motor")  # falha antes de baixar 17 GB
    w = fetch_weights(req["operation"], weights_root); mark("pesos")
    if req["operation"] == "outpaint":
        from scripts.visual_recovery_mp4 import prepare
        prep = work / "contract"
        if not (prep / "mask.mp4").exists(): shutil.rmtree(prep, ignore_errors=True); prepare(source, prep, req["frames"])
        if req.get("blend") == "regenera":
            from scripts.visual_recovery_harmonize import widen_masks
            widen_masks(prep / "source", prep / "prep/mask")
        (work / "prompt.txt").write_text(req["prompt"]); repo = Path(weights_root) / "Wan-AI--Wan2.1-VACE-1.3B-diffusers"
        for phase, extra in (("text", ["--prompt-file", work / "prompt.txt"]), ("condition", ["--prep", prep / "prep"]),
                             ("denoise", ["--distilled", w["rCM_Wan2.1_T2V_1.3B_480p.pt"], "--seed", req["seed"]]), ("decode", [])):
            if phase == "denoise" and budget: extra = [*extra, "--budget-seconds", left()]
            r = subprocess.run([str(x) for x in [sys.executable, HERE / "visual_recovery_wan_runtime.py", phase, "--work", work, "--repo", repo,
                                                  "--device", device, *extra]], stderr=subprocess.PIPE, text=True, timeout=left())
            if "PAUSED_RESUMABLE" in r.stderr: raise Paused(phase)
            mark(phase)
            if r.returncode: sys.stderr.write(r.stderr[-4000:]); raise RuntimeError(f"falha na fase {phase}: {r.returncode}")
    else:
        q8 = Path(weights_root) / Q8
        if not q8.exists():
            tmp = q8.with_name("tmp-" + q8.name)
            run(cli, "-M", "convert", "--diffusion-model", w["transformer/diffusion_pytorch_model.safetensors"], "--type", "q8_0", "-o", tmp, timeout=1800, env=engine_env())
            os.replace(tmp, q8)
            w["transformer/diffusion_pytorch_model.safetensors"].unlink()  # 10 GB que não serão mais lidos
        mark("quantizacao")
        if req.get("profile") == "leve":
            tae = Path(weights_root) / "taew2_2.safetensors"
            if not tae.exists(): fetch({"source_url": WEIGHTS["tae"]["url"]}, tae)
            if digest(tae) != WEIGHTS["tae"]["sha256"]: tae.unlink(); raise ValueError("SHA do TAEHV diverge")
            w["tae"] = tae
        w["q8"] = q8; out = work / "generated"; shutil.rmtree(out, ignore_errors=True); out.mkdir()
        run(*animate_command(cli, w, req, source, out, device), timeout=left(), env=engine_env()); mark("inferencia")
    frames = sorted((work / "generated").glob("*.png"))
    if len(frames) != req["frames"]: raise RuntimeError(f"NO_GENERATED_MEDIA: {len(frames)} quadros")
    tmp = work / "raw.tmp.mp4"; encode(work / "generated", tmp, FPS[req["operation"]]); os.replace(tmp, raw)
    return raw


def measure(path):
    """Sinais técnicos (não são aprovação): movimento, quadros congelados e preto."""
    r = subprocess.run(["ffmpeg", "-nostdin", "-i", str(path), "-vf", "scale=216:-2,format=gray,tblend=all_mode=difference,signalstats,metadata=print:key=lavfi.signalstats.YAVG",
                        "-f", "null", "-"], capture_output=True, text=True, timeout=300).stderr
    v = [float(x) for x in re.findall(r"YAVG=([\d.]+)", r)]
    return {"mean_motion": round(sum(v) / max(1, len(v)), 3), "frozen_ratio": round(sum(x < .05 for x in v) / max(1, len(v)), 3)}


def masterize(store, key, req, source):
    """Master 1080x1920/30 fps ao lado do candidato em cache. Idempotente; falha não invalida a cena."""
    from scripts import visual_recovery_master as M
    d = store.root / "cache" / key; out, rec = d / "master.mp4", d / "master.json"
    with contextlib.suppress(OSError, ValueError, KeyError):
        r = json.loads(rec.read_text())
        if (digest(out) == r["sha256"] and r["candidate_sha256"] == digest(d / "output.mp4")
                and r["source_sha256"] == req["source_sha256"] and r["start_s"] == req["start"]
                and r.get("crop") == req["crop"] and r.get("publish") is False
                and r.get("coverage_credit") is False and r.get("cost_usd") == 0): return r
    out.unlink(missing_ok=True)
    r = M.build(d / "output.mp4", source, out, start_s=req["start"], crop=req["crop"], source_sha=req["source_sha256"]); write_json(rec, r); return r


def blend(c, raw, final, frames, finalize):
    """Harmoniza a emenda; se não melhorar, mantém a saída original do modelo."""
    from scripts.visual_recovery_harmonize import harmonize
    g = c / "raw_frames"; g.mkdir()
    run("ffmpeg", "-v", "error", "-nostdin", "-y", "-i", raw, "-vf", "scale=432:768", "-fps_mode", "passthrough", g / "%05d.png", timeout=300)
    seam = harmonize(c / "source", g, c / "tone")
    if seam["seam_after"] < seam["seam_before"]:
        raw = c / "tone.mp4"
        run("ffmpeg", "-v", "error", "-nostdin", "-y", "-framerate", FPS["outpaint"], "-i", c / "tone/%05d.png", "-c:v", "libx264rgb", "-crf", 0, "-pix_fmt", "rgb24", raw, timeout=300)
    return {**finalize(c, raw, final, frames), **seam}


def regenerated(c, raw, final):
    """Perfil aprovado: sem colagem dura. Só 'exact_core' é pixel original."""
    from scripts.visual_recovery_harmonize import regenerate
    g = c / "raw_frames"; g.mkdir()
    run("ffmpeg", "-v", "error", "-nostdin", "-y", "-i", raw, "-vf", "scale=432:768", "-fps_mode", "passthrough", g / "%05d.png", timeout=300)
    qa = regenerate(c / "source", g, c / "mix")
    run("ffmpeg", "-v", "error", "-nostdin", "-y", "-framerate", FPS["outpaint"], "-i", c / "mix/%05d.png", "-c:v", "libx264rgb", "-crf", 0, "-pix_fmt", "rgb24", final, timeout=300)
    return qa


def finish(req, source, raw, work, provider, seconds, original=None):
    """Recomposição pelo contrato do ChatGPT, sempre no lado confiável.
    Sem recorte, usa o asset original no timestamp exato: é o que e412_recovery_art_bridge confere."""
    work = Path(work); final = work / "final.mp4"; final.unlink(missing_ok=True); qa = {}
    if req["operation"] == "outpaint":
        from scripts.visual_recovery_mp4 import finalize, prepare
        c = work / "finish"; shutil.rmtree(c, ignore_errors=True)
        if original and not req["crop"]: prepare(original, c, req["frames"], req["start"])
        else: prepare(source, c, req["frames"])
        qa = regenerated(c, raw, final) if req.get("blend") == "regenera" else blend(c, raw, final, req["frames"], finalize)
    else:
        from scripts.visual_recovery_harmonize import match_photo
        c = work / "finish"; shutil.rmtree(c, ignore_errors=True); (c / "raw").mkdir(parents=True)
        run("ffmpeg", "-v", "error", "-nostdin", "-y", "-i", raw, "-fps_mode", "passthrough", c / "raw/%05d.png", timeout=300)
        qa = match_photo(source, c / "raw", c / "tone"); encode(c / "tone", final, FPS["animate"])
    op = {"outpaint": "video_outpaint", "animate": "image_to_video"}[req["operation"]]
    return final, {"operation": op, "provider": provider, "model": WEIGHTS[req["operation"]]["model"], "request": req, "seconds": round(seconds, 1),
                   "cost_usd": 0, "post": POST, "qa": {**{k: v for k, v in qa.items() if k in ("frames", "mean_frame_delta", "lossless_pixel_roundtrip", "seam_before", "seam_after", "tone_before", "tone_after", "dropped", "exact_core", "color_drift_fixed", "regenerated_margin")}, **measure(final)},
                   "label": "Imagem ampliada por IA" if op == "video_outpaint" else "Animação ilustrativa por IA",
                   "review": "PENDING", "evidence_credit": False, "coverage_credit": False, "publish": False}


# ---------- provedores ----------

class Cpu:
    name = "cpu"
    def __init__(self, weights_root, budget=None): self.weights, self.budget = weights_root, budget
    def produce(self, store, key, req, source, work):
        if req.get("profile") == "nativo": raise Unavailable("cpu: perfil nativo exige GPU")
        mem = int(re.search(r"MemTotal:\s+(\d+)", Path("/proc/meminfo").read_text())[1]) / 1048576
        if mem < 14: raise Unavailable(f"cpu: {mem:.0f} GB de RAM, mínimo 14")
        if shutil.disk_usage(store.root).free < 35e9: raise Unavailable("cpu: menos de 35 GB livres")
        store.reserve("cpu", key); t = time.time()
        try: return generate(req, source, work, "cpu", self.weights, self.budget)
        finally: store.settle("cpu", key, (time.time() - t) / 3600)


class Kaggle:
    """Um kernel privado por tarefa. O slug deriva da chave: reenvio nunca duplica consumo."""
    name = "kaggle"; accelerator = "NvidiaTeslaT4"
    def __init__(self, user=None, cli=("kaggle",), wait=5400, poll=60):
        self.user, self.cli, self.wait, self.poll = user or os.environ.get("KAGGLE_USERNAME"), list(cli), wait, poll

    def resolve_user(self):
        """Usuário vem do próprio token (mesma rota comprovada em submit_kaggle_vace_smoke)."""
        if not self.user:
            r = subprocess.run([sys.executable, "-c", "from kaggle import api; print(api.get_config_value('username'))"], capture_output=True, text=True, timeout=90)
            name = (r.stdout.strip().splitlines() or [""])[-1]
            if r.returncode or not re.fullmatch(r"[A-Za-z0-9_-]{1,64}", name) or name == "None": raise Unavailable("kaggle: autenticação não resolveu o usuário")
            self.user = name
        return self.user

    def call(self, *a):
        r = subprocess.run([*self.cli, *map(str, a)], capture_output=True, text=True, timeout=600)
        return r.returncode, r.stdout + r.stderr

    def remaining(self):
        code, out = self.call("quota", "-v")
        if code: raise Unavailable("kaggle: cota não pôde ser lida; sem leitura, sem envio")
        row = next((r for r in csv.DictReader(out.strip().splitlines()) if r.get("resource") == "GPU" and r.get("remaining")), None)
        if not row: raise Unavailable("kaggle: conta sem cota de GPU")
        return float(str(row["remaining"]).rstrip("h"))

    def status(self, slug):
        code, out = self.call("kernels", "status", slug)
        if code == 0 and (m := re.search(r'has status "(?:KernelWorkerStatus\.)?(\w+)"', out)): return m[1].lower()
        if re.search(r"404|not found|Cannot access kernel", out, re.I): return None
        raise Unavailable("kaggle: estado indeterminado; não reenviar às cegas")

    @staticmethod
    def log_tail(folder, limit=1500):
        """Fim do log do kernel (que não contém credenciais), com caminhos e tokens mascarados."""
        text = "\n".join(p.read_text(errors="replace") for p in sorted(Path(folder).glob("*.log")))
        with contextlib.suppress(ValueError): text = "".join(x.get("data", "") for x in json.loads(text))
        lines = [l for l in text.splitlines() if re.search(r"error|erro|fatal|fail|exception|cuda|memory", l, re.I)][-14:]
        return re.sub(r"(?i)(token|key|authorization)[=: ]+\S+|https?://\S+", "[omitido]", " | ".join(lines))[-limit:] or "log vazio"

    @staticmethod
    def compact(source, folder, limit=520_000):
        """Só o condicionamento viaja (o modelo enxerga 432 px); a recomposição usa o original local."""
        if source.stat().st_size <= limit: return source
        video = source.suffix == ".mp4"
        for q in (14, 18, 22, 26) if video else (2, 4, 7):
            out = folder.parent / ("source-kernel" + (".mp4" if video else ".jpg"))
            extra = ["-vf", "scale=432:-2:flags=lanczos", "-c:v", "libx264", "-crf", q, "-preset", "veryslow"] if video else ["-q:v", q]
            run("ffmpeg", "-v", "error", "-nostdin", "-y", "-i", source, *extra, "-an", out, timeout=300)
            if out.stat().st_size <= limit: break
        return out

    def package(self, req, source, folder, key):
        files = {n: base64.b64encode((HERE / n).read_bytes()).decode() for n in EMBEDDED if (HERE / n).exists()}
        folder.mkdir(parents=True, exist_ok=True); source = self.compact(Path(source), folder)
        payload = json.dumps({"files": files, "req": req, "name": Path(source).name, "source": base64.b64encode(Path(source).read_bytes()).decode()})
        code = KERNEL.replace("__PAYLOAD__", repr(payload))
        if len(code) > 900_000: raise ValueError("fonte grande demais para o kernel; reduza o trecho")
        (folder / "main.py").write_text(code)
        slug = f"coringa-wan-{key[:16]}"
        write_json(folder / "kernel-metadata.json", {"id": f"{self.user}/{slug}", "title": slug, "code_file": "main.py", "language": "python", "kernel_type": "script",
                   "is_private": True, "enable_gpu": True, "enable_internet": True, "machine_shape": self.accelerator, "dataset_sources": [], "competition_sources": [], "kernel_sources": []})
        return f"{self.user}/{slug}"

    def produce(self, store, key, req, source, work):
        if not (os.environ.get("KAGGLE_API_TOKEN") or os.environ.get("KAGGLE_KEY")): raise Unavailable("kaggle: credencial do titular não configurada")
        self.resolve_user()
        folder = work / "kaggle"; slug = self.package(req, source, folder, key); st = self.status(slug)
        if st is None and store.state(key).get("kaggle_submitted"):
            raise Paused("kaggle: envio anterior ainda não confirmado; somente coleta")
        if st is None and not store.state(key).get("kaggle_submitted"):
            store.reserve("kaggle", key, self.remaining())
            store.set(key, kaggle_submitted=slug, kaggle_at=time.time())  # gravado ANTES do envio
            code, out = self.call("kernels", "push", "-p", folder, "--accelerator", self.accelerator, "-t", int(LIMITS["kaggle"]["job_hours"] * 3600))
            if code or "successfully pushed" not in out:
                # A transport failure is not proof that the submission failed.
                # Keep both the reservation and the submitted slug, never retry
                # blindly or fall back to a second inference.
                store.set(key, kaggle_push_uncertain=True)
                raise Paused("kaggle: recibo de envio incerto; somente coleta")
        end = time.time() + self.wait
        while (st := self.status(slug)) not in ("complete", "error", "cancelled", "cancel_acknowledged"):
            if time.time() > end: raise Paused("kaggle em execução: " + slug)
            time.sleep(self.poll)
        dst = work / "kaggle_out"; shutil.rmtree(dst, ignore_errors=True); dst.mkdir()
        code, out = self.call("kernels", "output", slug, "-p", dst, "-o", "-q"); res = dst / "result.json"
        meta = json.loads(res.read_text()) if res.is_file() else {}
        ok = st == "complete" and (dst / "raw.mp4").is_file(); no_gpu = meta.get("boot", {}).get("cuda") is False
        # em falha, o recibo do boot não mede o consumo: cobra o tempo de parede desde o envio
        wall = min(time.time() - (store.state(key).get("kaggle_at") or 0), LIMITS["kaggle"]["job_hours"] * 3600)
        store.settle("kaggle", key, (0 if no_gpu else meta.get("seconds", wall) if ok else wall) / 3600)
        if boot := meta.get("boot"): store.set(key, kaggle_boot=boot)
        if boot and not boot["cuda"]:  # contêiner sem GPU: nada a repetir até o titular liberar a conta
            raise Unavailable(f"kaggle: contêiner sem GPU apesar do pedido (internet={boot['internet']}, torch={boot['torch']}); verificar telefone em kaggle.com/settings")
        raw = dst / "raw.mp4"
        if st != "complete" or not raw.is_file() or digest(raw) != meta.get("sha256"):
            raise Unavailable(f"kaggle: terminou {st} sem resultado íntegro: " + self.log_tail(dst))  # fica registrado; não reenvia sozinho
        store.set(key, kaggle_timings=meta.get("timings"))
        shutil.copyfile(raw, work / "raw.mp4"); return work / "raw.mp4"


KERNEL = '''import base64, hashlib, json, subprocess, sys, time
from pathlib import Path
T = time.time(); P = json.loads(__PAYLOAD__); R = Path("/tmp/coringa"); S = R / "scripts"; S.mkdir(parents=True, exist_ok=True)
for n, d in P["files"].items(): (S / n).write_bytes(base64.b64decode(d))
O = Path("/kaggle/working"); import socket, torch
def net():
    try: socket.create_connection(("huggingface.co", 443), 8).close(); return True
    except OSError: return False
B = {"cuda": torch.cuda.is_available(), "gpus": [torch.cuda.get_device_name(i) for i in range(torch.cuda.device_count())], "torch": torch.__version__, "internet": net()}
print("CORINGA_BOOT", json.dumps(B), flush=True); (O / "result.json").write_text(json.dumps({"boot": B, "seconds": time.time() - T if B["cuda"] else 0}))
if not (B["cuda"] and B["internet"]): sys.exit("SEM_GPU_OU_INTERNET")
(S / "__init__.py").touch(); src = R / P["name"]; src.write_bytes(base64.b64decode(P["source"]))
subprocess.run([sys.executable, "-m", "pip", "install", "-q", "huggingface_hub", *([] if P["req"]["operation"] == "animate" else ["diffusers==0.43.0", "transformers==5.27.1", "accelerate", "ftfy"])], check=True)
sys.path.insert(0, str(R)); import os; os.chdir(R); os.environ["PYTHONPATH"] = str(R)
from scripts.visual_recovery_jobs import generate
W = R / "work"; W.mkdir(exist_ok=True); raw = generate(P["req"], src, W, "cuda", R / "weights"); b = raw.read_bytes()
(O / "raw.mp4").write_bytes(b)
(O / "result.json").write_text(json.dumps({"sha256": hashlib.sha256(b).hexdigest(), "seconds": time.time() - T, "boot": B, "timings": json.loads((W / "timings.json").read_text())}))
'''


def fulfil(store, request, source, providers, master=False):
    """Nunca bloqueia a produção: entrega, pausa ou adia com rota nativa."""
    res = _fulfil(store, request, source, providers)
    if master and res["state"] == "DONE" and res["operation"] == "video_outpaint":
        try: res = {**res, "master": masterize(store, res["key"], res["request"], source)}
        except (RuntimeError, ValueError, OSError, subprocess.SubprocessError, ImportError) as e: res = {**res, "master_error": f"{type(e).__name__}: {e}"[:300]}
    return res


def _fulfil(store, request, source, providers):
    req = normalize({**request, "source_sha256": request.get("source_sha256") or digest(source)}); key = job_key(req)
    if hit := store.cached(key): return {"state": "DONE", **hit}
    work = store.job(key); write_json(work / "request.json", req); clip = prepare_source(req, source, work); tried = []
    if (work / "raw.mp4").exists():  # inferência já paga em tempo: só refaz o acabamento
        old = store.root / "cache" / key / "receipt.json"; old = json.loads(old.read_text()) if old.exists() else {}
        final, receipt = finish(req, clip, work / "raw.mp4", work, store.state(key).get("provider") or old.get("provider", "cpu"), old.get("seconds", 0), source)
        done = store.put(key, final, receipt); store.set(key, state="DONE"); return {"state": "DONE", **done}
    for p in providers:
        t = time.time()
        try:
            raw = p.produce(store, key, req, clip, work); final, receipt = finish(req, clip, raw, work, p.name, time.time() - t, source)
            done = store.put(key, final, {**receipt, "attempts": tried}); store.set(key, state="DONE", provider=p.name); return {"state": "DONE", **done}
        except Paused as e:
            store.set(key, state="PAUSED_RESUMABLE", provider=p.name, reason=str(e)); return {"state": "PAUSED_RESUMABLE", "key": key, "provider": p.name, "reason": str(e)}
        except (Unavailable, RuntimeError, ValueError, OSError, subprocess.SubprocessError) as e:
            tried.append({"provider": p.name, "reason": f"{type(e).__name__}: {e}"[:2000]})
    native = plan(source_kind="video" if req["operation"] == "outpaint" else "photo", crop_safe=False, factual_integral=False, illustration_allowed=True, available={})
    store.set(key, state="DEFERRED", attempts=tried)
    return {"state": "DEFERRED", "key": key, "attempts": tried, "fallback": native.operation, "evidence_credit": False}


def runtime_receipts(store, *, authorized):
    """Recibos para visual_recovery_contract.verified_availability, só de saídas íntegras em cache.
    Kaggle não é local: alimenta a fila por aqui, mas não abre o portão 'local' do contrato."""
    names = {"video_outpaint": "wan-vace-1.3b", "image_to_video": "wan-ti2v-5b"}; out = {}
    for d in sorted((store.root / "cache").glob("*")):
        if r := store.cached(d.name):
            row = out.setdefault(names[r["operation"]], {"authorized": authorized is True, "smoke_passed": True, "local": False, "cost_usd": 0})
            row["local"] |= r["provider"] == "cpu"
    return out


def fetch(request, dst):
    """Fonte pública https com SHA declarado."""
    if not request["source_url"].startswith("https://"): raise ValueError("fonte precisa ser https")
    r = urllib.request.Request(request["source_url"], headers={"User-Agent": "CoringaExplica/1.0 (https://github.com/Heitor2404/coringa-news)"})
    with urllib.request.urlopen(r, timeout=120) as i, open(dst, "wb") as o: shutil.copyfileobj(i, o)
    return dst


def main(argv=None):
    p = argparse.ArgumentParser(); p.add_argument("requests", type=Path); p.add_argument("--only")
    p.add_argument("--store", type=Path, default=Path.home() / ".cache/coringa-wan/store"); p.add_argument("--weights", type=Path, default=Path.home() / ".cache/coringa-wan/weights")
    p.add_argument("--providers", default="kaggle,cpu"); p.add_argument("--budget-seconds", type=int); p.add_argument("--master", action="store_true")
    a = p.parse_args(argv); store = Store(a.store.resolve()); a.weights.mkdir(parents=True, exist_ok=True); bad = 0
    make = {"cpu": lambda: Cpu(a.weights.resolve(), a.budget_seconds), "kaggle": Kaggle}
    for rid, request in json.loads(a.requests.read_text()).items():
        if a.only and rid != a.only: continue
        src = Path(request["source_path"]) if request.get("source_path") else fetch(request, store.root / f"fonte-{rid}")
        res = fulfil(store, request, src, [make[n]() for n in request.get("providers", a.providers).split(",")], master=a.master); bad += res["state"] == "DEFERRED"
        write_json(store.root / "results" / f"{rid}.json", res); print(json.dumps({"id": rid, **res}, ensure_ascii=False), flush=True)
    return 1 if bad else 0


if __name__ == "__main__": sys.exit(main())
