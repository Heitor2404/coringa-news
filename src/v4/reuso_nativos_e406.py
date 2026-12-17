"""E406 — reuse of native complements already produced AND pixel-reviewed.

A native explanatory clip is registered only inside the runner that produced
it (run-local policy). The next run regenerated it (Gemini proposal, render,
pixel review: ~8 min and new model calls) even when the same obligation had
already passed. Here a clip from an earlier run is accepted again only when:

* its private proof says the independent pixel review PASSED every rule;
* the clip bytes restored from the vault hash to the reviewed SHA;
* the packet is bound to the same need id, facts, action text and gap text
  (re-derived from the current brief), which E314 re-checks before use.

Nothing is approved by reuse; the canonical bridge and final film gates run as
always. A failed or blocked earlier attempt is never reused.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

SCHEMA = 'coringa.e406.nativos_reutilizaveis.v1'
RULES = ('fact', 'action', 'labels', 'composition', 'quality', 'conceptual')


def _sha(p):
    with open(p, 'rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def validar_prova(proof, packet, clip):
    rev = (proof or {}).get('visual_review') or {}
    entry = (proof or {}).get('entry') or {}
    if proof.get('publish') is not False or rev.get('status') != 'PASS' or rev.get('publish') is not False:
        raise ValueError('E406-NATIVO-REVISAO-NAO-APROVADA')
    if set(rev.get('rules') or {}) != set(RULES) or any(v != 'PASS' for v in rev['rules'].values()):
        raise ValueError('E406-NATIVO-REGRAS')
    digest = packet.get('sha256')
    if not Path(clip).is_file() or _sha(clip) != digest or rev.get('sha256') != digest or entry.get('reference_sha256') != digest:
        raise ValueError('E406-NATIVO-BYTES')
    if proof.get('packet') != packet or rev.get('need_id') != packet.get('necessidade_id'):
        raise ValueError('E406-NATIVO-VINCULO')
    if entry.get('status') != 'CANDIDATO' or packet.get('acao') not in (entry.get('allowed_actions') or []):
        raise ValueError('E406-NATIVO-ENTRADA')
    exigir_movimento(clip, entry.get('frames'))
    return entry


def exigir_movimento(clip, frames=None):
    """E406 (run 48233826574): a native reviewed before the motion gate existed
    at creation must still pass the SAME pixel-motion gate the final film
    applies; otherwise it is not reused and the obligation is produced again."""
    import subprocess
    from src.v4.formatos import fiscal_progressao as FP
    try:
        if not frames:
            frames = int(json.loads(subprocess.check_output(['ffprobe', '-v', 'error', '-count_frames', '-show_streams', '-of', 'json', str(clip)]))['streams'][0]['nb_read_frames'])
        g = FP.diagnosticar_nativo(clip, int(frames) / 30)
    except (subprocess.SubprocessError, KeyError, IndexError, ValueError) as e:
        raise ValueError('E406-NATIVO-FORMATO ' + type(e).__name__) from e
    if g.get('status') == 'REVISAR_CENA_QUASE_ESTATICA':
        raise ValueError(f"E406-NATIVO-QUASE-ESTATICO {g['longest_gap_s']:.1f}s")
    return g


def registrar(reutilizaveis):
    """Register verified entries in the run-local policy (same file the native
    producer writes); returns the packets that may be offered to E314."""
    from src.v4.formatos import politica_animacao as PA
    pol = PA.ROOT / 'motor4/remotion/src/formatos/animation-policy.json'
    base = json.loads(pol.read_text(encoding='utf8'))
    out = []
    for x in (reutilizaveis or {}).get('itens') or []:
        if PA.quarantined(x['packet'].get('renderer'),x['packet'].get('sha256')):continue
        PA.POLICY['external_candidates'][x['packet']['renderer']] = x['entry']
        base['external_candidates'][x['packet']['renderer']] = x['entry']
        out.append(x['packet'])
    if out:
        pol.write_text(json.dumps(base, ensure_ascii=False, indent=2) + '\n', encoding='utf8')
    return out


def ler(root):
    p = Path(root) / 'nativos-reutilizaveis-e406.json'
    if not p.is_file():
        return None
    d = json.loads(p.read_text(encoding='utf8'))
    if d.get('schema') != SCHEMA or d.get('publicar') is not False:
        raise ValueError('E406-NATIVOS-REUTILIZAVEIS')
    from src.v4.formatos import politica_animacao as PA
    # Do not spend time validating or downloading a disallowed historical family.
    d['itens']=[x for x in d.get('itens') or [] if not PA.quarantined(x['packet'].get('renderer'),x['packet'].get('sha256'))]
    for x in d['itens']:
        if x.get('proof') is not None:
            validar_prova(x['proof'], x['packet'], x['packet']['local_source'])
        elif entrada_de_pacote(x['packet'], x['packet']['local_source'], x['entry']['reference_run']) != x['entry']:
            raise ValueError('E406-NATIVO-ENTRADA')
    return d


def entrada_de_pacote(packet, clip, run):
    """A native packet recorded in the canonical stage output of an earlier run
    (entregas_verificadas.json, written only after the pixel review PASSED and
    E314 accepted it) whose private proof file was not archived (natives made
    during the pre-voice recovery pass). The policy entry is rebuilt from the
    exact bytes; E314/E213 re-check scope, hash and format before any use."""
    import re
    import subprocess
    from fractions import Fraction
    if (not str(packet.get('renderer', '')).startswith('native_e405_') or packet.get('origem') != 'INSPECAO_ASSISTIDA_PRIVADA'
            or packet.get('publicar') is not False or packet.get('direitos_aprovados') is not False or packet.get('midia_adequada') is not False
            or not re.fullmatch('[0-9a-f]{64}', str(packet.get('revisao_id') or '')) or len(str(packet.get('justificativa') or '').strip()) < 40
            or packet.get('motivo_lacuna') != 'IMPOSSIVEL_FILMAR' or packet['renderer'] != 'native_e405_' + str(packet.get('sha256', ''))[:24]):
        raise ValueError('E406-NATIVO-PACOTE')
    if not Path(clip).is_file() or _sha(clip) != packet['sha256']:
        raise ValueError('E406-NATIVO-BYTES')
    s = json.loads(subprocess.check_output(['ffprobe', '-v', 'error', '-count_frames', '-show_streams', '-of', 'json', str(clip)]))['streams']
    if len(s) != 1 or s[0]['codec_type'] != 'video' or [s[0]['width'], s[0]['height']] != [1080, 1920] or Fraction(s[0]['avg_frame_rate']) != 30:
        raise ValueError('E406-NATIVO-FORMATO')
    exigir_movimento(clip, int(s[0]['nb_read_frames']))
    src = packet['referencia']
    return {'status': 'CANDIDATO', 'reference_sha256': packet['sha256'], 'reference_run': int(run), 'frames': int(s[0]['nb_read_frames']), 'fps': 30,
            'dimensions': [1080, 1920], 'clean_layout': 'E402_EXPANDED_TAIWAN_PRIVATE', 'source': src, 'credit': 'Esquema conceitual próprio · ' + src,
            'allowed_actions': [packet['acao']], 'routing_actions': [packet['acao']]}
