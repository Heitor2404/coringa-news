"""P11 (3ª rodada): the global planner is the selection AUTHORITY.

Input: needs (with centrality, dependencies, chapter) and, per need, options
that already passed every per-candidate gate (bytes, provenance, window,
rights, pertinence). Only VALIDATED resources are options; potential
capacity (an ATLAS not yet produced, an animation not reviewed) is never an
option here — it only steers acquisition/production upstream.

Objective, lexicographic (hard constraints first):
  hard  : no exclusivity conflict (same page/SHA, overlapping or same-fact
          windows without distinct action, semantic repetition P26);
          a need is credited only if the needs it depends on are covered;
          per-chapter sum of minimum durations fits the measured speech
          budget when one is known (temporal viability).
  1. core needs, then DISTINCT spoken units with evidence (E415: a spare second
     picture of one sentence never takes the only picture of another), then
     central claims covered
  2. all needs covered (dependency-consistent)
  3. film temporally viable (sum of capacities >= minimum)
  4. explanatory quality (sum of reviewed quality)
  5. informative diversity (distinct modalities + distinct originals)
  6. raw seconds
  7. preference (rank inside each need: lower is better)
Raw seconds come AFTER coverage, viability and quality, so a longer but
factually inferior or unviable combination never wins.

`resolver` closes the loop: plan -> validate the chosen options (cached,
each validation done once) -> drop the failing option -> recompute GLOBALLY
-> ... until a fully validated plan or a precise diagnosis. It never falls
back to greedy selection.
"""
from __future__ import annotations

import math

SCHEMA = 'coringa.global_plan.v2'


def _nuc(needs, i):
    """E415: a core UNIT counts once; its spare pictures rank as ordinary needs."""
    v = needs[i].get('nucleo')
    return (i if v is True else v) if v else None


def _score(pick, needs, opts, minimo_s):
    covered = set(pick)
    # dependency consistency: iterate until fixpoint (only needs that declare
    # dependencies can drop; most picks have none -> one pass, no rescans)
    dep = [(i, needs[i].get('depende_de')) for i in covered if needs[i].get('depende_de')]
    changed = bool(dep)
    while changed:
        changed = False
        for i, ds in dep:
            if i in covered and any(d not in covered for d in ds):
                covered.discard(i); changed = True
    central = cap = qual = 0.0
    nucleo = set()
    unidades = set()
    pref = 0
    mods, shas = set(), set()
    for i in covered:
        if needs[i].get('central', True):
            central += 1
        if needs[i].get('nucleo'):
            nucleo.add(_nuc(needs, i))
        if needs[i].get('unidade') is not None:
            unidades.add(needs[i]['unidade'])
        o = opts[i][pick[i]]
        cap += o['cap']; qual += float(o.get('qualidade', 0)); pref += pick[i]
        mods.add(o.get('modalidade')); shas.add(o['reserva'].get('sha'))
    central = int(central)
    viable = cap + 1e-9 >= minimo_s
    div = len(mods) + len(shas)
    return (len(nucleo), len(unidades), central, len(covered), int(viable), round(qual, 6), div, round(cap, 6), -pref), covered


def planejar(needs: dict, opcoes: dict, conflito, *, minimo_s=60.0, orcamento_capitulos=None, max_nos=40000, metas_capitulos=None) -> dict:
    """needs: {id: {'central':bool,'depende_de':[...],'capitulo':int}}
    opcoes: {id: [ {'chave','reserva','cap','min','qualidade','modalidade'} ... ]} (preference order)
    conflito(res_a, res_b) -> bool. orcamento_capitulos: {capitulo: seconds} or None."""
    ids = [i for i in needs if opcoes.get(i)]
    # most constrained first; central needs before optional ones
    ids.sort(key=lambda i: (not needs[i].get('nucleo'), not needs[i].get('central', True), len(opcoes[i])))
    # pairwise conflict cache (each pair evaluated once)
    cache = {}

    def conf(a, b):
        k = (a['chave'], b['chave']) if a['chave'] < b['chave'] else (b['chave'], a['chave'])
        if k not in cache:
            cache[k] = bool(conflito(a['reserva'], b['reserva']))
        return cache[k]

    # E407 efficiency (exact, same search order and result): each option gets
    # an index; an option's conflicts with ALL options are evaluated once, the
    # first time it is chosen, into a bitmask. A node then tests a candidate
    # against the union mask of the chosen options in O(1) instead of
    # conf(o, u) for every chosen u (run 48473422499: 70 M calls = 52 s).
    todas = [o for i in ids for o in opcoes[i]]
    idx = {id(o): n for n, o in enumerate(todas)}
    mascaras = {}

    def mascara(o):
        m = mascaras.get(id(o))
        if m is None:
            m = 0
            for n, p in enumerate(todas):
                if p is not o and conf(o, p):
                    m |= 1 << n
            mascaras[id(o)] = m
        return m

    best = {'score': None, 'rank': None, 'pick': {}}
    nodes = [0]
    total_central = sum(1 for i in ids if needs[i].get('central', True))
    used_min = {}

    def fits(i, o):
        if not orcamento_capitulos:
            return True
        c = needs[i].get('capitulo')
        if c not in orcamento_capitulos:
            return True
        return used_min.get(c, 0.0) + o['min'] <= orcamento_capitulos[c] + 1e-6

    def dfs(k, pick, chosen, central_count, bloqueio=0):
        nodes[0] += 1
        if nodes[0] > max_nos:
            return
        score, covered = _score(pick, needs, opcoes, minimo_s)
        # During acquisition, reward closing estimated chapter deficits before
        # quality tie-breaks, without sacrificing central/total coverage.
        caps = {}
        for nid in covered:
            # E407: targets may be per chapter (int) or per claim ((k, j)):
            # post-voice, the MEASURED duration of each spoken claim
            for ch in (needs[nid].get('capitulo'), needs[nid].get('afirmacao')):
                if ch is not None:
                    caps[ch] = caps.get(ch, 0.0) + opcoes[nid][pick[nid]]['cap']
        temporal = sum(min(float(target), caps.get(ch, 0.0)) for ch, target in (metas_capitulos or {}).items())
        rank = (*score[:5], round(temporal, 6), *score[5:])
        if best['rank'] is None or rank > best['rank']:
            best.update(score=score, rank=rank, pick=dict(pick))
        if k == len(ids):
            return
        remaining_central = sum(1 for i in ids[k:] if needs[i].get('central', True))
        remaining_nucleo = len({_nuc(needs, i) for i in (*pick, *ids[k:])} - {None})
        remaining_units = len({needs[i].get('unidade') for i in (*pick, *ids[k:])} - {None})
        if best['score'] is not None and (remaining_nucleo, remaining_units, central_count + remaining_central) < best['score'][:3]:
            return
        i = ids[k]
        for rank, o in enumerate(opcoes[i]):
            if not fits(i, o) or (bloqueio >> idx[id(o)]) & 1:
                continue
            c = needs[i].get('capitulo')
            pick[i] = rank; chosen.append(o); used_min[c] = used_min.get(c, 0.0) + o['min']
            dfs(k + 1, pick, chosen, central_count + int(needs[i].get('central', True)), bloqueio | mascara(o))
            used_min[c] -= o['min']; chosen.pop(); del pick[i]
        dfs(k + 1, pick, chosen, central_count, bloqueio)

    dfs(0, {}, [], 0)
    score, covered = _score(best['pick'], needs, opcoes, minimo_s) if best['score'] else ((0,) * 9, set())
    pick = {i: best['pick'][i] for i in covered}
    return {'schema': SCHEMA, 'escolha': pick, 'pontuacao': {'nucleo': score[0], 'unidades': score[1], 'centrais': score[2], 'cobertas': score[3], 'viavel_tempo': bool(score[4]),
            'qualidade': score[5], 'diversidade': score[6], 'segundos_brutos': score[7]},
            'nos': nodes[0], 'exato': nodes[0] <= max_nos, 'conflitos_avaliados': len(cache), 'centrais_planejaveis': total_central}


