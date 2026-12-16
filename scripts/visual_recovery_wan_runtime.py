"""Executor Wan autocontido: roda igual em CPU (runner gratuito) e CUDA (Kaggle).

VACE 1.3B (video outpainting), destilado em 4 passos pelos pesos rCM (Apache-2.0)
aplicados ao tronco T2V do VACE. Cada fase é um processo separado para liberar
memória e grava ponto de retomada atômico: uma sessão interrompida continua do
último passo. Nenhum resultado é prova factual nem aprovação artística.
"""
import argparse, gc, hashlib, json, math, os, resource, time
from pathlib import Path
from types import SimpleNamespace

VACE_REPO = "Wan-AI/Wan2.1-VACE-1.3B-diffusers"
RCM_REPO, RCM_FILE = "worstcoder/rcm-Wan", "rCM_Wan2.1_T2V_1.3B_480p.pt"
RCM_SHA256 = "3baa20e8e64c7f1ee6e4a377f5a04b8e4d193e0a1a1241814879a004fd77370a"
SEQ = 512


def rcm_sigmas(steps=4, sigma_max=80.0):
    """Agenda oficial do rCM (TrigFlow) convertida para rectified flow."""
    if not 1 <= steps <= 4: raise ValueError("rCM aceita de 1 a 4 passos")
    t = [math.atan(sigma_max), *[1.5, 1.4, 1.0][:steps - 1], 0.0]
    return [math.sin(v) / (math.cos(v) + math.sin(v)) for v in t]


def log(event, **data):
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1048576
    print(json.dumps({"event": event, "t": round(time.time()), "peak_gb": round(peak, 2), **data}), flush=True)


def save_atomic(obj, path):
    import torch
    tmp = Path(str(path) + ".tmp"); torch.save(obj, tmp); os.replace(tmp, path)


def sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""): h.update(b)
    return h.hexdigest()


def setup(device):
    import torch
    if device == "cuda" and not torch.cuda.is_available(): raise RuntimeError("CUDA_UNAVAILABLE")
    if device == "cpu":
        torch.set_num_threads(os.cpu_count() or 1)
        flags = Path("/proc/cpuinfo").read_text() if Path("/proc/cpuinfo").exists() else ""
        fast = "amx_bf16" in flags or "avx512_bf16" in flags
        return torch, (torch.bfloat16 if fast else torch.float32)
    return torch, torch.float16  # T4 não tem bf16 nativo


def phase_text(work, repo, prompt, device):
    """UMT5-XXL em bf16, com um bloco por vez em fp32: cabe nos 16 GB do runner."""
    torch, _ = setup(device)
    from transformers import AutoTokenizer, UMT5EncoderModel
    tok = AutoTokenizer.from_pretrained(repo, subfolder="tokenizer")
    enc = UMT5EncoderModel.from_pretrained(repo, subfolder="text_encoder", dtype=torch.bfloat16, low_cpu_mem_usage=True).eval()
    up = lambda m, *_: m.to(device, torch.float32) and None
    down = lambda m, *_: m.to("cpu", torch.bfloat16) and None
    for m in [*enc.encoder.block, enc.encoder.final_layer_norm]:
        m.register_forward_pre_hook(up); m.register_forward_hook(down)
    enc.encoder.embed_tokens.register_forward_hook(lambda m, i, o: o.to(device, torch.float32))
    ids = tok([" ".join(prompt.split())], max_length=SEQ, truncation=True, return_tensors="pt")
    with torch.no_grad():
        # embeddings ficam na CPU; só os blocos sobem para a GPU.
        emb = enc.encoder.embed_tokens(ids.input_ids)
        out = enc.encoder(inputs_embeds=emb, attention_mask=ids.attention_mask.to(device)).last_hidden_state
    full = torch.zeros(1, SEQ, out.shape[-1]); full[:, :out.shape[1]] = out.float().cpu()
    if not torch.isfinite(full).all(): raise RuntimeError("TEXT_NAN")
    save_atomic(full, work / "text.pt"); log("text", tokens=int(out.shape[1]))


