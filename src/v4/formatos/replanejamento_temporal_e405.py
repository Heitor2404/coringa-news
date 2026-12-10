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


def conflitos_cumulativos(limites, ends, desvios, inicio=0):
    """Every infeasible window of the schedule solved by ``ajustar_variavel``.

    A conflict between boundaries j and k means: the image cut at k cannot
    reach its tolerance window although each chapter alone may be within it,
    because the chapters j+1..k together lack capacity (``FALA_LONGA``: speech
    longer than the reviewed evidence can cover) or have too large a minimum
    (``FALA_CURTA``). j is the last earlier boundary whose reach on the
    relevant side was set by its own tolerance window (beyond it, earlier
    chapters cannot help). After a conflict the scan restarts from the window
    so that ALL independent conflicts are reported in one pass.
    Returns [{'tipo', 'capitulos': [..], 'quadros': n, 'fronteira': k}]."""
    out = []
    prev = (inicio, inicio)
    lado = [(False, False)]  # per boundary: (low bound came from window, high bound came from window)
    k_n = len(ends)
    for k, ((lo, hi), e, d) in enumerate(zip(limites, ends, desvios)):
        a0, b0 = prev[0] + lo, prev[1] + hi
        w0, w1 = (e, e) if k == k_n - 1 else (e - d, e + d)
        a, b = max(a0, w0), min(b0, w1)
        if a > b:
            longa = b0 < w0
            # walk back to the boundary whose reach on this side was clamped by its window
            j = k - 1
            while j >= 0 and not lado[j + 1][1 if longa else 0]:
                j -= 1
            out.append({'tipo': 'FALA_LONGA' if longa else 'FALA_CURTA', 'fronteira': k,
                        'capitulos': list(range(j + 1, k + 1)), 'quadros': (w0 - b0) if longa else (a0 - w1)})
            a, b = w0, w1
            lado.append((True, True))
        else:
            lado.append((a == w0 and a0 < w0, b == w1 and b0 > w1))
        prev = (a, b)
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
        # E407 (run 48544407970): no chapter alone exceeded the tolerance, so
        # the old per-chapter list was EMPTY and recovery searched nothing.
        # The cumulative diagnosis names every conflicting window instead.
        conflitos = conflitos_cumulativos(lim, list(ends), [max_desvio] * len(ends))
        envolvidos = sorted({k for c in conflitos for k in c['capitulos']})
        rep.update(status='FALA_EXCEDE_EVIDENCIA_REPLANEJAR',
                   capitulos_a_corrigir=[original[k]['capitulo'] for k in envolvidos],
                   indices_a_corrigir=envolvidos, conflitos_cumulativos=conflitos,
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


def reducao_admissivel(cs, original, chosen, tri, max_fracao_reconstrucao=None):
    """Editorial invariants of any post-voice cut (shared by the reduction and
    the conflict-guided repair): the film opens on the same shot; a labelled
    reconstruction keeps a real filmed anchor in its fact or the previous
    one; the reconstruction share stays within its bound."""
    tri = tri or {}

    def fato(i):
        f = (tri.get(i) or {}).get('fatos') or []
        return f[0] if f else None

    def reconstrucao(i):
        return bool((tri.get(i) or {}).get('reconstrucao_explicativa'))
    todos = [i for ch in cs['chapters'] for i in ch['needs']]
    if not todos or todos[0] != original['chapters'][0]['needs'][0]:
        return False
    ordem = []
    for ch in cs['chapters']:
        for i in ch['needs']:
            f = fato(i)
            if f and f not in ordem:
                ordem.append(f)
    reais = {fato(i) for i in todos if chosen[i].get('kind') == 'video' and not reconstrucao(i)}
    for i in todos:
        if reconstrucao(i):
            f = fato(i); k = ordem.index(f) if f in ordem else -1
            if f not in reais and not (k > 0 and ordem[k - 1] in reais):
                return False
    if max_fracao_reconstrucao is not None:
        tot = sum(chosen[i]['cap'] for i in todos) or 1
        if sum(chosen[i]['cap'] for i in todos if reconstrucao(i)) / tot > max_fracao_reconstrucao + 1e-9:
            return False
    return True


def reduzir_planos_para_sincronia(case, chosen, fala_ends, words, *, tri=None, dinamicos=('video', 'animation_clip', 'atlas_map'),
                                  max_fracao_reconstrucao=None, max_remocoes=4, nucleo=()):
    """E406 (run 48217051173): the MEASURED voice can speak a chapter faster
    than the sum of the MINIMUM durations of the shots planned for it (the
    pre-voice interval allowed up to words/1.85 s). Nothing may be retimed,
    frozen or sped up, so the only honest repair with the preserved voice is
    to use FEWER of the already reviewed shots of that claim.

    For every chapter whose per-claim sync fails, the smallest set of shots to
    leave out is searched (slots and optional shots first), keeping: at least
    one shot per claim; a filmed/dynamic shot for motion claims that had one;
    the opening shot of the film; the anchor of a labelled reconstruction in
    the same or previous fact; the reconstruction share bound. The text, the
    voice and the evidence of the remaining shots are unchanged.
    Returns (case or None, report)."""
    import copy
    import itertools
    tri = tri or {}
    c = copy.deepcopy(case)

    def fato(i):
        f = (tri.get(i) or {}).get('fatos') or []
        return f[0] if f else None

    def dinamico(i):
        return chosen[i].get('kind') in dinamicos

    def reconstrucao(i):
        return bool((tri.get(i) or {}).get('reconstrucao_explicativa'))

    def admissivel(cs):
        return reducao_admissivel(cs, c, chosen, tri, max_fracao_reconstrucao)

    def viavel(cs):
        ends, subs, rep = sincronia_conjunta(cs, chosen, fala_ends, words)
        return ends is not None

    if viavel(c):
        return c, {'schema': 'coringa.e406.reducao_sincronia.v1', 'publish': False, 'status': 'SINCRONIZADO', 'reducoes': [],
                   'esticar_ou_congelar': False, 'narracao_preservada': True}
    nucleo = set(nucleo or ())
    claims = [(k, j) for k, ch in enumerate(c['chapters']) for j, cl in enumerate(ch.get('claims') or []) if len(cl['needs']) > 1]
    cand = [('fora', k, j, i) for k, j in claims for i in c['chapters'][k]['claims'][j]['needs']]
    # extra slots and optional shots go first; within a claim the shot listed
    # LAST in the brief goes first (the brief lists the primary picture first)
    cand.sort(key=lambda x: (not (tri.get(x[3]) or {}).get('slot_de'), not (tri.get(x[3]) or {}).get('opcional'),
                             -c['chapters'][x[1]]['claims'][x[2]]['needs'].index(x[3])))

    def unidades(cl):
        return cl.get('units') or [cl['unit']]
    # Second resort: two adjacent claims of the SAME fact, none central, are
    # voiced over their joined shots (the support-sentence contract already
    # used before the voice); per-claim sync is relaxed only there.
    for k, ch in enumerate(c['chapters']):
        cls = ch.get('claims') or []
        for j in range(len(cls) - 1):
            a1, a2 = unidades(cls[j]), unidades(cls[j + 1])
            if len({u.split(':')[0] for u in a1 + a2}) == 1 and not (set(a1 + a2) & nucleo):
                cand.append(('funde', k, j, None))

    def aplicar(fora):
        cs = copy.deepcopy(c)
        for t, k, j, i in fora:
            if t == 'fora':
                cl = cs['chapters'][k]['claims'][j]
                cl['needs'] = [x for x in cl['needs'] if x != i]
        for k, j in {(k, j) for t, k, j, _ in fora if t == 'fora'}:
            antes = c['chapters'][k]['claims'][j]['needs']; cl = cs['chapters'][k]['claims'][j]
            if not cl['needs'] or (any(dinamico(i) for i in antes) and not any(dinamico(i) for i in cl['needs'])):
                return None
        for t, k, j, _ in sorted((m for m in fora if m[0] == 'funde'), key=lambda m: (m[1], -m[2])):
            cls = cs['chapters'][k]['claims']
            if j + 1 >= len(cls):
                return None
            x, y = cls[j], cls[j + 1]
            us = unidades(x) + unidades(y)
            cls[j:j + 2] = [{**x, 'units': us, 'text': x['text'] + ' ' + y['text'], 'needs': x['needs'] + y['needs'],
                             'apoio': [u for u in us if u != x['unit']], 'fusao_pos_voz_e406': True}]
        for k in {m[1] for m in fora}:
            cs['chapters'][k]['needs'] = [i for cl in cs['chapters'][k]['claims'] for i in cl['needs']]
        return cs

    for r in range(1, min(max_remocoes, len(cand)) + 1):
        for fora in itertools.combinations(cand, r):
            if any(t == 'funde' for t, *_ in fora) and any(t == 'fora' and (k, j) in {(m[1], m[2]) for m in fora if m[0] == 'funde'} | {(m[1], m[2] + 1) for m in fora if m[0] == 'funde'}
                                                      for t, k, j, _ in fora):
                continue
            cs = aplicar(fora)
            if cs is None or not admissivel(cs) or not viavel(cs):
                continue
            rel = [{'capitulo': c['chapters'][k].get('title'), 'afirmacao': c['chapters'][k]['claims'][j].get('unit'),
                    **({'plano_retirado': i} if t == 'fora' else {'fundida_com': c['chapters'][k]['claims'][j + 1].get('unit')})} for t, k, j, i in fora]
            return cs, {'schema': 'coringa.e406.reducao_sincronia.v1', 'publish': False, 'status': 'SINCRONIZADO', 'reducoes': rel,
                        'esticar_ou_congelar': False, 'narracao_preservada': True}
    return None, {'schema': 'coringa.e406.reducao_sincronia.v1', 'publish': False, 'status': 'SEM_SUBCONJUNTO_SINCRONIZAVEL', 'reducoes': [],
                  'esticar_ou_congelar': False, 'narracao_preservada': True}


def ajustar_variavel(limites, ends, desvios, inicio=0, *, preferencias=None):
    """``ajustar`` with one tolerance per boundary (last end fixed)."""
    k_n = len(ends)
    if k_n != len(limites) or k_n != len(desvios) or not k_n:
        return None
    if preferencias is None:preferencias=ends
    if len(preferencias)!=k_n:return None
    reach, prev = [], (inicio, inicio)
    for k, ((lo, hi), e, d) in enumerate(zip(limites, ends, desvios)):
        a, b = prev[0] + lo, prev[1] + hi
        w0, w1 = (e, e) if k == k_n - 1 else (e - d, e + d)
        a, b = max(a, w0), min(b, w1)
        if a > b:
            return None
        reach.append((a, b)); prev = (a, b)
    out = [0] * k_n
    out[-1] = ends[-1]
    for k in range(k_n - 2, -1, -1):
        lo, hi = limites[k + 1]
        a = max(reach[k][0], out[k + 1] - hi)
        b = min(reach[k][1], out[k + 1] - lo)
        if a > b:
            return None
        out[k] = min(max(preferencias[k], a), b)
    return out


def sincronia_conjunta(case, chosen, fala_ends, words, *, desvio_capitulo=MAX_DESVIO_CAPITULO, desvio_afirmacao=MAX_DESVIO_AFIRMACAO, ritmo=None):
    """E406 (run 48217051173): chapter cut points were fixed first and the
    claims were then fitted INSIDE them, so a chapter could pass while its
    claims could not, although a schedule satisfying BOTH tolerances existed.
    Here every claim of every chapter is one segment of a single schedule:
    chapter boundaries keep their tolerance (J/L cut, 1.2 s), claim boundaries
    keep theirs (0.5 s from the MEASURED start of the spoken claim), every
    segment stays within its reviewed [min, cap]. Nothing is stretched.
    Returns (image chapter ends or None, {chapter_index: [(needs, end)]}, report)."""
    segs, alvos, desv, donos = [], [], [], []
    f_starts = [0] + list(fala_ends[:-1])
    rows = []
    for idx, (ch, fs, fe) in enumerate(zip(case['chapters'], f_starts, fala_ends)):
        claims = ch.get('claims') or []
        partes = None
        if len(claims) >= 2 and [i for c in claims for i in c['needs']] == list(ch['needs']):
            ws = [w for w in words if fs / FPS - 0.05 <= float(w['s']) < fe / FPS]
            bounds, off = [], 0
            for j, c in enumerate(claims):
                if not j:
                    continue
                alvo = [_normal(x) for x in c['text'].split()[:2] if _normal(x)]
                k = next((k for k in range(off + 1, len(ws)) if [_normal(w['w']) for w in ws[k:k + len(alvo)]] == alvo), None)
                if k is None:
                    bounds = None; break
                bounds.append(round(float(ws[k]['s']) * FPS)); off = k
            if bounds and ws:
                partes = [(c['needs'], b) for c, b in zip(claims, bounds + [fe])]
            else:
                rows.append({'capitulo': ch.get('title'), 'status': 'PALAVRAS_MEDIDAS_NAO_CORRESPONDEM'})
                return None, {}, {'status': 'SINCRONIA_INCOMPLETA', 'capitulos': rows, 'capitulos_sem_sincronia': [ch.get('title')]}
        if partes is None:
            partes = [(list(ch['needs']), fe)]
        for j, (needs, e) in enumerate(partes):
            segs.append(_limites(chosen, needs)); alvos.append(e)
            desv.append(desvio_capitulo if j == len(partes) - 1 else desvio_afirmacao)
            donos.append((idx, needs, j == len(partes) - 1))
    preferencias=list(alvos)
    if ritmo:
        from .ritmo_narrado_e407 import preferir
        preferencias=[preferir(a,d,ritmo) for a,d in zip(alvos,desv)]
        preferencias[-1]=alvos[-1]
    adj = ajustar_variavel(segs, alvos, desv, preferencias=preferencias)
    if adj is None:
        # E407: name every conflicting run of segments (chapter, claim) with
        # its kind and frames, so recovery targets them all in one pass.
        conf = conflitos_cumulativos(segs, alvos, desv)
        idx_claim, cont = [], {}
        for (k, needs, _u) in donos:
            idx_claim.append((k, cont.get(k, 0))); cont[k] = cont.get(k, 0) + 1
        for c in conf:
            c['segmentos'] = [{'capitulo': idx_claim[s][0], 'afirmacao': idx_claim[s][1], 'needs': donos[s][1],
                               'limites': list(segs[s]), 'alvo_fala': alvos[s], 'desvio': desv[s]} for s in c.pop('capitulos')]
            c['capitulos'] = sorted({s['capitulo'] for s in c['segmentos']})
        return None, {}, {'schema': 'coringa.sincronia_conjunta.v1', 'status': 'SINCRONIA_INCOMPLETA', 'capitulos': rows,
                          'capitulos_sem_sincronia': ['CONJUNTA_SEM_SOLUCAO'], 'conflitos': conf}
    ends, subs = [], {}
    for (idx, needs, ultimo), x in zip(donos, adj):
        subs.setdefault(idx, []).append((needs, x))
        if ultimo:
            ends.append(x)
    subs = {k: v for k, v in subs.items() if len(v) >= 2}
    return ends, subs, {'schema': 'coringa.sincronia_conjunta.v1', 'publish': False, 'status': 'SINCRONIZADO', 'fronteiras_imagem': ends,
                        'capitulos_sem_sincronia': [], 'esticar_ou_congelar': False, 'narracao_preservada': True,
                        'desvio_capitulo_quadros': desvio_capitulo, 'desvio_afirmacao_quadros': desvio_afirmacao,
                        'alvos_fala_quadros':alvos,'preferencias_ritmo_quadros':preferencias,'fronteiras_segmentos_quadros':adj}


def busca_reparo(case, chosen, ends, words, extras, *, tri=None, nucleo=(), dinamicos=('video', 'animation_clip', 'atlas_map'),
                 profundidade=8, largura=24, admissivel=None):
    """E407 (auditoria A/B): conflict-guided repair of the joint schedule.

    The search only touches the segments named by the current conflicts:
    a FALA_LONGA segment may receive one more REVIEWED alternative of the
    same claim (``extras``: {chapter: [(need, unit)]}, all mutually
    admissible in one bridge cut); a FALA_CURTA segment may use one fewer of
    its shots (never its last, never the film's opening shot, never the last
    dynamic shot of a claim that had one). States are ranked by the frames
    still in conflict (best first, bounded beam); the first conflict-free
    state is returned. Text, voice and reviewed windows are untouched and
    nothing is stretched. Returns (case, steps) or (None, best_report)."""
    import copy
    tri = tri or {}
    primeiro = case['chapters'][0]['needs'][0]

    def custo(c):
        e, s, r = sincronia_conjunta(c, chosen, ends, words)
        if e is not None:
            return 0, []
        conf = r.get('conflitos')
        if conf is None:  # claim words do not match: not repairable here
            return None, []
        return sum(x['quadros'] for x in conf), conf

    def com(c, k, j, needs):
        c2 = copy.deepcopy(c)
        cl = c2['chapters'][k]['claims'][j]
        cl['needs'] = needs
        c2['chapters'][k]['needs'] = [i for x in c2['chapters'][k]['claims'] for i in x['needs']]
        return c2

    def movimentos(c, conf):
        out = []
        for x in conf:
            for g in x['segmentos']:
                k, j = g['capitulo'], g['afirmacao']
                claims = c['chapters'][k].get('claims') or []
                if j >= len(claims):
                    continue
                cl = claims[j]
                usados = {i for ch in c['chapters'] for i in ch['needs']}
                if x['tipo'] == 'FALA_LONGA':
                    unidades = set(cl.get('units') or [cl.get('unit')])
                    for i, u in extras.get(k, []):
                        if u in unidades and i not in usados and i in chosen:
                            # slots of a shot already in the claim first (continuity)
                            prio = 0 if (tri.get(i) or {}).get('slot_de') in cl['needs'] else 1
                            out.append((prio, ('+', k, j, i), com(c, k, j, cl['needs'] + [i])))
                else:
                    if len(cl['needs']) < 2:
                        continue
                    for i in cl['needs']:
                        if i == primeiro:
                            continue
                        resto = [n for n in cl['needs'] if n != i]
                        if any(chosen[n].get('kind') in dinamicos for n in cl['needs']) and not any(chosen[n].get('kind') in dinamicos for n in resto):
                            continue
                        prio = 0 if ((tri.get(i) or {}).get('slot_de') or (tri.get(i) or {}).get('opcional')) else 1
                        out.append((prio, ('-', k, j, i), com(c, k, j, resto)))
        return out

    c0, _ = custo(case)
    if c0 is None:
        return None, {'status': 'PALAVRAS_MEDIDAS_NAO_CORRESPONDEM'}
    if c0 == 0:
        return case, []
    fronteira, vistos = [(c0, [], case)], set()
    melhor = (c0, [], case)
    for _ in range(profundidade):
        prox = []
        for _custo, passos, c in fronteira:
            _x, conf = custo(c)
            for prio, mov, c2 in sorted(movimentos(c, conf), key=lambda m: m[0]):
                chave = tuple(tuple(ch['needs']) for ch in c2['chapters'])
                if chave in vistos:
                    continue
                vistos.add(chave)
                if admissivel and not admissivel(c2):
                    continue
                v, _ = custo(c2)
                if v is None:
                    continue
                if v == 0:
                    return c2, passos + [mov]
                prox.append((v, len(passos) + 1, prio, passos + [mov], c2))
        if not prox:
            break
        prox.sort(key=lambda z: z[:3])
        fronteira = [(v, ps, c) for v, _n, _p, ps, c in prox[:largura]]
        if fronteira[0][0] < melhor[0]:
            melhor = fronteira[0]
    _v, conf = custo(melhor[2])
    return None, {'status': 'SEM_REPARO', 'quadros_restantes': melhor[0], 'melhores_passos': melhor[1],
                  'conflitos_restantes': conf, '_melhor_case': melhor[2]}


def duracoes_faladas(case, fala_ends, words):
    """Measured spoken duration (s) of every claim {(chapter, claim): s},
    located like ``sincronia_conjunta`` (first two words of each claim in the
    MEASURED words of its chapter); a chapter whose words do not match gives
    its whole interval to its first claim only when it has one claim."""
    out = {}
    f_starts = [0] + list(fala_ends[:-1])
    for idx, (ch, fs, fe) in enumerate(zip(case['chapters'], f_starts, fala_ends)):
        claims = ch.get('claims') or []
        if not claims:
            continue
        if len(claims) == 1:
            out[(idx, 0)] = (fe - fs) / FPS; continue
        ws = [w for w in words if fs / FPS - 0.05 <= float(w['s']) < fe / FPS]
        bounds, off = [fs], 0
        for j, c in enumerate(claims):
            if not j:
                continue
            alvo = [_normal(x) for x in c['text'].split()[:2] if _normal(x)]
            k = next((k for k in range(off + 1, len(ws)) if [_normal(w['w']) for w in ws[k:k + len(alvo)]] == alvo), None)
            if k is None:
                bounds = None; break
            bounds.append(round(float(ws[k]['s']) * FPS)); off = k
        if bounds:
            bounds.append(fe)
            for j in range(len(claims)):
                out[(idx, j)] = (bounds[j + 1] - bounds[j]) / FPS
    return out


def recuperar_pos_voz(case, chosen, ends, words, *, tri=None, nucleo=(), max_fracao_reconstrucao=None,
                      alternativas=None, fiel=None):
    """E407: ONE post-voice resolution shared by the integral flow and the
    offline rehearsal (auditoria E407 A/B). With the measured voice fixed,
    it searches, in this order and all inside the same joint schedule
    (chapter AND claim boundaries, reviewed [min, cap], nothing stretched):

      1. the current cut (chapter J/L cuts, then per-claim sync);
      2. joint sync over chapters and claims (``sincronia_conjunta``);
      3. fewer of the already reviewed shots (``reduzir_planos_para_sincronia``);
      4. reviewed, unused alternatives of the claims of EVERY chapter of a
         cumulative conflict (not only chapters >1.2 s off alone), selected
         as a subset by the same reduction search.

    A new voice (textual variant) is never attempted here: the caller tries
    it only after this returns without a schedule. ``alternativas(indices)``
    returns (case, chosen) with the reviewed alternatives attached, or None;
    ``fiel(case)`` re-checks the verified speech of a reduced case.
    Returns a dict with status SINCRONIZADO (case, chosen, imagem_ends,
    subdivisoes) or SEM_SOLUCAO, and every attempt with its reason."""
    tentativas = []
    fiel = fiel or (lambda c: True)
    adjusted, temporal = fronteiras_capitulos(case, chosen, ends)

    def ok(nome, c, ch, e, subs, extra=None):
        tentativas.append({'etapa': nome, 'status': 'SINCRONIZADO', **(extra or {})})
        return {'status': 'SINCRONIZADO', 'metodo': nome, 'case': c, 'chosen': ch, 'imagem_ends': e, 'subdivisoes': subs,
                'temporal': temporal, 'tentativas': tentativas}

    if adjusted is not None:
        subs, sync = subdivisoes_por_afirmacao(case, chosen, ends, words, imagem_ends=adjusted)
        if sync['status'] == 'SINCRONIZADO':
            return ok('CORTE_ATUAL', case, chosen, adjusted, subs)
        tentativas.append({'etapa': 'CORTE_ATUAL', 'status': sync['status'], 'capitulos': sync['capitulos_sem_sincronia']})
    else:
        tentativas.append({'etapa': 'CORTE_ATUAL', 'status': temporal['status'], 'conflitos': temporal.get('conflitos_cumulativos')})
    e2, s2, r2 = sincronia_conjunta(case, chosen, ends, words)
    if e2 is not None:
        return ok('SINCRONIA_CONJUNTA', case, chosen, e2, s2)
    tentativas.append({'etapa': 'SINCRONIA_CONJUNTA', 'status': r2['status'], 'capitulos': r2.get('capitulos_sem_sincronia'),
                       'conflitos': r2.get('conflitos')})

    def reduzir(nome, c, ch):
        cr, red = reduzir_planos_para_sincronia(c, ch, ends, words, tri=tri, max_fracao_reconstrucao=max_fracao_reconstrucao, nucleo=nucleo)
        if cr is None:
            tentativas.append({'etapa': nome, 'status': red['status']}); return None
        if not fiel(cr):
            tentativas.append({'etapa': nome, 'status': 'FALA_NAO_VERIFICADA_APOS_REDUCAO'}); return None
        e3, s3, r3 = sincronia_conjunta(cr, ch, ends, words)
        if e3 is None:
            tentativas.append({'etapa': nome, 'status': r3['status']}); return None
        return ok(nome, cr, ch, e3, s3, {'reducoes': red['reducoes']})

    r = reduzir('REDUCAO_DE_PLANOS', case, chosen)
    if r:
        return r
    diagnostico = {'case': case, 'chosen': chosen}
    envolvidos = set(temporal.get('indices_a_corrigir') or [])
    for x in tentativas:  # chapters of joint (claim-level) conflicts too
        for c in x.get('conflitos') or []:
            envolvidos |= set(c.get('capitulos') or [])
    if not envolvidos:
        titulos = {x for t in tentativas for x in (t.get('capitulos') or []) if isinstance(x, str)}
        envolvidos = {k for k, ch in enumerate(case['chapters']) if ch.get('title') in titulos}
    if alternativas and envolvidos:
        alt = alternativas(sorted(envolvidos))
        if alt is None:
            tentativas.append({'etapa': 'ALTERNATIVAS_REVISADAS', 'status': 'SEM_ALTERNATIVA_REVISADA', 'capitulos': sorted(envolvidos)})
        else:
            extras, ch_all, confirmar = alt
            adm = (lambda c: reducao_admissivel(c, case, ch_all, tri, max_fracao_reconstrucao))
            c2, passos = busca_reparo(case, ch_all, ends, words, extras, tri=tri, nucleo=nucleo, admissivel=adm)
            if c2 is None:
                melhor = passos.pop('_melhor_case', None)
                tentativas.append({'etapa': 'REPARO_GUIADO_POR_CONFLITO', **passos, 'capitulos': sorted(envolvidos)})
                if melhor is not None:
                    diagnostico = {'case': melhor, 'chosen': ch_all}
            else:
                ch_final = confirmar(c2)
                if ch_final is None:
                    tentativas.append({'etapa': 'REPARO_GUIADO_POR_CONFLITO', 'status': 'PONTE_NAO_CONFIRMOU_O_CORTE', 'passos': passos})
                elif not fiel(c2):
                    tentativas.append({'etapa': 'REPARO_GUIADO_POR_CONFLITO', 'status': 'FALA_NAO_VERIFICADA_APOS_REPARO', 'passos': passos})
                else:
                    e5, s5, r5 = sincronia_conjunta(c2, ch_final, ends, words)
                    if e5 is not None:
                        return ok('REPARO_GUIADO_POR_CONFLITO', c2, ch_final, e5, s5,
                                  {'passos': [{'acao': 'acrescentar' if m[0] == '+' else 'retirar', 'capitulo': m[1], 'afirmacao': m[2], 'plano': m[3]} for m in passos]})
                    tentativas.append({'etapa': 'REPARO_GUIADO_POR_CONFLITO', 'status': 'CORTE_CONFIRMADO_SEM_SINCRONIA', 'passos': passos})
    # The closest repaired cut is returned for DIAGNOSIS only (the offline
    # rehearsal evaluates later gates conditionally); it never authorizes.
    return {'status': 'SEM_SOLUCAO', 'temporal': temporal, 'tentativas': tentativas, 'capitulos_envolvidos': sorted(envolvidos),
            'diagnostico': diagnostico}
