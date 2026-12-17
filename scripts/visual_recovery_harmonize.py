"""Casa o tom da área GERADA com o original na emenda; nunca altera pixel original.

A região protegida existe nos dois vídeos (original e saída do modelo), então a diferença
entre eles mede o desvio de cor do modelo. Transferência única por clipe (sem cintilação)
e resíduo local, suave no tempo, que se dissolve para longe da emenda.
"""
from pathlib import Path
import numpy as np
from PIL import Image
from scripts.visual_recovery_contract import protected_canvas


def _blur(a, sigma, axis):
    r = max(1, int(3 * sigma)); k = np.exp(-.5 * (np.arange(-r, r + 1) / sigma) ** 2); k /= k.sum()
    pad = [(0, 0)] * a.ndim; pad[axis] = (r, r)
    return np.apply_along_axis(lambda v: np.convolve(v, k, "valid"), axis, np.pad(a, pad, mode="edge"))


def _load(p): 
    with Image.open(p) as im: return np.asarray(im.convert("RGB"), dtype=np.float32)


def seam_error(original, frame, box, band=4):
    """Degrau médio entre faixa original e faixa externa; menor é melhor."""
    x, y, w, h = box; H, W = frame.shape[:2]; e = []
    if y: e.append(np.abs(original[:band].mean(0) - frame[y - band:y].mean(0)).mean())
    if y + h < H: e.append(np.abs(original[-band:].mean(0) - frame[y + h:y + h + band].mean(0)).mean())
    if x: e.append(np.abs(original[:, :band].mean(1) - frame[:, x - band:x].mean(1)).mean())
    if x + w < W: e.append(np.abs(original[:, -band:].mean(1) - frame[:, x + w:x + w + band].mean(1)).mean())
    return float(np.mean(e)) if e else 0.0


