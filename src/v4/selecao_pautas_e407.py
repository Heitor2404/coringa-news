"""E407 — commercial topic selection BEFORE acquisition (light stage, same engine).

Contract: docs/arquitetura/E407_PRIORIZACAO_COMERCIAL_PAUTAS.md (ChatGPT
direction). Audience discovery (public videos and allowed metrics) is kept
separate from visual acquisition (sources authorized for use): a viral video
is never a licence. This stage runs before any long search, download, voice or
render, reuses the E407 universal discovery (cached, metadata only) and
records, per proposal, evidence levels - never invented numeric scores:

- demanda: forte | parcial | ausente | desconhecida, from external, verifiable
  audience samples (platform, format, duration, dates, counts as observed).
  Accumulated views are NOT velocity; subscribers are NOT the channel median;
  missing data is unknown, not zero; one success is opportunity, not forecast.
- gancho: declared question/promise strength (curiosity without falsehood).
- visual: maps the engine itself can build (ATLAS, with a geographic anchor)
  + usable leads found (open licence pending individual receipt) + kinds.
  Leads and thumbnails are triage, never proven coverage.
- fontes: verifiable factual sources declared (distinct domains).
- portas (not compensable): veracidade (no absolute false premise),
  direitos (some authorized-use route exists: own maps or usable leads).

Order: gates first; then demanda, gancho, visual, fontes, esforço. The best
commercial topic is not sacrificed just for having fewer leads.
"""
from __future__ import annotations

import json
from datetime import date
from pathlib import Path
from urllib.parse import urlsplit

SCHEMA = 'coringa.e407.selecao_pautas.v1'
NIVEL = {'forte': 3, 'parcial': 2, 'ausente': 1, 'desconhecida': 0}


def demanda(sinais):
    """Evidence level from observed public samples (not a forecast)."""
    s = [x for x in sinais or [] if isinstance(x, dict)]
    if not s:
        return 'desconhecida', 'sem amostras de audiência'
    curtos = [x for x in s if x.get('formato') in ('short', 'reel', 'tiktok', 'vertical') and isinstance(x.get('views'), int)]
    fortes = [x for x in curtos if x['views'] >= 1_000_000]
    if len(fortes) >= 2 or (fortes and any(x.get('mediana_canal') for x in fortes)):
        return 'forte', f'{len(fortes)} vertical(is) >= 1M views observadas; cuidado com viés de sobrevivência'
    if fortes:
        return 'parcial', '1 vertical >= 1M views observada sem mediana do canal'
    if any(isinstance(x.get('views'), int) and x['views'] >= 1_000_000 for x in s):
        return 'parcial', 'demanda temática fora do formato vertical'
    return 'ausente', 'amostras observadas abaixo de 1M views'


def visual(prop, resumo):
    """Own maps + usable leads; kinds help to plan, never coverage credit."""
    atlas = bool((prop.get('atlas') or {}).get('lonlat') or (prop.get('atlas') or {}).get('roi'))
    lic = (resumo or {}).get('licencas') or {}
    usaveis = lic.get('aberta_pendente_recibo', 0)
    kinds = (resumo or {}).get('kinds') or {}
    movimento = kinds.get('video', 0) + kinds.get('animation', 0)
    if atlas and usaveis >= 20 and movimento >= 5:
        nivel = 'forte'
    elif (atlas and usaveis >= 5) or (usaveis >= 20 and movimento >= 5):
        nivel = 'parcial'
    elif atlas or usaveis:
        nivel = 'ausente'
    else:
        nivel = 'desconhecida'
    return nivel, {'atlas_proprio': atlas, 'leads_uteis_pendentes_recibo': usaveis, 'leads_movimento': movimento,
                   'referencias_restritas': lic.get('restrita_referencia', 0), 'tipos': kinds}


def fontes(prop):
    doms = {urlsplit(u).hostname for u in prop.get('fontes_factuais') or [] if isinstance(u, str) and u.startswith('https://')}
    doms.discard(None)
    return ('forte' if len(doms) >= 3 else 'parcial' if len(doms) == 2 else 'ausente' if len(doms) == 1 else 'desconhecida'), sorted(doms)