def read_frames(folder, mode):
    import numpy as np, torch
    from PIL import Image
    files = sorted(Path(folder).glob("*.png"))
    if not files or len(files) % 4 != 1: raise ValueError("quadros precisam ser 4n+1")
    a = np.stack([np.asarray(Image.open(p).convert(mode)) for p in files])
    if a.shape[1] % 16 or a.shape[2] % 16: raise ValueError("dimensões precisam ser múltiplas de 16")
    t = torch.from_numpy(a).float() / 255
    return t.permute(3, 0, 1, 2)[None] if mode == "RGB" else t[None, None]


def load_vae(torch, repo, device):
    from diffusers import AutoencoderKLWan
    return AutoencoderKLWan.from_pretrained(repo, subfolder="vae", torch_dtype=torch.float32).eval().to(device)


def phase_condition(work, repo, prep, device):
    """Região gerada entra em cinza neutro: borda preta induz o modelo a manter tarja."""
    torch, _ = setup(device)
    from diffusers import WanVACEPipeline
    video = read_frames(prep / "conditioning", "RGB") * 2 - 1
    mask = (read_frames(prep / "mask", "L") > .5).float()
    if video.shape[2:] != mask.shape[2:]: raise ValueError("máscara e vídeo diferem")
    vae = load_vae(torch, repo, device)
    video, mask3 = (video * (1 - mask)).to(device), mask.expand(-1, 3, -1, -1, -1).to(device)
    ns = SimpleNamespace(vae=vae, _execution_device=device, vae_scale_factor_temporal=4, vae_scale_factor_spatial=8,
                         transformer=SimpleNamespace(config=SimpleNamespace(patch_size=(1, 2, 2))))
    with torch.no_grad():
        lat = WanVACEPipeline.prepare_video_latents(ns, video, mask3, [[]], None, device)
        msk = WanVACEPipeline.prepare_masks(ns, mask3, [[]], None)
    cond = torch.cat([lat.float().cpu(), msk.float().cpu()], 1)
    if not torch.isfinite(cond).all(): raise RuntimeError("CONDITION_NAN")
    save_atomic(cond, work / "cond.pt"); log("condition", shape=list(cond.shape))


def rcm_to_diffusers(state, conv_shape):
    from diffusers.loaders.single_file_utils import convert_wan_transformer_to_diffusers
    state = {k.removeprefix("net."): v for k, v in state.items() if hasattr(v, "shape")}
    out = convert_wan_transformer_to_diffusers(state)
    key = "patch_embedding.weight"  # rCM troca Conv3d por Linear equivalente
    out[key] = out[key].reshape(conv_shape)
    return out


def apply_distilled(model, state):
    """Troca só o tronco T2V; exige cobertura total para nunca misturar em silêncio."""
    import torch
    own = model.state_dict()
    base = {k for k in own if not k.startswith(("vace_blocks.", "vace_patch_embedding."))}
    new = rcm_to_diffusers(state, own["patch_embedding.weight"].shape)
    missing = base - set(new)
    if missing: raise RuntimeError(f"destilado incompleto: {len(missing)} ausentes, ex. {sorted(missing)[:3]}")
    with torch.no_grad():
        for k in base:
            if own[k].shape != new[k].shape: raise RuntimeError(f"forma divergente: {k}")
            own[k].copy_(new[k].to(own[k].dtype))
    return len(base)


def build_transformer(torch, repo, dtype, device, distilled=None):
    from diffusers import WanVACETransformer3DModel
    model = WanVACETransformer3DModel.from_pretrained(repo, subfolder="transformer", torch_dtype=dtype, low_cpu_mem_usage=True)
    if distilled:
        if sha(distilled) != RCM_SHA256: raise ValueError("SHA dos pesos rCM diverge")
        state = torch.load(distilled, map_location="cpu", weights_only=True, mmap=True)
        log("distilled", tensors=apply_distilled(model, state.get("model", state) if isinstance(state, dict) else state))
        del state; gc.collect()
    return model.eval().to(device)


