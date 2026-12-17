"""Master 1080x1920 a 30 fps de uma cena expandida (432x768, 16 fps). CPU, offline, sem gerar cena nova.

Três decisões de qualidade:
1. o NÚCLEO vem do original em resolução nativa e nos quadros reais da fonte (não é ampliado do 432);
2. só o exterior gerado passa por super-resolução (Real-ESRGAN general-x4v3, BSD-3, pesos por SHA);
3. 16->30 fps por fluxo óptico bidirecional (OpenCV DIS) no exterior, com retorno ao quadro mais
   próximo onde o fluxo não se confirma. Nenhum quadro é prova factual; revisão humana pendente.
"""
import argparse, hashlib, json, math, os, subprocess, tempfile, time, urllib.request
from fractions import Fraction
from pathlib import Path
import cv2, numpy as np

W, H, FPS, GW, GH, GFPS = 1080, 1920, 30, 432, 768, 16
SR_URL = "https://github.com/xinntao/Real-ESRGAN/releases/download/v0.2.5.0/realesr-general-x4v3.pth"
SR_SHA = "8dc7edb9ac80ccdc30c3a5dca6616509367f05fbc184ad95b731f05bece96292"
MARGIN, FEATHER = 80, 24


def sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""): h.update(b)
    return h.hexdigest()


def weights(folder=None):
    p = Path(folder or Path.home() / ".cache/coringa-wan/sr") / "realesr-general-x4v3.pth"
    if not p.exists():
        p.parent.mkdir(parents=True, exist_ok=True); tmp = p.with_suffix(".tmp"); urllib.request.urlretrieve(SR_URL, tmp); os.replace(tmp, p)
    if sha(p) != SR_SHA: p.unlink(); raise ValueError("SHA do super-resolução diverge")
    return p


class Upscaler:
    def __init__(self, path):
        import torch
        from torch import nn
        self.t = torch; torch.set_num_threads(os.cpu_count() or 1)
        layers = [nn.Conv2d(3, 64, 3, 1, 1), nn.PReLU(64)]
        for _ in range(32): layers += [nn.Conv2d(64, 64, 3, 1, 1), nn.PReLU(64)]
        layers.append(nn.Conv2d(64, 48, 3, 1, 1)); self.body = nn.Sequential(*layers)
        st = torch.load(path, map_location="cpu", weights_only=True); st = st.get("params", st)
        self.body.load_state_dict({k.removeprefix("body."): v for k, v in st.items()}); self.body.eval().to(memory_format=torch.channels_last)

    def __call__(self, bgr):
        t = self.t; x = t.from_numpy(bgr[:, :, ::-1].copy()).permute(2, 0, 1)[None].float().div(255).contiguous(memory_format=t.channels_last)
        with t.inference_mode():
            y = t.nn.functional.pixel_shuffle(self.body(x), 4) + t.nn.functional.interpolate(x, scale_factor=4, mode="nearest")
        big = (y[0].clamp(0, 1).permute(1, 2, 0).numpy()[:, :, ::-1] * 255 + .5).astype(np.uint8)
        # 20% da ampliação linear: mantém textura natural e reduz cintilação entre quadros
        return cv2.addWeighted(cv2.resize(big, (W, H), interpolation=cv2.INTER_AREA), .8, bicubic(bgr), .2, 0)


def bicubic(bgr): return cv2.resize(bgr, (W, H), interpolation=cv2.INTER_CUBIC)