# E409 (lição do Tibete, 21 produções/revisões): o acervo agregado (118 leads)
# escondia que o MECANISMO central (despressurização -> descida -> terreno)
# não tinha nenhuma imagem real nem cena explicativa pronta. A pauta só é
# pré-qualificada quando CADA beat central declara uma rota visual concreta.
ROTAS_REAIS = ('video_real', 'satelite_movimento', 'foto_real', 'atlas')
ROTAS = ROTAS_REAIS + ('nativo_dados', 'sem_rota')
BEATS_CENTRAIS = ('gancho', 'mecanismo', 'consequencia', 'revelacao')


def beats(prop, leads_por_beat=None, verticais_por_beat=None):
    """Visual route per narrative beat (declared plan + per-beat triage leads).
    Returns (nivel, detalhe, portas). Leads never become coverage credit.
    E409: a real-media beat whose leads are KNOWN to be letterbox-only
    (no source able to fill >= 45% of the 9:16 frame) counts as without lead."""
    rows = [b for b in prop.get('beats') or [] if isinstance(b, dict)]
    if not rows:
        return 'desconhecida', {'beats': 0}, []
    leads_por_beat = leads_por_beat or {}
    verticais_por_beat = verticais_por_beat or {}
    det, portas, so_nativo, sem_lead = [], [], [], []
    for b in rows:
        rotas = [r for r in (b.get('rotas') or []) if r in ROTAS] or ['sem_rota']
        central = b.get('papel') in BEATS_CENTRAIS
        reais = [r for r in rotas if r in ROTAS_REAIS]
        n = leads_por_beat.get(b.get('id'))
        nv = verticais_por_beat.get(b.get('id'))
        if n and nv == 0:
            n = 0  # every lead known to be letterbox-only
        if central and rotas == ['sem_rota']:
            portas.append(f"COBERTURA_POR_BEAT: beat central {b.get('id')} sem rota visual")
        if central and not reais and 'nativo_dados' in rotas:
            so_nativo.append(b.get('id'))
        if reais and reais != ['atlas'] and n == 0:
            sem_lead.append(b.get('id'))
        det.append({'id': b.get('id'), 'papel': b.get('papel'), 'rotas': rotas, 'leads_triagem': leads_por_beat.get(b.get('id')),
                    'leads_verticais': nv})
    centrais = [b for b in rows if b.get('papel') in BEATS_CENTRAIS]
    if portas:
        nivel = 'ausente'
    elif not so_nativo and not sem_lead:
        nivel = 'forte'
    elif len(so_nativo) <= 1 and len(sem_lead) <= 1:
        nivel = 'parcial'
    else:
        nivel = 'ausente'
    return nivel, {'beats': len(rows), 'centrais': len(centrais), 'centrais_so_animacao': so_nativo,
                   'beats_reais_sem_lead': sem_lead, 'detalhe': det}, portas


def avaliar(prop, resumo, leads_por_beat=None, verticais_por_beat=None):
    d, dm = demanda(prop.get('sinais_audiencia'))
    bn, bd, bportas = beats(prop, leads_por_beat, verticais_por_beat)
    v, vd = visual(prop, resumo)
    f, fd = fontes(prop)
    g = prop.get('gancho') if prop.get('gancho') in NIVEL else 'desconhecida'
    portas = []
    if prop.get('premissa_absoluta_falsa') is True:
        portas.append('VERACIDADE: premissa absoluta falsa; reformular a promessa')
    if not vd['atlas_proprio'] and not vd['leads_uteis_pendentes_recibo']:
        portas.append('DIREITOS: nenhuma rota de uso autorizado encontrada')
    portas.extend(bportas)
    if f == 'desconhecida':
        # gate = no verifiable source at all; a single authoritative institution
        # (BAS, ABS, DOE) passes the gate and stays 'ausente' in independence.
        portas.append('FONTES: nenhuma fonte factual verificável')
    return {'id': prop['id'], 'titulo': prop.get('titulo'), 'pergunta': prop.get('pergunta'), 'promessa': prop.get('promessa'),
            'demanda': d, 'demanda_motivo': dm, 'gancho': g, 'visual': v, 'visual_detalhe': vd, 'fontes': f, 'fontes_dominios': fd,
            'beats': bn, 'beats_detalhe': bd,
            'esforco': prop.get('esforco') if prop.get('esforco') in ('baixo', 'medio', 'alto') else 'desconhecido',
            'portas_reprovadas': portas, 'apto_preflight': not portas, 'papel': prop.get('papel', 'comercial'),
            'publicar': False, 'cobertura_comprovada': False}


