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
        todos = [i for ch in cs['chapters'] for i in ch['needs']]
        if not todos or todos[0] != c['chapters'][0]['needs'][0]:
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
        return None, {}, {'schema': 'coringa.sincronia_conjunta.v1', 'status': 'SINCRONIA_INCOMPLETA', 'capitulos': rows,
                          'capitulos_sem_sincronia': ['CONJUNTA_SEM_SOLUCAO']}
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