def harmonize(source_dir, generated_dir, output_dir, reach=.45, band=3):
    src, gen = (sorted(Path(d).glob("*.png")) for d in (source_dir, generated_dir))
    if not src or len(src) != len(gen): raise ValueError("frame count mismatch")
    out = Path(output_dir); out.mkdir(parents=True)
    first = _load(gen[0]); H, W = first.shape[:2]
    with Image.open(src[0]) as im: box = x, y, w, h = protected_canvas(*im.size, W, H)
    def original(p):
        with Image.open(p) as im: return np.asarray(im.convert("RGB").resize((w, h), Image.Resampling.LANCZOS), dtype=np.float32)
    # 1) curva tonal única por clipe e canal: quantis da mesma região nos dois vídeos
    pick = range(0, len(src), max(1, len(src) // 8)); q = np.linspace(.01, .99, 33)
    A = np.concatenate([_load(gen[i])[y:y + h, x:x + w][::4, ::4].reshape(-1, 3) for i in pick])
    B = np.concatenate([original(src[i])[::4, ::4].reshape(-1, 3) for i in pick])
    curves = []
    for c in range(3):
        gx, sy = np.quantile(A[:, c], q), np.quantile(B[:, c], q); gx = np.maximum.accumulate(gx + np.arange(33) * 1e-3)
        lut = np.interp(np.arange(256), np.r_[0, gx, 255.1], np.r_[max(0, sy[0] - gx[0]), sy, min(255, 255 + sy[-1] - gx[-1])])
        curves.append(np.maximum.accumulate(lut))
    tone = lambda f: np.stack([np.interp(f[..., c], np.arange(256), curves[c]) for c in range(3)], -1).astype(np.float32)
    # 2) resíduo de cada borda, suavizado ao longo da emenda e no tempo
    sides = [s for s, on in (("t", y > 0), ("b", y + h < H), ("l", x > 0), ("r", x + w < W)) if on]
    # degrau real: última faixa original menos primeira faixa gerada, limitado para não borrar objetos
    inner = {"t": lambda o: o[:band].mean(0), "b": lambda o: o[-band:].mean(0), "l": lambda o: o[:, :band].mean(1), "r": lambda o: o[:, -band:].mean(1)}
    outer = {"t": lambda f: f[y - band:y].mean(0), "b": lambda f: f[y + h:y + h + band].mean(0),
             "l": lambda f: f[:, x - band:x].mean(1), "r": lambda f: f[:, x + w:x + w + band].mean(1)}
    res = {s: [] for s in sides}
    for a, b in zip(src, gen):
        o, f = original(a), tone(_load(b))
        for s in sides: res[s].append(np.clip(inner[s](o) - outer[s](f), -60, 60))
    res = {s: _blur(_blur(np.stack(v), 5, 1), 2.5, 0).astype(np.float32) for s, v in res.items()}
    fade = lambda n: np.exp(-np.arange(n, dtype=np.float32) / (reach * max(n, 1)))[:, None, None]
    before = after = 0.0
    for i, (a, b) in enumerate(zip(src, gen)):
        raw = _load(b); f = tone(raw); o = original(a)
        if "t" in sides: f[:y] += res["t"][i][None] * fade(y)[::-1]
        if "b" in sides: f[y + h:] += res["b"][i][None] * fade(H - y - h)
        if "l" in sides: f[:, :x] += (res["l"][i][None] * fade(x)[::-1]).transpose(1, 0, 2)
        if "r" in sides: f[:, x + w:] += (res["r"][i][None] * fade(W - x - w)).transpose(1, 0, 2)
        before += seam_error(o, raw, box); after += seam_error(o, f, box)
        Image.fromarray(np.clip(f + .5, 0, 255).astype(np.uint8)).save(out / f"{i:05}.png")
    return {"seam_before": round(before / len(src), 3), "seam_after": round(after / len(src), 3)}


def match_photo(photo, generated_dir, output_dir, drop=4):
    """Animação de foto: devolve o tom da foto ao clipe (curva única, sem cintilação) e
    descarta os quadros iniciais, onde o modelo destilado salta da foto para a versão dele."""
    gen = sorted(Path(generated_dir).glob("*.png"))[drop:]
    if len(gen) < 5: raise ValueError("clipe curto demais")
    out = Path(output_dir); out.mkdir(parents=True); q = np.linspace(.005, .995, 65)
    LUMA = np.array([.299, .587, .114], dtype=np.float32); lum = lambda a: a @ LUMA
    ref = _load(photo)[::4, ::4].reshape(-1, 3); smp = np.concatenate([_load(p)[::4, ::4].reshape(-1, 3) for p in gen[::max(1, len(gen) // 8)]])
    tone = lambda a: np.quantile(lum(a), q); before = float(np.abs(tone(ref) - tone(smp)).mean())
    # só luminância (curva suave) e ganho de croma: curvas por canal tingem as sombras
    gx = np.maximum.accumulate(tone(smp) + np.arange(65) * 1e-3); grid = np.arange(256, dtype=np.float32)
    curve = np.maximum.accumulate(_blur(np.interp(grid, gx, tone(ref)), 4, 0)).astype(np.float32)
    chroma = lambda a: float(np.abs(a - lum(a)[:, None]).mean()); gain = float(np.clip(chroma(ref) / max(chroma(smp), .1), .4, 1.2))
    done = []
    for i, p in enumerate(gen):
        a = _load(p); y = lum(a); a = np.interp(y, grid, curve)[..., None] + (a - y[..., None]) * gain
        Image.fromarray(np.clip(a + .5, 0, 255).astype(np.uint8)).save(out / f"{i:05}.png"); done.append(a[::8, ::8].reshape(-1, 3).astype(np.float32))
    return {"tone_before": round(before, 2), "tone_after": round(float(np.abs(tone(ref) - tone(np.concatenate(done))).mean()), 2), "dropped": drop}


MARGIN, FEATHER = 80, 24  # perfil aprovado por Heitor (§964/§966): o Wan regenera a antiga fronteira


def core_box(width, height, W, H, margin=MARGIN):
    """Núcleo original após ceder a margem só nos lados expostos; múltiplo de 8 (latente)."""
    x, y, w, h = protected_canvas(width, height, W, H)
    mx = min(margin, w // 4) // 8 * 8 if x else 0; my = min(margin, h // 4) // 8 * 8 if y else 0
    return x + mx, y + my, w - 2 * mx, h - 2 * my


def widen_masks(source_dir, mask_dir):
    """A máscara entra no original; o condicionamento apaga a fronteira e o modelo a refaz."""
    with Image.open(next(iter(sorted(Path(source_dir).glob("*.png"))))) as im: size = im.size
    for p in sorted(Path(mask_dir).glob("*.png")):
        with Image.open(p) as im: m = Image.new("L", im.size, 255)
        x, y, w, h = core_box(*size, *m.size); m.paste(0, (x, y, x + w, y + h)); m.save(p)


def regenerate(source_dir, generated_dir, output_dir, feather=FEATHER):
    """Núcleo exato do original, rampa dentro dele e todo o resto vindo do modelo."""
    src, gen = (sorted(Path(d).glob("*.png")) for d in (source_dir, generated_dir))
    if not src or len(src) != len(gen): raise ValueError("frame count mismatch")
    out = Path(output_dir); out.mkdir(parents=True); exact = None
    # deriva de cor do modelo destilado: cada lado gerado segue a média da segunda metade do clipe
    with Image.open(src[0]) as im: size = im.size
    H, W = _load(gen[0]).shape[:2]; X, Y, cw_, ch_ = core_box(*size, W, H); zones = []
    if Y: zones += [(slice(0, Y), slice(None), np.linspace(1, 0, Y, dtype=np.float32)[:, None, None]),
                    (slice(Y + ch_, H), slice(None), np.linspace(0, 1, H - Y - ch_, dtype=np.float32)[:, None, None])]
    if X: zones += [(slice(None), slice(0, X), np.linspace(1, 0, X, dtype=np.float32)[None, :, None]),
                    (slice(None), slice(X + cw_, W), np.linspace(0, 1, W - X - cw_, dtype=np.float32)[None, :, None])]
    mean = np.stack([[_load(p)[a, b].mean((0, 1)) for a, b, _ in zones] or np.zeros((1, 3)) for p in gen])
    shift = mean[len(gen) // 2:].mean(0) - _blur(mean, 1.5, 0); drift = float(np.abs(shift).max())
    for i, (a, b) in enumerate(zip(src, gen)):
        f = _load(b)
        for z, (r_, c_, ramp) in enumerate(zones): f[r_, c_] += shift[i, z].astype(np.float32) * np.minimum(1, ramp * 1.6)
        with Image.open(a) as im:
            x, y, w, h = protected_canvas(*im.size, W, H); cx, cy, cw, ch = core_box(*im.size, W, H)
            o = f.copy(); o[y:y + h, x:x + w] = np.asarray(im.convert("RGB").resize((w, h), Image.Resampling.LANCZOS), dtype=np.float32)
        yy, xx = np.mgrid[0:H, 0:W].astype(np.float32); d = np.full((H, W), 1e6, np.float32)
        if cy > y: d = np.minimum(d, np.minimum(yy - cy, cy + ch - 1 - yy))
        if cx > x: d = np.minimum(d, np.minimum(xx - cx, cx + cw - 1 - xx))
        t = np.clip((d + 1) / feather, 0, 1); t = (t * t * (3 - 2 * t))[..., None]
        r = np.clip(f * (1 - t) + o * t + .5, 0, 255).astype(np.uint8); k = t[..., 0] >= 1
        if not np.array_equal(r[k], np.clip(o + .5, 0, 255).astype(np.uint8)[k]): raise ValueError("núcleo alterado")
        ys, xs = np.where(k); exact = [int(xs.min()), int(ys.min()), int(np.ptp(xs) + 1), int(np.ptp(ys) + 1)]
        Image.fromarray(r).save(out / f"{i:05}.png")
    return {"exact_core": exact, "color_drift_fixed": round(drift, 1), "regenerated_margin": True}