def ordenar(rows):
    esf = {'baixo': 2, 'medio': 1, 'alto': 0, 'desconhecido': 0}
    # E409: per-beat visual readiness outranks aggregate lead counts; a proposal
    # without the beat plan keeps its previous order ('desconhecida').
    interesse = {'forte': 3, 'parcial': 2, 'baixo': 1, 'desconhecida': 0}
    return sorted(rows, key=lambda r: (r['apto_preflight'], r['papel'] == 'comercial', NIVEL[r['demanda']], interesse[r.get('interesse', 'desconhecida')], NIVEL[r['gancho']],
                                       NIVEL[r.get('beats', 'desconhecida')], NIVEL[r['visual']], NIVEL[r['fontes']], esf[r['esforco']]), reverse=True)


def selecionar(propostas, transporte, cache_dir, *, descobrir=None):
    """Light pre-acquisition stage: one cached universal portfolio per proposal."""
    from src.v4 import descoberta_universal_rotas_e407 as DU
    descobrir = descobrir or DU.descobrir
    cache_dir = Path(cache_dir); cache_dir.mkdir(parents=True, exist_ok=True)
    rows = []
    for p in propostas:
        assunto = p.get('assunto_en') or p.get('titulo')
        try:
            _, resumo = descobrir(assunto, transporte, cache_dir / ('portfolio-' + p['id'] + '.json'))
        except Exception as exc:  # a failed discovery is unknown visual evidence, not zero
            resumo = {'erro': type(exc).__name__ + ':' + str(exc)[:120]}
        # E409: per-beat triage (metadata only, cached) for beats that declare
        # a real-media route and their own English query.
        lpb, lpv, cand = {}, {}, {}
        for b in p.get('beats') or []:
            q = b.get('consulta_en') if isinstance(b, dict) else None
            if not q or not set(b.get('rotas') or []) & set(ROTAS_REAIS) - {'atlas'}:
                continue
            try:
                _, rb = descobrir(q, transporte, cache_dir / ('portfolio-' + p['id'] + '-' + str(b.get('id')) + '.json'))
                # Catalogue hits often lack a licence hint until the receipt
                # (run 49383722261: "Mount Everest from a plane" counted 0 though
                # it is on Commons). Triage = every lead not restricted.
                lic = (rb or {}).get('licencas') or {}
                lpb[b.get('id')] = sum(v for k, v in lic.items() if k != 'restrita_referencia' and isinstance(v, int))
                # E409 (Claude): how many of them can FILL the 9:16 frame
                # (Tibet: 118 leads, 11 sentences left with letterbox only).
                vc = ((rb or {}).get('vertical') or {}).get('contagem') or {}
                if vc and set(vc) != {'desconhecida'}:
                    lpv[b.get('id')] = vc.get('capaz', 0) + vc.get('parcial', 0)
                cand[b.get('id')] = ((rb or {}).get('vertical') or {}).get('candidatos') or []
            except Exception:
                lpb[b.get('id')] = None  # unknown, never zero
        r = avaliar(p, resumo, lpb, lpv)
        r['candidatos_verticais_por_beat'] = cand
        # E409 (Claude): verifiable public-interest signal (Wikipedia pageviews,
        # no key, no cost). Separate from Shorts demand; tie-breaker only.
        if p.get('artigos_wikipedia'):
            from src.v4 import interesse_wikipedia_e409 as IW
            try:
                r['interesse_detalhe'] = IW.coletar(p['artigos_wikipedia'], lambda u: json.loads(transporte.get(u, {'wikimedia.org'}, 2_000_000)))
            except Exception as exc:
                r['interesse_detalhe'] = {'interesse': 'desconhecida', 'erro': type(exc).__name__}
            r['interesse'] = r['interesse_detalhe']['interesse']
        r['descoberta'] = {k: resumo.get(k) for k in ('leads', 'kinds', 'licencas', 'provedores', 'consultas', 'consultas_cache', 'erro') if k in resumo}
        rows.append(r)
    fila = ordenar(rows)
    return {'schema': SCHEMA, 'publicar': False, 'data': date.today().isoformat(), 'fila': fila,
            'escolhida': next((r['id'] for r in fila if r['apto_preflight'] and r['papel'] == 'comercial'), None),
            'nota': 'níveis de evidência, não notas; vídeo viral não é licença; leads não são cobertura'}
