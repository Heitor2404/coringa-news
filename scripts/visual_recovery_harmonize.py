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
