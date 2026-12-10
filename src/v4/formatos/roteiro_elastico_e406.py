"""E406 — elastic script: the editorial director sizes the film from evidence.

A fixed brief written before any media exists either over-promises (sentences
without picture) or under-fills (verified picture with nothing to say over it).
This module gives the existing asset-first selector three generic, theme
independent capabilities. Nothing here writes text: every sentence still
comes from a curated fact whose anchors are confirmed in a network document
by ``verificacao_factual_e405`` at run time.

1. RESERVE FACTS (``editorial_asset_first.fatos_reserva``). A brief may carry
   additional curated facts (same contract as ``fatos``: curadoria with
   anchors, needs, chapter). They are never central; the director voices one
   only when it has its own reviewed picture, and drops it first when the film
   would be too long. Their position in ``fatos`` is their narrative place.

2. ACERVO FIRST. Reserve needs are ordinary registered needs: reviews are
   never transferred between needs (a review binds one sentence). The
   acquisition director reviews ALREADY ACQUIRED originals (local route, no
   download) for them before any network search, and never opens a network
   search for a reserve need while a base need still lacks picture.

3. DURATION BAND. The target is computed from the MEASURED narrator rate:
   preferred band (default 65-75 s) in words = band x rate. Below the band the
   film is still valid when >= the minimum (60 s); above it, the director drops
   the least relevant optional facts (reserve first) while the edit stays
   applied. The band guides choices; it never blocks a valid film.

A brief may also mark TRANSITION units (``unidades_de_transicao``): a sentence
that bridges to a given next fact (or closes the film, target ``null``). A
reserve fact is never inserted between a spoken transition and its target.
"""
from __future__ import annotations

import math
import re
from copy import deepcopy

SCHEMA = 'coringa.e406.roteiro_elastico.v1'
FAIXA_PREFERIDA_S = (65.0, 75.0)
RELEVANCIA_RESERVA = 1
PLANO_MAX_S = 3.8
FALA_MAX_PALAVRAS_S = 3.0
PALAVRAS_POR_PLANO = int(PLANO_MAX_S * FALA_MAX_PALAVRAS_S + 1e-9)   # 11


def politica(case):
    return case.get('editorial_asset_first') or {}


def reserva(case):
    """{fact_id: relevance} of reserve facts (higher = more relevant)."""
    r = politica(case).get('fatos_reserva') or {}
    if not isinstance(r, dict):
        raise ValueError('E406-RESERVA-FORMATO')
    out = {}
    for f, v in r.items():
        rel = v.get('relevancia', RELEVANCIA_RESERVA) if isinstance(v, dict) else v
        if not isinstance(f, str) or type(rel) is not int or rel < 0:
            raise ValueError('E406-RESERVA-RELEVANCIA')
        out[f] = rel
    return out


def transicoes(case):
    t = politica(case).get('unidades_de_transicao') or {}
    if not isinstance(t, dict) or any(not isinstance(k, str) or (v is not None and not isinstance(v, str)) for k, v in t.items()):
        raise ValueError('E406-TRANSICAO-FORMATO')
    return t


def validar(case):
    """Structural contract of the elastic brief (raises on violation)."""
    pol = politica(case)
    fatos = {f['id'] for f in case.get('fatos') or []}
    res = reserva(case)
    if not set(res) <= fatos:
        raise ValueError('E406-RESERVA-FATO-AUSENTE')
    nucleo = {u.split(':')[0] for u in pol.get('core_units') or []}
    if nucleo & set(res):
        raise ValueError('E406-RESERVA-CENTRAL')
    for a in pol.get('authorized_angles') or []:
        if {u.split(':')[0] for u in a.get('core_units') or []} & set(res):
            raise ValueError('E406-RESERVA-CENTRAL')
    for f in case.get('fatos') or []:
        if f['id'] in res and (f.get('curadoria_documental') or {}).get('estado') != 'REVISADA':
            raise ValueError('E406-RESERVA-SEM-CURADORIA')
    unidades = set()
    for f in case.get('fatos') or []:
        for i, s in enumerate(re.split(r'(?<=[.!?])\s+', (f.get('descricao') or '').strip()), 1):
            if s:
                unidades.add(f"{f['id']}:{i}")
    for k, alvo in transicoes(case).items():
        if k not in unidades or (alvo is not None and alvo not in fatos):
            raise ValueError('E406-TRANSICAO-ALVO')
    # A reviewed video shot lasts at most PLANO_MAX_S; the selector needs
    # picture >= words / FALA_MAX_PALAVRAS_S. A reserve sentence longer than one
    # shot can cover must have at least two registered needs (two shots), or
    # it could never be voiced even with perfect evidence (48205543476).
    ru = pol.get('review_units') or {}
    for f in case.get('fatos') or []:
        if f['id'] not in res:
            continue
        for i, t in enumerate(re.split(r'(?<=[.!?])\s+', (f.get('descricao') or '').strip()), 1):
            k = f"{f['id']}:{i}"
            if len(t.split()) > PALAVRAS_POR_PLANO and sum(1 for u in ru.values() if u == k) < 2:
                raise ValueError('E406-RESERVA-FRASE-MAIOR-QUE-UM-PLANO:' + k)
    faixa = faixa_preferida(case)
    if not (0 < faixa[0] <= faixa[1]):
        raise ValueError('E406-FAIXA')
    return True


