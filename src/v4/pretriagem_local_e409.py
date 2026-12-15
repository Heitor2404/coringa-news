"""E409 (Claude) — pré-triagem LOCAL de mídia adquirida, sem IA e sem rede.

Antes de gastar qualquer revisão visual (cota), mede nos próprios bytes o que
decide se um arquivo pode servir a um Short vertical:

* dimensões úteis (descontando faixas pretas EMBUTIDAS na fonte, comuns em
  compilações e GIFs científicos) e a maior janela 9:16 / 4:5 / 1:1 nítida
  (ampliação <= 1,25x) — capacidade vertical real, não declarada;
* movimento real (diferença média entre quadros), fração de quadros estáticos
  e cortes de cena; janelas contínuas >= 2 s sem corte (candidatas a plano);
* folha de contato para inspeção humana/visual.

Resultado é TRIAGEM: nunca cobertura, nunca aprovação semântica, nunca licença.
Só ffmpeg/ffprobe + numpy + Pillow (já no ambiente do motor).
"""
from __future__ import annotations

import json
import math
import subprocess
from pathlib import Path

import numpy as np

AMOSTRA_FPS = 2
LARG = 192
LIMIAR_PRETO = 14
LIMIAR_CORTE = 28.0
LIMIAR_HIST = 0.35
LIMIAR_ESTATICO = 0.8
MAX_AMPLIACAO = 1.25
IMAGENS = {'.jpg', '.jpeg', '.png', '.tif', '.tiff', '.webp'}


def sonda(p: Path) -> dict:
    r = subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'stream=codec_type,width,height,avg_frame_rate,nb_frames:format=duration',
                        '-of', 'json', str(p)], capture_output=True, text=True, timeout=120)
    d = json.loads(r.stdout or '{}')
    v = next((s for s in d.get('streams') or [] if s.get('codec_type') == 'video'), {})
    num, _, den = str(v.get('avg_frame_rate') or '0/1').partition('/')
    fps = float(num) / float(den or 1) if float(den or 1) else 0.
    dur = float((d.get('format') or {}).get('duration') or 0) or 0.
    return {'w': v.get('width'), 'h': v.get('height'), 'fps': round(fps, 3), 'duracao_s': round(dur, 3),
            'audio': any(s.get('codec_type') == 'audio' for s in d.get('streams') or [])}


def _quadros(p: Path, w: int, h: int, imagem: bool):
    alt = max(2, round(LARG * h / w / 2) * 2)
    vf = f'scale={LARG}:{alt}:flags=area,format=gray' if imagem else f'fps={AMOSTRA_FPS},scale={LARG}:{alt}:flags=area,format=gray'
    cmd = ['ffmpeg', '-v', 'error', '-i', str(p), '-vf', vf, '-frames:v', '1' if imagem else '1200', '-f', 'rawvideo', '-']
    raw = subprocess.run(cmd, capture_output=True, timeout=600).stdout
    n = len(raw) // (LARG * alt)
    return np.frombuffer(raw[:n * LARG * alt], np.uint8).reshape(n, alt, LARG), alt


def _caixa_util(fr):
    """Content box excluding borders that are black in EVERY sampled frame."""
    m = fr.max(axis=0)
    linhas = np.where(m.max(axis=1) > LIMIAR_PRETO)[0]
    cols = np.where(m.max(axis=0) > LIMIAR_PRETO)[0]
    if not len(linhas) or not len(cols):
        return None
    H, W = m.shape
    return [cols[0] / W, linhas[0] / H, (cols[-1] + 1) / W, (linhas[-1] + 1) / H]


def janela_vertical(w, h, caixa):
    """Largest sharp cover viewport fully inside the useful content box."""
    if not w or not h or not caixa:
        return None
    uw, uh = (caixa[2] - caixa[0]) * w, (caixa[3] - caixa[1]) * h
    for nome, altura in (('9:16', 1920), ('4:5', 1350), ('1:1', 1080)):
        # cover window of aspect 1080:altura inside the useful box
        jw = min(uw, uh * 1080 / altura)
        amp = 1080 / jw
        if amp <= MAX_AMPLIACAO + 1e-9:
            return {'viewport': nome, 'ocupacao': round(altura / 1920, 4), 'ampliacao': round(amp, 3)}
    return {'viewport': 'integral', 'ocupacao': round(min((uw / uh) / (1080 / 1920), (1080 / 1920) / (uw / uh)), 4),
            'ampliacao': round(max(1080 / uw, 1920 / uh) if uw / uh < 1080 / 1920 else 1080 / uw, 3)}


