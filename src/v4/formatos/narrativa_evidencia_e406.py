"""E406 — evidence-driven narrative capacity (structural, theme independent).

Two structural rigidities kept every brief below the 60 s gate:

1. ONE shot per predetermined need. A source sentence of 15-20 words needs
   5-10 s of picture, while a reviewed window is at most ~3.8 s. With one
   window per registered need the film capacity was capped by the number of
   needs written before any media existed (18 needs x 3.8 s), not by the
   evidence actually reviewed. ``expandir_slots`` turns every additional,
   independently approved window of a registered need into an optional shot
   SLOT of that same need. A slot keeps the base need's review identity
   (reviews are never transferred between needs), its options are always
   rebuilt and revalidated from their own source-bound review, and the global
   planner still vetoes overlap and semantic repetition. Nothing is approved
   here; capacity comes only from windows the inspector already approved.

2. Explanatory complements existed only for gaps written into the brief.
   ``derivar_complementos`` asks the canonical planner (dry run, no voice,
   no network) which verified sentences still lack usable picture and routes
   the eligible ones to the EXISTING native compiler as explicitly labelled
   conceptual schematics ("ESQUEMA CONCEITUAL · SEM ESCALA"). A gap about a
   real behaviour (an animal action, a natural event) may only be explained
   by a schematic when the film also shows real footage of the same subject
   in the same or the preceding fact (anchor), and the share of such
   reconstructions is bounded (see asset_first_e405). A schematic is never
   presented or credited as a record.

The derived needs are kept in their own artifact (``complementos-derivados-e406.json``)
and re-derived deterministically from the brief at every use, so the
authorized brief and the reviewed report stay byte-identical.
"""
from __future__ import annotations

import hashlib
import json
from copy import deepcopy
from pathlib import Path

SCHEMA = 'coringa.e406.complementos_derivados.v1'
SLOT_SEP = '_s'
# E406: no operational quota. Every independently approved window may become
# a shot slot, and every eligible uncovered unit may receive a complement;
# quality gates (repetition, continuity, anchor, share) decide, not counts.
MAX_SLOTS = None
MAX_DERIVADOS = None
# Gap types the existing native compiler can explain without inventing data.
TIPOS_EXPLICAVEIS = ('mecanismo_conceitual', 'relacao_causal', 'comparacao', 'dado_quantitativo', 'mecanismo_comportamento')


def _aprovados(row):
    """Distinct approved windows of one registered need (approximate count used
    only to size the number of optional slots; the bridge revalidates each)."""
    out = set()
    for rodada in row.get('rodadas') or []:
        for c in (rodada.get('pesquisa') or {}).get('candidatos') or []:
            d = c.get('decisao') or {}
            h = (c.get('aquisicao') or {}).get('sha256')
            if not h:continue
            if d.get('estado') == 'PERTINENTE_PRIVADO' and d.get('necessidade_id') == row.get('necessidade_id'):
                out.add((h, d.get('revisao_id')))
            if c.get('tipo') == 'video':
                for j in c.get('janelas') or []:
                    dj = j.get('decisao') or {}
                    rid = (j.get('pacote') or {}).get('revisao_id')
                    if rid and dj.get('estado') == 'PERTINENTE_PRIVADO' and dj.get('revisao_id') == rid and dj.get('necessidade_id') == row.get('necessidade_id'):
                        out.add((h, rid))
    return out


def slot_id(base, k):
    return f'{base}{SLOT_SEP}{k}'