def faixa_preferida(case, minimum=60):
    """Explicit brief band, else the default band (65-75 s for the 60 s
    minimum) scaled to the film minimum in use."""
    f = politica(case).get('faixa_duracao_preferida_s')
    if f:
        return float(f[0]), float(f[1])
    k = float(minimum) / 60.0
    return FAIXA_PREFERIDA_S[0] * k, FAIXA_PREFERIDA_S[1] * k


def faixa(case, palavras, taxa, minimum=60):
    lo, hi = faixa_preferida(case, minimum)
    est = palavras / taxa if taxa else 0
    estado = 'DENTRO' if lo - 1e-9 <= est <= hi + 1e-9 else ('ACIMA' if est > hi else ('ABAIXO' if est >= minimum else 'ABAIXO_DO_MINIMO'))
    return {'schema': SCHEMA, 'taxa_palavras_s': taxa, 'preferida_s': [lo, hi], 'minimo_s': minimum,
            'palavras_preferidas': [math.ceil(lo * taxa), math.floor(hi * taxa)], 'palavras': palavras,
            'fala_estimada_s': round(est, 2), 'estado': estado, 'restricao_rigida': False}


def sem_reserva(case):
    """The brief as it was before its reserve was added (resumption check):
    reserve facts, their needs, chapters, mappings and the elastic policy keys
    removed. Everything else must be byte-identical for a resumption."""
    c = deepcopy(case)
    res = set(reserva(c))
    ids = {n['id'] for n in c.get('necessidades') or [] if set(n.get('fatos') or []) & res}
    c['fatos'] = [f for f in c.get('fatos') or [] if f['id'] not in res]
    c['necessidades'] = [n for n in c.get('necessidades') or [] if n['id'] not in ids]
    c['chapters'] = [ch for ch in c.get('chapters') or [] if not set(ch.get('needs') or []) & ids]
    pol = c.get('editorial_asset_first')
    if isinstance(pol, dict):
        # subject_queries only steer discovery (portfolio cached per query;
        # reviews are bound to candidate+need), never what a review approved.
        for k in ('fatos_reserva', 'unidades_de_transicao', 'faixa_duracao_preferida_s', 'subject_queries'):
            pol.pop(k, None)
        for k in ('review_units', 'complement_units'):
            if isinstance(pol.get(k), dict):
                pol[k] = {i: u for i, u in pol[k].items() if i not in ids and u.split(':')[0] not in res}
    return c


def candidatos_corte(case, selecionadas):
    """Optional facts the director may drop when the film is above the band:
    reserve facts and facts with an explicitly declared relevance, never a
    fact carrying a central unit; least relevant and latest first."""
    pol = politica(case)
    res = reserva(case)
    rel = {**{f: int(v) for f, v in (pol.get('relevancia_fatos') or {}).items()}, **res}
    nucleo = {u.split(':')[0] for u in pol.get('core_units') or []}
    ordem = [f['id'] for f in case['fatos']]
    usados = {u.split(':')[0] for u in selecionadas}
    cand = [f for f in rel if f in usados and f not in nucleo]
    return sorted(cand, key=lambda f: (rel[f], f not in res, -ordem.index(f)))


def necessidades_alteradas(antigo, novo):
    """E407 resumption: needs whose own record or whose facts changed (their
    journaled reviews no longer apply). Returns None when anything else in
    the brief differs (policy, other needs, chapters of unchanged facts)."""
    fa = {f['id']: f for f in antigo.get('fatos') or []}
    fn = {f['id']: f for f in novo.get('fatos') or []}
    if set(fa) != set(fn):
        return None
    fatos_mud = {i for i in fa if fa[i] != fn[i]}
    na = {n['id']: n for n in antigo.get('necessidades') or []}
    nn = {n['id']: n for n in novo.get('necessidades') or []}
    # added or removed needs count as changed (no journal applies to them)
    mud = {i for i in set(na) | set(nn) if na.get(i) != nn.get(i) or set((na.get(i) or nn.get(i)).get('fatos') or []) & fatos_mud}
    def resto(c):
        c = sem_reserva(c)
        c['fatos'] = [f for f in c.get('fatos') or [] if f['id'] not in fatos_mud]
        c['necessidades'] = [n for n in c.get('necessidades') or [] if n['id'] not in mud]
        # a chapter of an unchanged fact keeps its identity; only the changed
        # needs leave it (a chapter of a rewritten fact leaves entirely)
        fala_mud = {f['descricao'] for f in fa.values() if f['id'] in fatos_mud} | {f['descricao'] for f in fn.values() if f['id'] in fatos_mud}
        c['chapters'] = [{**ch, 'needs': [i for i in ch.get('needs') or [] if i not in mud]} for ch in c.get('chapters') or []
                         if ch.get('speech') not in fala_mud]
        pol = c.get('editorial_asset_first')
        if isinstance(pol, dict):
            for k in ('review_units', 'complement_units'):
                if isinstance(pol.get(k), dict):
                    pol[k] = {i: u for i, u in pol[k].items() if i not in mud and u.split(':')[0] not in fatos_mud}
            for k in ('core_units', 'motion_units'):
                if isinstance(pol.get(k), list):
                    pol[k] = [u for u in pol[k] if u.split(':')[0] not in fatos_mud]
            # sentence ordering constraints never change what a review approved
            pol.pop('unit_dependencies', None)
        return c
    return sorted(mud) if resto(antigo) == resto(novo) else None


def fatos_alterados(antigo, novo):
    fa = {f['id']: f for f in antigo.get('fatos') or []}
    return sorted(i for i, f in ((f['id'], f) for f in novo.get('fatos') or []) if fa.get(i) != f)
