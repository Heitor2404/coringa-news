"""E409 — reuso da narração preservada quando o roteiro só PERDE frases inteiras.

Sem isto, retirar uma única frase (por exemplo, uma frase de reserva sem
imagem admissível) exigia voz nova (``E406-ROTEIRO-MUDOU-NOVA-VOZ-NECESSARIA``).
Aqui, sem TTS e sem transcrição nova:

1. o roteiro gravado é reconstruído como o roteiro selecionado + as frases do
   brief que têm duração MEDIDA nessa gravação e não foram selecionadas, na
   ordem das unidades; ele precisa bater com as palavras medidas pela mesma
   conferência usada no reuso (``voz._conferir_fala``);
2. cada frase removida é cortada do WAV entre o início medido dela e o início
   medido da frase seguinte (a pausa anterior é preservada), com micro
   esmaecimento de 12 ms nas emendas;
3. as palavras medidas são derivadas do MESMO medidor (removidas e deslocadas
   exatamente pelo corte) e gravadas para o novo áudio com origem explícita.

Nada é inventado: só frases inteiras saem; nenhuma palavra é reordenada,
acelerada ou sintetizada. O fluxo canônico reconfere o roteiro como sempre.
"""
from __future__ import annotations

import hashlib
import json
import subprocess
from pathlib import Path

PASTA = 'voz-preservada-corte-e409'
FADE = 0.012


def _sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def roteiro_gravado(case, falas_selecionadas):
    """Selected sentences + narrated-but-unselected sentences, in unit order.
    Returns (sentences, removed_indices) or None when nothing would be cut."""
    from . import asset_first_e405 as AF, duracoes_medidas_e407 as DM
    u = AF.units(case)
    sel = ' '.join(falas_selecionadas)
    usadas, extras = [], []
    for k, v in u.items():
        if v['text'] in sel:
            usadas.append(k)
        elif DM.segundos([v['text']]) is not None:
            extras.append(k)
    if not extras:
        return None
    ordem = [k for k in u if k in set(usadas) | set(extras)]
    return [u[k]['text'] for k in ordem], [i for i, k in enumerate(ordem) if k in extras], ordem


def cortar(root, case, falas_selecionadas, *, medidas=None, wav=None):
    """Write the cut narration + derived measured words under ``root/PASTA``.
    Returns the new WAV path or None (no safe cut)."""
    from src import voz
    root = Path(root)
    wav = Path(wav or root / 'voz-preservada' / 'narracao48k-raw.wav')
    cache = Path(medidas or root / 'voz-preservada' / 'narracao-palavras-medidas.json')
    pal = voz.ler_medicao(cache, wav)
    if pal is None:
        return None
    # The recording was made from the FULL brief; the selected cut case may
    # already have dropped those facts, so the brief on disk is the reference.
    rv = root / 'revisao.json'
    completo = json.loads(rv.read_text(encoding='utf8'))['case'] if rv.is_file() else case
    r = roteiro_gravado(completo, falas_selecionadas)
    if r is None:
        return None
    frases, remover, ordem = r
    dur = voz._duracao(wav)
    if voz._conferir_fala(pal, frases, dur):
        return None
    tempos, por_frase = voz._tempos_por_cena(pal, frases, dur)
    cortes = []
    for i in remover:
        ws = por_frase[i]
        if not ws:
            return None
        # the aligner may adjust times; cut exactly at the RAW measured word
        # starts nearest to the aligned sentence starts (so the word list and
        # the audio stay consistent).
        def bruto(t):
            return min((p['start'] for p in pal), key=lambda x: abs(x - t))
        a = bruto(ws[0]['start'])
        b = bruto(por_frase[i + 1][0]['start']) if i + 1 < len(por_frase) and por_frase[i + 1] else dur
        if not 0 <= a < b <= dur:
            return None
        cortes.append((a, b))
    # keep = complement of the cut intervals
    keep, t = [], 0.0
    for a, b in cortes:
        if a > t:
            keep.append((t, a))
        t = b
    if t < dur:
        keep.append((t, dur))
    dest = root / PASTA
    dest.mkdir(parents=True, exist_ok=True)
    out = dest / 'narracao48k-raw.wav'
    parts = ''.join(f"[0:a]atrim={a:.6f}:{b:.6f},asetpts=PTS-STARTPTS,afade=t=in:d={FADE},afade=t=out:st={max(0, b - a - FADE):.6f}:d={FADE}[s{j}];"
                    for j, (a, b) in enumerate(keep))
    flt = parts + ''.join(f'[s{j}]' for j in range(len(keep))) + f'concat=n={len(keep)}:v=0:a=1[o]'
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', str(wav), '-filter_complex', flt, '-map', '[o]', '-c:a', 'pcm_s16le', '-ar', '48000', str(out)],
                   check=True, timeout=120)
    # derived words: drop those inside a cut, shift the rest by the removed time
    novo = []
    for p in pal:
        if any(a - 1e-6 <= p['start'] < b for a, b in cortes):
            continue
        d = sum(b - a for a, b in cortes if b <= p['start'] + 1e-6)
        novo.append({**p, 'start': round(p['start'] - d, 3), 'end': round(p['end'] - d, 3)})
    origem = 'CORTE_E409_DE_' + _sha(wav)[:16] + ':' + ','.join(f'{a:.3f}-{b:.3f}' for a, b in cortes)
    med = json.loads(cache.read_text())
    (dest / 'narracao-palavras-medidas.json').write_text(json.dumps(
        {**med, 'origem': origem, 'audio_sha256': _sha(out), 'palavras': novo}, ensure_ascii=False))
    (dest / 'corte-e409.json').write_text(json.dumps({'publicar': False, 'origem_sha256': _sha(wav), 'sha256': _sha(out),
        'frases_removidas': [frases[i] for i in remover], 'unidades_removidas': [ordem[i] for i in remover],
        'cortes_s': cortes, 'fade_s': FADE, 'tts': False}, ensure_ascii=False, indent=1))
    return out