def analisar(p, folha: Path | None = None) -> dict:
    p = Path(p)
    imagem = p.suffix.lower() in IMAGENS
    s = sonda(p)
    out = {'arquivo': p.name, 'bytes': p.stat().st_size, 'tipo': 'foto' if imagem else 'video', **s,
           'cobertura': False, 'aprovacao': 'PENDENTE_REVISAO', 'publicar': False}
    if not s['w'] or not s['h']:
        return {**out, 'erro': 'SEM_VIDEO_DECODIFICAVEL'}
    fr, alt = _quadros(p, s['w'], s['h'], imagem)
    if not len(fr):
        return {**out, 'erro': 'SEM_QUADROS'}
    caixa = _caixa_util(fr)
    out['caixa_util'] = [round(float(x), 4) for x in caixa] if caixa else None
    out['faixas_embutidas'] = bool(caixa) and bool( ((caixa[2] - caixa[0]) < .97 or (caixa[3] - caixa[1]) < .97))
    out['vertical'] = janela_vertical(s['w'], s['h'], caixa)
    if not imagem and len(fr) > 1:
        f = fr.astype(np.int16)
        d = np.abs(np.diff(f, axis=0)).mean(axis=(1, 2))
        # A cut changes the picture's tone distribution, not only its pixels:
        # satellite loops / timelapses jump a lot between frames with the same
        # histogram (run 49435407553: CIMSS Himawari loop read as 9 cuts).
        hist = np.stack([np.bincount(x.ravel() // 16, minlength=16) / x.size for x in fr])
        dh = np.abs(np.diff(hist, axis=0)).sum(axis=1)
        cortes = [round((i + 1) / AMOSTRA_FPS, 2) for i, x in enumerate(d) if x > LIMIAR_CORTE and dh[i] > LIMIAR_HIST]
        out.update(movimento_medio=round(float(d.mean()), 3), fracao_estatica=round(float((d < LIMIAR_ESTATICO).mean()), 3),
                   cortes_s=cortes[:60], n_cortes=len(cortes))
        # continuous windows without a cut, >= 2 s, with real motion
        fronteiras = [0.] + cortes + [len(fr) / AMOSTRA_FPS]
        jan = []
        for a, b in zip(fronteiras, fronteiras[1:]):
            i0, i1 = int(a * AMOSTRA_FPS), max(int(a * AMOSTRA_FPS) + 1, int(b * AMOSTRA_FPS) - 1)
            seg = d[i0:min(i1, len(d))]
            mov = float(seg.mean()) if seg.size else 0.
            if b - a >= 2 and mov >= LIMIAR_ESTATICO:
                jan.append({'inicio_s': round(a, 2), 'fim_s': round(b, 2), 'movimento': round(mov, 2)})
        out['janelas_continuas'] = jan[:40]
        out['segundos_com_movimento'] = round(sum(j['fim_s'] - j['inicio_s'] for j in jan), 2)
    if folha is not None:
        _folha(p, s, imagem, folha)
        out['folha'] = folha.name
    return out


def _folha(p, s, imagem, destino: Path, n=8):
    from PIL import Image, ImageDraw
    import tempfile
    with tempfile.TemporaryDirectory() as tmp:
        if imagem:
            subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', str(p), '-vf', 'scale=640:-2', f'{tmp}/a.jpg'], timeout=120)
            ims = [Image.open(f'{tmp}/a.jpg')]
        else:
            dur = s['duracao_s'] or 1
            ims = []
            for k in range(n):
                t = dur * (k + .5) / n
                o = f'{tmp}/{k}.jpg'
                subprocess.run(['ffmpeg', '-v', 'error', '-y', '-ss', f'{t:.2f}', '-i', str(p), '-frames:v', '1', '-vf', 'scale=320:-2', o], timeout=120)
                if Path(o).is_file():
                    im = Image.open(o).convert('RGB')
                    ImageDraw.Draw(im).text((4, 4), f'{t:.1f}s', fill='yellow')
                    ims.append(im)
        if not ims:
            return
        cols = 1 if imagem else 4
        W, H = ims[0].size
        rows = math.ceil(len(ims) / cols)
        sheet = Image.new('RGB', (cols * W, rows * H + 18), 'black')
        for k, im in enumerate(ims):
            sheet.paste(im.resize((W, H)), ((k % cols) * W, 18 + (k // cols) * H))
        ImageDraw.Draw(sheet).text((4, 2), f"{p.name[:70]} {s['w']}x{s['h']} {s['duracao_s']}s", fill='white')
        sheet.save(destino, quality=78)
