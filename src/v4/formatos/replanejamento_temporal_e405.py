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


def subdivisoes_por_afirmacao(case, chosen, fala_ends, words, *, imagem_ends=None, max_desvio=MAX_DESVIO_AFIRMACAO):
    """Returns ({chapter_index: [(needs, end_frame), ...]}, report).

    Words are selected with the MEASURED speech boundaries (fala_ends); the
    image boundaries (imagem_ends, possibly shifted by J/L cuts) are only the
    target interval of the subdivision. A chapter with claims that cannot be
    synchronized is reported (never silently returned to an even split)."""
    imagem_ends = list(imagem_ends or fala_ends)
    subs, rows = {}, []
    f_starts = [0] + list(fala_ends[:-1])
    i_starts = [0] + list(imagem_ends[:-1])
    for idx, (ch, fs, fe, s, e) in enumerate(zip(case['chapters'], f_starts, fala_ends, i_starts, imagem_ends)):
        claims = ch.get('claims') or []
        if len(claims) < 2:
            continue
        if [i for c in claims for i in c['needs']] != list(ch['needs']):
            rows.append({'capitulo': ch.get('title'), 'status': 'AFIRMACOES_INCONSISTENTES'}); continue
        ws = [w for w in words if fs / FPS - 0.05 <= float(w['s']) < fe / FPS]
        texts = [c['text'].split() for c in claims]
        # Locate each claim start sequentially by its first two (normalized)
        # words in the MEASURED words of the speech interval. Spoken numbers or
        # expanded abbreviations change counts, so totals are not required.
        bounds, off, ok = [], 0, True
        for j, t in enumerate(texts):
            if not j:
                off = 0; continue
            alvo = [_normal(x) for x in t[:2] if _normal(x)]
            k = next((k for k in range(off + 1, len(ws)) if [_normal(w['w']) for w in ws[k:k + len(alvo)]] == alvo), None)
            if k is None:
                ok = False; break
            bounds.append(round(float(ws[k]['s']) * FPS)); off = k
        if not ok or not ws:
            rows.append({'capitulo': ch.get('title'), 'status': 'PALAVRAS_MEDIDAS_NAO_CORRESPONDEM', 'medidas': len(ws)}); continue
        # A claim's evidence targets the instant the claim is SPOKEN (maps,
        # numbers, actions appear when explained); only clamped to the image
        # interval of the chapter.
        bounds = [min(max(b, s), e) for b in bounds]
        lim = [_limites(chosen, c['needs']) for c in claims]
        target = bounds + [e]
        adj = ajustar(lim, target, max_desvio, inicio=s)
        if adj is None:
            rows.append({'capitulo': ch.get('title'), 'status': 'AFIRMACAO_SEM_CAPACIDADE_NO_INTERVALO', 'inicios_fala': bounds}); continue
        subs[idx] = [(c['needs'], x) for c, x in zip(claims, adj)]
        rows.append({'capitulo': ch.get('title'), 'status': 'SINCRONIZADO_POR_AFIRMACAO', 'inicios_fala_quadros': bounds,
                     'inicios_imagem_quadros': adj[:-1], 'desvios_quadros': [a - b for a, b in zip(adj[:-1], bounds)]})
    nao = [r['capitulo'] for r in rows if r['status'] != 'SINCRONIZADO_POR_AFIRMACAO']
    return subs, {'schema': 'coringa.sincronia_afirmacao.v1', 'publish': False, 'max_desvio_quadros': max_desvio, 'capitulos': rows,
                  'capitulos_sem_sincronia': nao, 'status': 'SINCRONIZADO' if not nao else 'SINCRONIA_INCOMPLETA'}


def alternativas_revisadas(report_full, case, capitulos):
    """Recovery step 2: reviewed options of the SAME claims that the pre-voice
    estimate left out. Returns {chapter_index: [(need_id, unit), ...]}."""
    opts = (report_full.get('asset_first') or {}).get('options') or []
    rows = {r['necessidade_id']: r for r in report_full.get('cobertura') or []}
    usados = {i for c in case['chapters'] for i in c['needs']}
    out = {}
    for idx in capitulos:
        units = {c['unit'] for c in case['chapters'][idx].get('claims') or []}
        extra = [(o['id'], o['unit']) for o in opts if o.get('unit') in units and o['id'] not in usados
                 and (rows.get(o['id']) or {}).get('estado') == 'CANDIDATO_PRIVADO_REVISADO']
        if extra:
            out[idx] = extra
    return out


def ampliar_capitulos(case, extras):
    """Attach each reviewed alternative to the claim of its own unit, keeping order."""
    import copy
    c = copy.deepcopy(case)
    for idx, pares in extras.items():
        ch = c['chapters'][idx]
        for cl in ch.get('claims') or []:
            cl['needs'] = cl['needs'] + [i for i, u in pares if u == cl['unit'] and i not in cl['needs']]
        ch['needs'] = [i for cl in ch['claims'] for i in cl['needs']]
    return c


def variante_real(case, report, chosen, tempos, duracao, verificacao):
    """Choose only explicitly verified deletion-only variants for deficient
    chapters with one fact and the exact reviewed original speech. No new TTS
    here; its caller must preserve the original audio and remeasure."""
    import copy
    from src.v4 import contratos_editoriais_e405 as CE
    from src.v4.rota_canonica_e405 import variante_fiel
    if len(tempos) != len(case['chapters']) or duracao < 60:
        return None, []
    facts = {a['id']:a for a in verificacao.get('afirmacoes', [])}
    needs = {n['id']:n.get('fatos', []) for n in report.get('triagem', [])}
    alt = copy.deepcopy(case)
    changes = []
    projected = duracao
    for k,ch in enumerate(alt['chapters']):
        ids = {f for i in ch['needs'] for f in needs.get(i, [])}
        if len(ids) != 1:
            continue
        f = facts.get(next(iter(ids)), {})
        original = ch.get('speech', '')
        if not CE.sustentavel(f) or f.get('texto') != original:
            continue
        lo, hi = _limites(chosen,ch['needs'])
        fala = tempos[k][1]-tempos[k][0]
        if fala*30 <= hi:
            continue
        opts = []
        for v in f.get('variantes_verificadas') or []:
            txt = v.get('texto', '')
            if not CE.sustentavel(v) or v.get('validacao_externa') != 'REALIZADA' or not variante_fiel(original,txt)[0]:
                continue
            est = fala * len(txt.split()) / max(1,len(original.split()))
            if lo <= est*30 <= hi and projected-fala+est >= 60:
                opts.append((est,txt))
        if not opts:
            continue
        est,txt = max(opts)
        claims = ch.get('claims') or []
        if claims:
            import re
            sentences = [s for s in re.split(r'(?<=[.!?])\s+',txt.strip()) if s]
            if len(sentences)!=len(claims) or ' '.join(cl['text'] for cl in claims)!=original:
                continue
            # Keep each claim's identity, evidence and position. Never move a
            # word/condition from one sentence to another.
            if any(cl['text']!=s and not variante_fiel(cl['text'],s)[0] for cl,s in zip(claims,sentences)):
                continue
            for cl,s in zip(claims,sentences):
                cl['text']=s
        ch['speech'] = txt
        projected += est-fala
        changes.append({'capitulo':k,'afirmacao':f['id'],'original':original,'variante':txt,'estimativa_s':est})
    return (alt,changes) if changes else (None,[])