def expandir_slots(report, case, *, max_slots=MAX_SLOTS):
    """Return (report, case, audit) with optional shot slots for every registered
    need that has more than one approved window. Pure, deterministic, additive."""
    from . import asset_first_e405 as AF
    if report.get('asset_first') is None or not case.get('editorial_asset_first'):
        return report, case, {'schema': 'coringa.e406.slots.v1', 'aplicado': False, 'motivo': 'SEM_POLITICA_ASSET_FIRST', 'slots': {}}
    r = deepcopy(report); c = deepcopy(case)
    pol = c['editorial_asset_first']
    tri = {n['id']: n for n in r['triagem']}
    rows = {x['necessidade_id']: x for x in r['cobertura']}
    opts = {o['id']: o for o in r['asset_first']['options']}
    mapped = AF.registered_scope(c, list(tri.values()))
    slots = {}
    for i, n in list(tri.items()):
        # E406: a complement need filled by reviewed REAL footage (not a native
        # schematic) gains slots from its other approved windows too.
        if n.get('slot_de') or n.get('necessidade') not in ('registro', 'lacuna_explicativa') or i not in mapped or i not in opts:
            continue
        row = rows.get(i) or {}
        if row.get('estado') != 'CANDIDATO_PRIVADO_REVISADO':
            continue
        extra = len(_aprovados(row)) - 1 if max_slots is None else min(max_slots, len(_aprovados(row)) - 1)
        if extra <= 0 or slot_id(i, 1) in tri:   # already expanded: idempotent
            continue
        novos = []
        for k in range(1, extra + 1):
            sid = slot_id(i, k)
            if sid in tri:
                raise ValueError('E406-SLOT-COLISAO')
            tri[sid] = None
            ns = deepcopy(n); ns['id'] = sid; ns['slot_de'] = i; ns['opcional'] = True
            rs = deepcopy(row); rs['necessidade_id'] = sid
            r['triagem'].append(ns); r['cobertura'].append(rs)
            r['asset_first']['options'].append({**deepcopy(opts[i]), 'id': sid})
            if n.get('necessidade') == 'lacuna_explicativa':
                pol.setdefault('complement_units', {})[sid] = mapped[i]
            elif not i.startswith('af-'):
                pol.setdefault('review_units', {})[sid] = mapped[i]
            novos.append(sid)
        for lst in (c.get('necessidades'),):
            if isinstance(lst, list):
                pos = next((j for j, x in enumerate(lst) if x['id'] == i), None)
                if pos is not None:
                    lst[pos + 1:pos + 1] = [next(x for x in r['triagem'] if x['id'] == s) for s in novos]
        for ch in c.get('chapters') or []:
            if i in ch['needs']:
                p = ch['needs'].index(i)
                ch['needs'][p + 1:p + 1] = novos
        slots[i] = novos
    r['case'] = c
    return r, c, {'schema': 'coringa.e406.slots.v1', 'aplicado': bool(slots), 'slots': slots,
                  'slots_total': sum(len(v) for v in slots.values()), 'publicar': False, 'credito_cobertura': False}


# ───────────────────────── derived explanatory complements ─────────────────────────
def _unidades_sem_imagem(report, case, prepare):
    """Dry run of the canonical selector (no voice, no network): verified units
    whose picture is missing or temporally insufficient."""
    from . import asset_first_e405 as AF
    _, _, _, gate, audit = AF.choose(report, case, prepare, allow_alternative=False)
    faltam = list(audit.get('missing_core_units') or [])
    for x in audit.get('skipped_units') or []:
        if x.get('reason') in ('SEM_EVIDENCIA_REVISADA', 'CAPACIDADE_TEMPORAL_INCOMPATIVEL', 'SEM_GANCHO_FILMADO', 'CAPACIDADE_TEMPORAL_INCOMPATIVEL_APOIO', 'APOIO_SEM_EVIDENCIA_VIZINHA') and x['unit'] not in faltam:
            faltam.append(x['unit'])
    # When the film is short overall, every mechanism sentence may gain an
    # explanatory complement next to its real footage (capacity, not credit).
    curto = (audit.get('feasible_capacity_s') or audit.get('verified_capacity_s') or 0) < 60 or audit.get('reason') == 'FALA_VERIFICADA_CURTA_PARA_MINIMO'
    return faltam, curto, audit