def probe(p):
    s = json.loads(subprocess.check_output(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height,avg_frame_rate,duration", "-of", "json", str(p)]))["streams"][0]
    return int(s["width"]), int(s["height"]), Fraction(s["avg_frame_rate"])


def frames(path, w, h, args=(), vf=None):
    cmd = ["ffmpeg", "-v", "error", "-nostdin", *map(str, args), "-i", str(path), *(["-vf", vf] if vf else []), "-f", "rawvideo", "-pix_fmt", "bgr24", "-"]
    with subprocess.Popen(cmd, stdout=subprocess.PIPE) as p:
        n = w * h * 3
        while len(b := p.stdout.read(n)) == n: yield np.frombuffer(b, np.uint8).reshape(h, w, 3)


class Interp:
    """Quadro intermediário t entre a e b. Fluxo em meia resolução (barato), deformação em resolução plena."""
    def __init__(self):
        self.dis = cv2.DISOpticalFlow_create(cv2.DISOPTICAL_FLOW_PRESET_MEDIUM); gx, gy = np.meshgrid(np.arange(W, dtype=np.float32), np.arange(H, dtype=np.float32)); self.g = np.dstack([gx, gy])

    def pair(self, a, b):
        s = [cv2.cvtColor(cv2.resize(x, (W // 2, H // 2), interpolation=cv2.INTER_AREA), cv2.COLOR_BGR2GRAY) for x in (a, b)]
        up = lambda f: cv2.resize(f, (W, H), interpolation=cv2.INTER_LINEAR) * 2
        f, r = self.dis.calc(s[0], s[1], None), self.dis.calc(s[1], s[0], None)
        hg = self.g[::2, ::2] / 2; back = cv2.remap(r, (hg + f).astype(np.float32), None, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
        bad = (np.linalg.norm(f + back, axis=2) > 1.5 + .05 * np.linalg.norm(f, axis=2)).astype(np.float32)
        self.a, self.b, self.f, self.r, self.bad = a, b, up(f), up(r), cv2.resize(cv2.GaussianBlur(bad, (0, 0), 4), (W, H))[..., None]

    def at(self, t):
        if t < 1e-3: return self.a
        if t > 1 - 1e-3: return self.b
        wa = cv2.remap(self.a, self.g - self.f * t, None, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
        wb = cv2.remap(self.b, self.g - self.r * (1 - t), None, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
        mid = cv2.addWeighted(wa, 1 - t, wb, t, 0); near = self.a if t < .5 else self.b
        m = np.clip(self.bad * 1.5, 0, 1); return (mid * (1 - m) + near * m + .5).astype(np.uint8)


def core_alpha(sw, sh):
    """Retângulo do original em 1080x1920 e a rampa que cede a antiga fronteira ao modelo."""
    from scripts.visual_recovery_contract import protected_canvas
    from scripts.visual_recovery_regenerate import seam_geometry
    rect = protected_canvas(sw, sh, GW, GH); known, _ = seam_geometry((GW, GH), rect, MARGIN, FEATHER); k = W / GW
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32); d = np.full((H, W), 1e6, np.float32); x, y, w, h = rect
    if y: d = np.minimum(d, np.minimum(yy - known[1] * k, known[3] * k - 1 - yy))
    if x: d = np.minimum(d, np.minimum(xx - known[0] * k, known[2] * k - 1 - xx))
    t = np.clip((d + 1) / (FEATHER * k), 0, 1); a = (t * t * (3 - 2 * t))
    big = protected_canvas(sw, sh, W, H); ys, xs = np.where(a >= 1)
    return big, a[..., None], [int(xs.min()), int(ys.min()), int(np.ptp(xs) + 1), int(np.ptp(ys) + 1)]


def match(core_big, gen_crop, w):
    """Desvio de cor médio do original para o gerado na área comum: casa o exterior, nunca o núcleo."""
    return (core_big.astype(np.float32) - gen_crop).reshape(-1, 3)[::97].mean(0)


def build(candidate, source, output, *, start_s=0., crop=None, up=None, crf=15, source_sha=None):
    """Master final. `source` é o original; `crop` = [l,a,x,y] editorial em pixels do original."""
    t0 = time.time(); output = Path(output)
    if output.exists(): raise FileExistsError(output)
    if source_sha and sha(source) != source_sha: raise ValueError("MASTER-SOURCE-SHA")
    gw, gh, gf = probe(candidate)
    if (gw, gh, gf) != (GW, GH, GFPS): raise ValueError("MASTER-CANDIDATE-CONTRACT")
    up = up or Upscaler(weights()); gen = [up(f) for f in frames(candidate, GW, GH)]; n = len(gen); t_sr = time.time() - t0
    sw, sh, sf = probe(source)
    if crop: sw, sh = crop[:2]
    (x, y, w, h), alpha, core = core_alpha(sw, sh); dur = n / GFPS; total = math.floor(dur * FPS + 1e-6)
    vf = ",".join(filter(None, [f"crop={crop[0]}:{crop[1]}:{crop[2]}:{crop[3]}:exact=1" if crop else None, f"fps={FPS if sf >= 24 else GFPS}", f"scale={w}:{h}:flags=lanczos"]))
    src = frames(source, w, h, ["-ss", start_s] if start_s else [], vf); native = sf >= 24
    tmp = output.with_name(output.stem + ".tmp.mp4"); tmp.parent.mkdir(parents=True, exist_ok=True)
    enc = subprocess.Popen(["ffmpeg", "-v", "error", "-nostdin", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-an", "-c:v", "libx264", "-preset", "medium",
                            "-crf", str(crf), "-vf", "scale=out_color_matrix=bt709:out_range=tv", "-pix_fmt", "yuv420p", "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", "-movflags", "+faststart", str(tmp)], stdin=subprocess.PIPE)
    it, pair, shift, seam, last = Interp(), -1, None, [], None; lista = None if native else list(src)
    for i in range(total):
        p = min(i / FPS * GFPS, n - 1); j = min(int(p), n - 2)
        if j != pair: it.pair(gen[j], gen[j + 1]); pair = j
        g = it.at(p - j)
        # sem 24+ fps na fonte, o núcleo usa a mesma interpolação do exterior (tempo idêntico)
        if native: o = next(src, last)
        else:
            if i == 0: jt = Interp(); full = [g0.copy() for g0 in gen]; [f0.__setitem__((slice(y, y + h), slice(x, x + w)), s0) for f0, s0 in zip(full, lista)]; jp = -1
            if j != jp: jt.pair(full[j], full[j + 1]); jp = j
            o = jt.at(p - j)[y:y + h, x:x + w]
        if o is None: raise ValueError("MASTER-SOURCE-WINDOW")
        last = o; f = g.astype(np.float32); d = match(o, f[y:y + h, x:x + w], w); shift = d if shift is None else shift * .9 + d * .1
        f += np.clip(shift, -12, 12); canvas = f.copy(); canvas[y:y + h, x:x + w] = o
        r = np.clip(f * (1 - alpha) + canvas * alpha + .5, 0, 255).astype(np.uint8)
        if i in (0, total // 2, total - 1): seam.append(bool(np.array_equal(r[core[1]:core[1] + core[3], core[0]:core[0] + core[2]], canvas.astype(np.uint8)[core[1]:core[1] + core[3], core[0]:core[0] + core[2]])))
        enc.stdin.write(r.tobytes())
    enc.stdin.close()
    if enc.wait() or not all(seam): raise RuntimeError("MASTER-ENCODE-OR-CORE")
    os.replace(tmp, output)
    if probe(output)[:3] != (W, H, FPS): raise ValueError("MASTER-OUTPUT-CONTRACT")
    return {"schema": "coringa.master.v1", "sha256": sha(output), "candidate_sha256": sha(candidate), "source_sha256": source_sha or sha(source), "start_s": start_s, "duration_s": round(total / FPS, 6),
            "frames": total, "fps": FPS, "dimensions": [W, H], "crop": crop, "profile": "wan-regenerated", "exact_core": core, "core_native_fps": native, "sr": "realesr-general-x4v3" if isinstance(up, Upscaler) else "bicubic",
            "seconds": round(time.time() - t0, 1), "sr_seconds": round(t_sr, 1), "review": "PENDING", "publish": False, "coverage_credit": False, "cost_usd": 0}


if __name__ == "__main__":
    p = argparse.ArgumentParser(); p.add_argument("candidate"); p.add_argument("source"); p.add_argument("output"); p.add_argument("--start", type=float, default=0); p.add_argument("--crop", type=json.loads)
    a = p.parse_args(); print(json.dumps(build(a.candidate, a.source, a.output, start_s=a.start, crop=a.crop)))
