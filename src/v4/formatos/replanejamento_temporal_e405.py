"""Post-narration temporal replanning (P12) and per-claim sync (P13).

P12 — the measured voice can put a chapter outside [sum(min), sum(cap)] of
its reviewed evidence, and ``ponte_cobertura_filme.plano`` then raised
E254-TEMPO-CAPITULO and the whole film was abandoned. Here image cut points
may move away from the speech boundary by at most ``max_desvio`` frames
(J/L cut). Nothing is stretched, frozen, repeated or retimed: every shot
still lies within its reviewed [min, cap] and the narration is untouched.
If no feasible schedule exists, a selective diagnosis says which chapter is
short or long, by how many frames, so only that part needs new evidence or
a new recording.

P13 — inside a chapter, shots were distributed evenly regardless of which
sentence was being spoken. When the measured words of a chapter match its
claims, each claim's needs are bound to the measured interval of that
sentence (again within the reviewed capacity), so a picture appears during
the claim it demonstrates. Otherwise the chapter keeps the previous behavior
and the reason is recorded.
"""
from __future__ import annotations
import math

FPS = 30
MAX_DESVIO_CAPITULO = 36   # 1.2 s, image cut vs. speech boundary
MAX_DESVIO_AFIRMACAO = 15  # 0.5 s inside a chapter


def _limites(chosen, needs):
    lo = sum(math.ceil(chosen[i].get('min', 1.4) * FPS - 1e-6) for i in needs)
    hi = sum(math.floor(chosen[i]['cap'] * FPS + 1e-6) for i in needs)
    return lo, hi


def ajustar(limites: list[tuple[int, int]], ends: list[int], max_desvio: int, inicio: int = 0):
    """Integer ends e'_k with |e'_k - e_k| <= d (last end fixed) and
    lo_k <= e'_k - e'_{k-1} <= hi_k. Returns closest feasible ends or None."""
    k_n = len(ends)
    if k_n != len(limites) or not k_n:
        return None
    reach = []
    prev = (inicio, inicio)
    for k, ((lo, hi), e) in enumerate(zip(limites, ends)):
        a, b = prev[0] + lo, prev[1] + hi
        w0, w1 = (e, e) if k == k_n - 1 else (e - max_desvio, e + max_desvio)
        a, b = max(a, w0), min(b, w1)
        if a > b:
            return None
        reach.append((a, b))
        prev = (a, b)
    out = [0] * k_n
    out[-1] = ends[-1]
    for k in range(k_n - 2, -1, -1):
        lo, hi = limites[k + 1]
        a = max(reach[k][0], out[k + 1] - hi)
        b = min(reach[k][1], out[k + 1] - lo)
        if a > b:  # cannot happen when forward reach is consistent
            return None
        out[k] = min(max(ends[k], a), b)
    return out


def fronteiras_capitulos(case, chosen, ends, *, max_desvio=MAX_DESVIO_CAPITULO):
    lim = [_limites(chosen, ch['needs']) for ch in case['chapters']]
    starts = [0] + list(ends[:-1])
    original = [{'capitulo': ch.get('title'), 'quadros_fala': e - s, 'minimo': lo, 'capacidade': hi,
                 'deficit_quadros': max(0, (e - s) - hi), 'excesso_quadros': max(0, lo - (e - s))}
                for ch, (lo, hi), s, e in zip(case['chapters'], lim, starts, ends)]
    novo = ajustar(lim, list(ends), max_desvio)
    rep = {'schema': 'coringa.replanejamento_temporal.v1', 'publish': False, 'max_desvio_quadros': max_desvio,
           'fronteiras_fala': list(ends), 'capitulos': original, 'narracao_preservada': True,
           'esticar_ou_congelar': False}
    if novo is None:
        total_cap = sum(hi for _, hi in lim)
        rep.update(status='FALA_EXCEDE_EVIDENCIA_REPLANEJAR',
                   capitulos_a_corrigir=[c['capitulo'] for c in original if c['deficit_quadros'] > max_desvio or c['excesso_quadros'] > max_desvio],
                   capacidade_total_quadros=total_cap, fala_total_quadros=ends[-1])
        return None, rep
    rep.update(status='AJUSTADO' if novo != list(ends) else 'SEM_AJUSTE', fronteiras_imagem=novo,
               desvios_quadros=[n - e for n, e in zip(novo, ends)])
    return novo, rep


def _normal(w: str) -> str:
    return ''.join(ch for ch in w.lower() if ch.isalnum())


def subdivisoes_por_afirmacao(case, chosen, ends, words, *, max_desvio=MAX_DESVIO_AFIRMACAO):
    """Returns ({chapter_index: [(needs, end_frame), ...]}, report)."""
    subs, rows = {}, []
    starts = [0] + list(ends[:-1])
    for idx, (ch, s, e) in enumerate(zip(case['chapters'], starts, ends)):
        claims = ch.get('claims') or []
        if len(claims) < 2:
            continue
        if [i for c in claims for i in c['needs']] != list(ch['needs']):
            rows.append({'capitulo': ch.get('title'), 'status': 'AFIRMACOES_INCONSISTENTES'}); continue
        ws = [w for w in words if s / FPS - 0.05 <= float(w['s']) < e / FPS]
        texts = [c['text'].split() for c in claims]
        if len(ws) != sum(map(len, texts)):
            rows.append({'capitulo': ch.get('title'), 'status': 'PALAVRAS_MEDIDAS_NAO_CORRESPONDEM', 'medidas': len(ws), 'texto': sum(map(len, texts))}); continue
        # The first word of each claim must actually be the spoken word.
        bounds, off, ok = [], 0, True
        for j, t in enumerate(texts):
            if j:
                if _normal(ws[off]['w']) != _normal(t[0]):
                    ok = False; break
                bounds.append(round(float(ws[off]['s']) * FPS))
            off += len(t)
        if not ok:
            rows.append({'capitulo': ch.get('title'), 'status': 'PALAVRAS_MEDIDAS_NAO_CORRESPONDEM'}); continue
        lim = [_limites(chosen, c['needs']) for c in claims]
        target = bounds + [e]
        adj = ajustar(lim, target, max_desvio, inicio=s)
        if adj is None:
            rows.append({'capitulo': ch.get('title'), 'status': 'AFIRMACAO_SEM_CAPACIDADE_NO_INTERVALO', 'inicios_fala': bounds}); continue
        subs[idx] = [(c['needs'], x) for c, x in zip(claims, adj)]
        rows.append({'capitulo': ch.get('title'), 'status': 'SINCRONIZADO_POR_AFIRMACAO', 'inicios_fala_quadros': bounds,
                     'inicios_imagem_quadros': adj[:-1], 'desvios_quadros': [a - b for a, b in zip(adj[:-1], bounds)]})
    return subs, {'schema': 'coringa.sincronia_afirmacao.v1', 'publish': False, 'max_desvio_quadros': max_desvio, 'capitulos': rows}