def derivar_complementos(report, case, prepare, *, verificadas=None, maximo=MAX_DERIVADOS):
    """Derived lacuna_explicativa needs for verified units without usable picture.
    Returns the artifact dict (never mutates the inputs)."""
    from . import asset_first_e405 as AF
    if not case.get('editorial_asset_first') or report.get('asset_first') is None:
        return {'schema': SCHEMA, 'publicar': False, 'credito_cobertura': False, 'necessidades': [], 'motivo': 'SEM_POLITICA_ASSET_FIRST'}
    c = deepcopy(case); tri = [deepcopy(n) for n in report['triagem']]
    pol = c['editorial_asset_first']; u = AF.units(c)
    core = set(pol.get('core_units') or [])
    faltam, curto, audit = _unidades_sem_imagem(report, case, prepare)
    mapped = AF.registered_scope(c, tri)
    if curto:
        for k in u:
            if k not in faltam and AF.tipo_lacuna({'necessidade': 'registro', 'evidencia_visual': 'contexto', 'papel_visual': 'detalhe'}, u[k]['text']) != 'contexto':
                faltam.append(k)
    ordem = sorted(dict.fromkeys(faltam), key=lambda k: (k not in core, list(u).index(k)))
    out, decisoes = [], []
    for k in ordem:
        if verificadas is not None and k not in verificadas:
            decisoes.append({'unidade': k, 'resultado': 'UNIDADE_NAO_VERIFICADA'}); continue
        if maximo is not None and len(out) >= maximo:
            decisoes.append({'unidade': k, 'resultado': 'LIMITE_DE_COMPLEMENTOS_POR_EXECUCAO'}); continue
        fonte = next((n for n in tri if mapped.get(n['id']) == k and n.get('necessidade') == 'registro' and not n.get('slot_de')), None)
        if fonte is None:
            fonte = AF._modelo(c, tri, k, u); fonte['id'] = AF._dyn_id(k)
            pol.setdefault('review_units', {})[fonte['id']] = k
        novo, tipo = AF.necessidade_explicativa(c, tri, fonte, reconstrucao=True)
        decisoes.append({'unidade': k, 'necessidade_origem': fonte['id'], 'resultado': tipo if novo is None else 'DERIVADA', 'tipo': tipo})
        if novo is None or tipo not in TIPOS_EXPLICAVEIS:
            continue
        out.append({'necessidade': novo, 'unidade': k, 'necessidade_origem': fonte['id'], 'origem_modelo': fonte if fonte['id'] not in {n['id'] for n in report['triagem']} else None})
    return {'schema': SCHEMA, 'publicar': False, 'credito_cobertura': False, 'necessidades': out, 'decisoes': decisoes,
            'diagnostico_planejador': {k: audit.get(k) for k in ('reason', 'missing_core_units', 'feasible_capacity_s', 'verified_capacity_s')},
            'relatorio_sha256': hashlib.sha256(json.dumps(report, sort_keys=True, ensure_ascii=False, default=str).encode()).hexdigest()}


def aplicar_derivados(report, art):
    """Merge a derived-complement artifact into an in-memory report after
    re-deriving every need from the brief (no free-form need is accepted)."""
    from . import asset_first_e405 as AF
    # E409: registered data scenes (component + anchored values) materialize
    # their obligations first, deterministically (brief unchanged on disk).
    from . import cena_dados_e409 as CD
    report = CD.aplicar(report)
    if not art:
        return report
    if art.get('schema') != SCHEMA or art.get('publicar') is not False or art.get('credito_cobertura') is not False:
        raise ValueError('E406-DERIVADOS-INVALIDOS')
    if not art.get('necessidades'):
        return report
    r = deepcopy(report); c = r['case']; tri = r['triagem']
    for item in art['necessidades']:
        n = item['necessidade']
        if n['id'] in {x['id'] for x in tri}:
            continue
        fonte = next((x for x in tri if x['id'] == item['necessidade_origem']), None)
        if fonte is None:
            modelo = item.get('origem_modelo')
            u = AF.units(c)
            k = item['unidade']
            esperado = AF._modelo(c, tri, k, u); esperado['id'] = AF._dyn_id(k)
            if not modelo or modelo != esperado:
                raise ValueError('E406-DERIVADO-ORIGEM')
            fonte = modelo
            c['editorial_asset_first'].setdefault('review_units', {})[fonte['id']] = k
        novo, tipo = AF.necessidade_explicativa(c, tri, fonte, reconstrucao=True)
        if novo != n:
            raise ValueError('E406-DERIVADO-DIVERGENTE')
        r['cobertura'].append({'necessidade_id': n['id'], 'estado': 'LACUNA_PENDENTE', 'rodadas': [], 'selecionado': None,
                               'derivada_e406': True, 'publicar': False})
    if r.get('asset_first') is not None:
        have = {o['id'] for o in r['asset_first']['options']}
        cu = c['editorial_asset_first'].get('complement_units', {})
        r['asset_first']['options'] += [{'id': x['necessidade']['id'], 'unit': cu[x['necessidade']['id']], 'page': None}
                                        for x in art['necessidades'] if x['necessidade']['id'] not in have and x['necessidade']['id'] in cu]
    return r