def denoise(torch, model, cond, text, work, steps, seed, device, dtype, scale=1.0, deadline=None):
    """Amostrador de consistência do rCM; ruído por passo depende só de (seed, passo)."""
    sig = rcm_sigmas(steps)
    b, _, f, h, w = cond.shape
    noise = lambda i: torch.randn(b, 16, f, h, w, generator=torch.Generator().manual_seed(seed * 1000 + i))
    ck = work / "denoise.pt"; start, x = 0, noise(0) * sig[0]
    if ck.exists():
        s = torch.load(ck, weights_only=True); start, x = s["next"], s["x"]; log("resume", step=start)
    scales = torch.full((len(model.config.vace_layers),), scale, dtype=dtype, device=device)
    text, cond = text.to(device, dtype), cond.to(device, dtype)
    last = 0
    for i in range(start, steps):
        if deadline and time.time() + last * 1.1 > deadline: raise TimeoutError("PAUSED_RESUMABLE")
        t0 = time.time()
        with torch.no_grad():
            v = model(hidden_states=x.to(device, dtype), timestep=torch.tensor([sig[i] * 1000] * b, device=device),
                      encoder_hidden_states=text, control_hidden_states=cond, control_hidden_states_scale=scales,
                      return_dict=False)[0].float().cpu()
        if not torch.isfinite(v).all(): raise RuntimeError("DENOISE_NAN")
        x = (1 - sig[i + 1]) * (x - sig[i] * v) + (sig[i + 1] * noise(i + 1) if sig[i + 1] else 0)
        save_atomic({"next": i + 1, "x": x}, ck); last = time.time() - t0
        log("step", step=i + 1, of=steps, seconds=round(last, 1))
    return x


def phase_denoise(work, repo, distilled, steps, seed, device, budget=None):
    torch, dtype = setup(device)
    cond, text = (torch.load(work / n, weights_only=True) for n in ("cond.pt", "text.pt"))
    t0 = time.time()
    model = build_transformer(torch, repo, dtype, device, distilled); log("loaded", dtype=str(dtype), device=device)
    x = denoise(torch, model, cond, text, work, steps, seed, device, dtype, deadline=t0 + budget if budget else None)
    save_atomic(x, work / "latent.pt")


def phase_decode(work, repo, device):
    torch, _ = setup(device)
    from PIL import Image
    vae = load_vae(torch, repo, device)
    x = torch.load(work / "latent.pt", weights_only=True).to(device)
    stat = lambda v: torch.tensor(v, device=device).view(1, -1, 1, 1, 1)
    with torch.no_grad():
        rgb = vae.decode(x * stat(vae.config.latents_std) + stat(vae.config.latents_mean), return_dict=False)[0]
    rgb = ((rgb[0].clamp(-1, 1) + 1) * 127.5).round().byte().permute(1, 2, 3, 0).cpu().numpy()
    if rgb.std() < 2: raise RuntimeError("OUTPUT_BLANK")
    out = work / "generated"; out.mkdir(exist_ok=True)
    for i, f in enumerate(rgb): Image.fromarray(f).save(out / f"{i:05}.png")
    log("decode", frames=len(rgb), size=[rgb.shape[2], rgb.shape[1]])


def main(argv=None):
    p = argparse.ArgumentParser()
    p.add_argument("phase", choices=["text", "condition", "denoise", "decode"])
    p.add_argument("--work", type=Path, required=True); p.add_argument("--repo", default=VACE_REPO, help="pasta local ou repo HF")
    p.add_argument("--prep", type=Path); p.add_argument("--prompt-file", type=Path); p.add_argument("--distilled")
    p.add_argument("--steps", type=int, default=4); p.add_argument("--seed", type=int, default=42)
    p.add_argument("--device", choices=["cpu", "cuda"], default="cpu"); p.add_argument("--budget-seconds", type=int)
    a = p.parse_args(argv); a.work.mkdir(parents=True, exist_ok=True)
    done = {"text": "text.pt", "condition": "cond.pt", "denoise": "latent.pt", "decode": "generated"}[a.phase]
    if (a.work / done).exists() and a.phase != "decode": return log("cached", phase=a.phase)
    if a.phase == "text": phase_text(a.work, a.repo, a.prompt_file.read_text(), a.device)
    elif a.phase == "condition": phase_condition(a.work, a.repo, a.prep, a.device)
    elif a.phase == "denoise": phase_denoise(a.work, a.repo, a.distilled, a.steps, a.seed, a.device, a.budget_seconds)
    else: phase_decode(a.work, a.repo, a.device)


if __name__ == "__main__": main()