def resolver(needs, opcoes, conflito, validar, *, minimo_s=60.0, orcamento_capitulos=None, max_iter=None, metas_capitulos=None):
    """Plan, validate, remove failing options, recompute globally.

    validar(need_id, option) -> (ok: bool, motivo: str|None). Results are cached
    by option key: a validation that already passed is never repeated."""
    opcoes = {i: list(v) for i, v in opcoes.items()}
    validados, removidas, iteracoes = {}, [], []
    max_iter = max_iter or (1 + sum(len(v) for v in opcoes.values()))
    plano = None
    for it in range(max_iter):
        plano = planejar(needs, opcoes, conflito, minimo_s=minimo_s, orcamento_capitulos=orcamento_capitulos, metas_capitulos=metas_capitulos)
        falhas = []
        novas = 0
        for i, rank in plano['escolha'].items():
            o = opcoes[i][rank]
            if o['chave'] not in validados:
                validados[o['chave']] = validar(i, o); novas += 1
            ok, motivo = validados[o['chave']]
            if not ok:
                falhas.append((i, o, motivo))
        iteracoes.append({'iteracao': it, 'escolhas': len(plano['escolha']), 'validacoes_novas': novas, 'falhas': [[i, o['chave'], m] for i, o, m in falhas],
                          'pontuacao': plano['pontuacao']})
        if not falhas:
            break
        for i, o, motivo in falhas:
            opcoes[i] = [x for x in opcoes[i] if x['chave'] != o['chave']]
            removidas.append({'id': i, 'chave': o['chave'], 'motivo': motivo})
    escolha = {i: opcoes[i][r] for i, r in plano['escolha'].items()}
    nao_cobertas = [i for i in needs if i not in escolha]
    diagnostico = []
    for i in nao_cobertas:
        motivos = [r for r in removidas if r['id'] == i]
        if not opcoes.get(i) and not motivos:
            diagnostico.append({'id': i, 'central': needs[i].get('central', True), 'motivo': 'SEM_OPCAO_VALIDADA'})
        elif not opcoes.get(i):
            diagnostico.append({'id': i, 'central': needs[i].get('central', True), 'motivo': 'TODAS_OPCOES_REPROVADAS_NA_REVALIDACAO', 'reprovacoes': motivos})
        else:
            diagnostico.append({'id': i, 'central': needs[i].get('central', True), 'motivo': 'CONFLITO_OU_TEMPO_COM_ESCOLHAS_SUPERIORES',
                                'opcoes_restantes': [o['chave'] for o in opcoes[i]]})
    return escolha, {'schema': SCHEMA, 'pontuacao': plano['pontuacao'], 'nos': plano['nos'], 'exato': plano['exato'],
                     'iteracoes': iteracoes, 'opcoes_removidas': removidas, 'validacoes_executadas': len(validados),
                     'diagnostico': diagnostico, 'retorno_guloso': False}


def conflito_padrao(conflita_regra, repeticao=None):
    """Bridge exclusivity rule + semantic repetition (P26)."""
    def f(a, b):
        if conflita_regra(a, b):
            return True
        if repeticao is not None and a.get('assinatura') and b.get('assinatura'):
            return repeticao(a['assinatura'], b['assinatura'])['repeticao']
        return False
    return f