def ler_derivados(root):
    p = Path(root) / 'complementos-derivados-e406.json'
    return json.loads(p.read_text(encoding='utf8')) if p.is_file() else None


def derivar_para_raiz(raiz):
    """Canonical stage helper: derive explanatory complements for the current
    reviewed report (dry-run planner, local bytes only) and persist the artifact.
    Returns the artifact. Never touches revisao.json."""
    from . import ponte_cobertura_filme as PF
    raiz = Path(raiz)
    report = json.loads((raiz / 'revisao.json').read_text(encoding='utf8'))
    verificadas = None
    vf = raiz / 'verificacao-factual.json'
    if vf.is_file():
        from src.v4 import verificacao_factual_e405 as VF
        verificadas = set(VF.unidades_sustentadas(json.loads(vf.read_text(encoding='utf8'))))
    try:
        art = derivar_complementos(report, report['case'], lambda r, c: PF.preparar_cobertura(r, c, minimo_s=0), verificadas=verificadas)
    except (ValueError, KeyError, TypeError) as exc:
        art = {'schema': SCHEMA, 'publicar': False, 'credito_cobertura': False, 'necessidades': [], 'erro': type(exc).__name__ + ':' + str(exc)[:300]}
    (raiz / 'complementos-derivados-e406.json').write_text(json.dumps(art, ensure_ascii=False, indent=2, default=str), encoding='utf8')
    return art


_REGISTRADOS = set()


def lacunas_narrativas_com_complementos(case, tri, rows, root, *, minimum=60):
    """Narrative feedback for the acquisition director that also sees what is
    ALREADY verified outside footage: reviewed native clips reusable from an
    earlier run and the planner-derived obligations they serve. Lets the
    director stop as soon as a valid edit exists instead of searching blindly."""
    from . import asset_first_e405 as AF, ponte_cobertura_filme as PF
    from src.v4 import reuso_nativos_e406 as NR
    d = NR.ler(root)
    pacotes = []
    if d and d.get('itens'):
        chave = str(Path(root).resolve())
        if chave not in _REGISTRADOS:
            NR.registrar(d); _REGISTRADOS.add(chave)
        pacotes = [x['packet'] for x in d['itens']]
    rep = {'publish': False, 'case': case, 'triagem': tri, 'cobertura': rows, 'asset_first': AF.director_portfolio(case, tri, rows)}
    art = ler_derivados(root)
    if art and art.get('necessidades'):
        try:
            rep = aplicar_derivados(rep, art)
        except ValueError:
            pass   # a derivation that no longer matches the brief is ignored, never forced
    prep = lambda r, c: PF.preparar_cobertura(r, c, minimo_s=0, complementos_revisados=pacotes or None)
    return AF.lacunas_narrativas(rep['case'], rep['triagem'], rep['cobertura'], prep, minimum=minimum)


def migrar_consultas_derivadas_legadas(report, art):
    """Explicit checkpoint migration only: E407 pre-search artifacts had
    empty query lists. Rebuild only discovery metadata, then require the
    entire current canonical derivation to match. Never change any fact,
    subject, action, scope, review or media receipt."""
    if not art:
        return art, []
    try:
        aplicar_derivados(report, art)
        return art, []
    except ValueError as exc:
        if str(exc) != 'E406-DERIVADO-DIVERGENTE':
            raise
    from . import cena_dados_e409 as CD
    base=CD.aplicar(deepcopy(report))
    migrated=deepcopy(art)
    fields=('consultas_en','consultas','consultas_precisas')
    changed=[]
    for item in migrated['necessidades']:
        n=item['necessidade']
        if n.get('pesquisa') != {field:[] for field in fields}:
            continue
        source=next((x for x in base['triagem'] if x['id']==item['necessidade_origem']),None)
        if source is None:
            # The canonical validator independently verifies this model.
            source=item.get('origem_modelo')
        if not isinstance(source,dict):
            continue
        queries=source.get('pesquisa') or {}
        new={field:list(dict.fromkeys(q.strip() for q in (queries.get(field) or []) if isinstance(q,str) and 2<=len(q.strip())<=120)) for field in fields}
        if new!=n['pesquisa']:
            n['pesquisa']=new
            changed.append(n['id'])
    if not changed:
        raise ValueError('E406-DERIVADO-DIVERGENTE')
    aplicar_derivados(report,migrated)
    return migrated,changed
