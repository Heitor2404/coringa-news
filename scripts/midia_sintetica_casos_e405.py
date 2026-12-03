"""Stand-in media for the contrasting cases (E405, 3ª rodada).

The repository has no real animal footage. Case C therefore uses SYNTHETIC
clips generated here (FFmpeg lavfi), each one a distinct file with its own
SHA-256; what each clip "shows" is declared in the case annotations consumed
by the simulated vision reviewer. They are NOT documentary evidence and are
never versioned (stage_documental/ is ignored by git).
"""
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
DEST = REPO / 'stage_documental' / 'casos_sinteticos'

CLIPES = {
    'c_jubartes_rede.mp4': ['-f', 'lavfi', '-i', 'mandelbrot=size=1280x720:rate=30', '-t', '6'],
    'c_jubarte_nadando.mp4': ['-f', 'lavfi', '-i', 'life=size=1280x720:rate=30:mold=10:ratio=0.5:seed=7', '-t', '6'],
    'c_animacao_bolhas.mp4': ['-f', 'lavfi', '-i', 'cellauto=size=1280x720:rate=30:rule=110:seed=3', '-t', '6'],
    'b_animacao_preta.mp4': ['-f', 'lavfi', '-i', 'color=c=black:size=1280x720:rate=30', '-t', '3'],
}


def gerar():
    DEST.mkdir(parents=True, exist_ok=True)
    for nome, args in CLIPES.items():
        out = DEST / nome
        if not out.is_file():
            subprocess.run(['ffmpeg', '-v', 'error', '-y', *args, '-c:v', 'libx264', '-crf', '30', '-pix_fmt', 'yuv420p', str(out)], check=True)
    dup = DEST / 'c_jubarte_nadando_960.mp4'
    if not dup.is_file():  # re-encoded, resized copy: different SHA, same information
        subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', str(DEST / 'c_jubarte_nadando.mp4'), '-vf', 'scale=960:-2', '-c:v', 'libx264', '-pix_fmt', 'yuv420p', str(dup)], check=True)
    foto = DEST / 'c_bolhas_foto.jpg'
    if not foto.is_file():
        subprocess.run(['ffmpeg', '-v', 'error', '-y', '-ss', '4', '-i', str(DEST / 'c_jubartes_rede.mp4'), '-frames:v', '1', str(foto)], check=True)
    return DEST


if __name__ == '__main__':
    print(gerar(), file=sys.stdout)
