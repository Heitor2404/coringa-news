"""E409 — cena explicativa de DADOS (componente determinístico) no planejador canônico.

O componente visual é do ChatGPT (``AltitudeComparisonE409.tsx``). Aqui fica o
encaixe no motor, sem duplicar a implementação:

* contrato registrado por caso (``benchmarks/e409/cenas_dados_e409.json``), sem
  alterar o brief autorizado; cada valor exibido precisa de uma âncora
  CURADA no próprio brief (mesma URL e mesma âncora já verificadas pela porta
  factual), nunca de dado inventado;
* a cena cobre unidades CONSECUTIVAS da narração. Cada unidade ganha uma
  obrigação ``lacuna_explicativa`` (reaproveita a já registrada no brief quando
  existe; senão cria ``cd-<cena>-<unidade>``) mapeada em ``complement_units``;
* as fronteiras dos beats vêm das palavras MEDIDAS da narração preservada
  (``duracoes_medidas_e407``); sem medição não há cena (nenhuma estimativa);
* cada segmento é exportado como clipe limpo (faixas reservadas pretas) e entra
  pela rota E314 existente (``animation_clip``), com prova técnica (formato,
  faixas, movimento do palco) e recibo de dados. A revisão artística por
  pixels continua obrigatória antes da voz no fluxo canônico.
"""
from __future__ import annotations

import hashlib
import json
import math
import re
import subprocess
from copy import deepcopy
from pathlib import Path

SCHEMA = 'coringa.e409.cenas_dados.v1'
REGISTRO = Path('benchmarks/e409/cenas_dados_e409.json')
ARTEFATO = 'cenas-dados-e409.json'
PREFIXO = 'dados_e409_'
ORIGEM = 'VERIFICACAO_DETERMINISTICA_E409'
COMPONENTES = {'altitude_comparison_e409': {'entrada': 'remotion/src/e409-dados-index.tsx', 'composicao': 'DadosAltitudeE409', 'beats': 5}}
LACUNA = 'Relação quantitativa sem registro filmável; esquema de dados proporcional com valores ancorados nas fontes do brief.'


def _sha(p):
    with open(p, 'rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def _canon(x):
    return json.dumps(x, sort_keys=True, ensure_ascii=False, separators=(',', ':'))


def cenas(case, registro=None):
    """Scenes registered for this case (data, not code). Missing file = none."""
    p = Path(registro or REGISTRO)
    if not p.is_file():
        return []
    d = json.loads(p.read_text(encoding='utf8'))
    if d.get('schema') != SCHEMA or d.get('publicar') is not False:
        raise ValueError('E409-CENAS-REGISTRO')
    return [deepcopy(s) for s in (d.get('casos') or {}).get(case.get('id'), [])]


def ancoras_curadas(case):
    out = set()
    for f in case.get('fatos') or []:
        for fo in (f.get('curadoria_documental') or {}).get('fontes') or []:
            for a in fo.get('ancoras') or []:
                out.add((fo.get('url'), a))
    return out


def validar(case, cena):
    """Structural + factual-provenance check (no network)."""
    from . import asset_first_e405 as AF
    if not isinstance(cena, dict) or cena.get('componente') not in COMPONENTES or not re.fullmatch(r'[a-z0-9_]{3,40}', str(cena.get('id') or '')):
        raise ValueError('E409-CENA-FORMATO')
    u = AF.units(case);order = list(u)
    uni = cena.get('unidades')
    if (not isinstance(uni, list) or len(uni) != COMPONENTES[cena['componente']]['beats'] or any(k not in u for k in uni)
            or [order.index(k) for k in uni] != list(range(order.index(uni[0]), order.index(uni[0]) + len(uni)))):
        raise ValueError('E409-CENA-UNIDADES-NAO-CONSECUTIVAS')
    curadas = ancoras_curadas(case)
    vals = cena.get('valores') or []
    if not vals or any((v.get('fonte'), v.get('ancora')) not in curadas for v in vals):
        raise ValueError('E409-CENA-VALOR-SEM-ANCORA-CURADA')
    d = cena.get('dados') or {}
    if d.get('publish') is not False or sorted(set(d.get('sources') or [])) != sorted({v['fonte'] for v in vals if v.get('exibido')}):
        raise ValueError('E409-CENA-FONTES')
    return u


def _necessidade(cena, k, u):
    return {'id': 'cd-' + cena['id'].replace('_', '-') + '-' + re.sub(r'[^a-z0-9]+', '-', k.lower()).strip('-'),
            'necessidade': 'lacuna_explicativa', 'fatos': [u[k]['fact']], 'sujeito': cena.get('sujeito') or 'Esquema de dados',
            'mostrar': 'Esquema de dados proporcional (valores ancorados): ' + u[k]['text'], 'evidencia_visual': 'contexto',
            'papel_visual': 'comparacao', 'preferencia_midia': 'adequada_ao_fato', 'lacuna': LACUNA, 'tipo_lacuna': 'comparacao',
            'exigir_evidencia_direta': True, 'pesquisa': {'consultas_en': [], 'consultas': [], 'consultas_precisas': []},
            'cena_dados_e409': {'cena': cena['id'], 'unidade': k, 'publicar': False}}


def aplicar(report, registro=None):
    """Materialize, in memory, the obligations of every registered scene.
    Deterministic and idempotent; the brief and the reviewed report on disk
    stay byte-identical. Existing complement needs of a unit are reused."""
    case = report.get('case') or {}
    sc = cenas(case, registro)
    if not sc or not case.get('editorial_asset_first'):
        return report
    from . import asset_first_e405 as AF
    r = deepcopy(report);c = r['case'];tri = r['triagem'];pol = c['editorial_asset_first']
    rows = {x['necessidade_id']: x for x in r['cobertura']}
    for cena in sc:
        u = validar(c, cena)
        vinc = {}
        for k in cena['unidades']:
            existente = next((i for i, v in pol.get('complement_units', {}).items() if v == k and i in AF.tri_by(tri)
                              and AF.tri_by(tri)[i].get('necessidade') == 'lacuna_explicativa'), None)
            if existente:
                vinc[k] = existente;continue
            n = _necessidade(cena, k, u)
            vinc[k] = n['id']
            if n['id'] in AF.tri_by(tri):
                continue
            pol.setdefault('complement_units', {})[n['id']] = k
            AF._anexar(c, tri, [n])
            if n['id'] not in rows:
                row = {'necessidade_id': n['id'], 'fatos': n['fatos'], 'estado': 'LACUNA_PENDENTE', 'rodadas': [], 'selecionado': None,
                       'cena_dados_e409': True, 'publicar': False, 'pronto_para_render': False}
                r['cobertura'].append(row);rows[n['id']] = row
        cena['necessidades'] = vinc
        cena['_textos'] = {k: u[k]['text'] for k in cena['unidades']}
        cena['_fontes'] = {k: u[k]['source'] for k in cena['unidades']}
        cena['_fatos'] = [f for f in c['fatos'] if f['id'] in {u[k]['fact'] for k in cena['unidades']}]
        cena['_schema'] = pol['schema']
        # Mark every bound obligation (also a reused brief need) so the
        # planner treats the exact-timed segment as the claim's only picture.
        by = AF.tri_by(tri)
        for k, i in vinc.items():
            by[i]['cena_dados_e409'] = {'cena': cena['id'], 'unidade': k, 'publicar': False}
        if r.get('asset_first') is not None:
            have = {o['id'] for o in r['asset_first']['options']}
            r['asset_first']['options'] += [{'id': i, 'unit': k, 'page': None} for k, i in vinc.items() if i not in have]
    r['cenas_dados_e409'] = sc
    return r


def fronteiras(cena, case):
    """Beat boundaries (frames) from the MEASURED narration; None without it."""
    from . import asset_first_e405 as AF, duracoes_medidas_e407 as DM
    u = AF.units(case)
    segs = [DM.segundos([u[k]['text']]) for k in cena['unidades']]
    if any(s is None for s in segs):
        return None
    out = [0]
    for s in segs:
        out.append(out[-1] + round(s * 30))
    return out


def dados_render(cena, frames):
    d = deepcopy(cena['dados']);d['frames'] = frames
    return d


def renderizar(cena, frames, dest, *, motor='motor4', render=None):
    """One clean clip per beat; returns [(unit, path, frames)]."""
    comp = COMPONENTES[cena['componente']]
    dest = Path(dest);dest.mkdir(parents=True, exist_ok=True)
    data = dados_render(cena, frames)
    # Cache must follow the actual renderer as well as the timing props.
    # Otherwise a visual correction silently reuses the previous static clip.
    renderer_sha = hashlib.sha256(''.join(_sha(Path(motor)/p) for p in (
        comp['entrada'], 'remotion/src/formatos/AltitudeComparisonE409.tsx',
        'remotion/src/formatos/chartPresentationE405.ts')).encode()).hexdigest()
    out = []
    for j, k in enumerate(cena['unidades']):
        a, b = frames[j], frames[j + 1]
        pj = dest / f'props-{j}.json';video = dest / f'segmento-{j}.mp4'
        pj.write_text(_canon({'data': data, 'offset': a, 'frames': b - a, 'source': data['sources'][0]}), encoding='utf8')
        cached = json.loads((dest / f'props-{j}.ok').read_text() if (dest / f'props-{j}.ok').is_file() else '{}')
        if not video.is_file() or cached.get('props') != _sha(pj) or cached.get('renderer') != renderer_sha or cached.get('video') != _sha(video):
            cmd = ['npx', '--no-install', 'remotion', 'render', comp['entrada'], comp['composicao'], str(video.resolve()), '--props=' + str(pj.resolve()),
                   '--codec=h264', '--crf=20', '--concurrency=1', '--log=error']
            (render or (lambda c: subprocess.run(c, cwd=motor, check=True, timeout=600)))(cmd)
            (dest / f'props-{j}.ok').write_text(json.dumps({'props': _sha(pj), 'video': _sha(video), 'renderer': renderer_sha}))
        out.append((k, video, b - a))
    return out


def recibo_dados(cena, frames):
    return {'schema': SCHEMA, 'publicar': False, 'cena': cena['id'], 'componente': cena['componente'],
            'valores': cena['valores'], 'dados_sha256': hashlib.sha256(_canon(dados_render(cena, frames)).encode()).hexdigest(),
            'fronteiras_quadros': frames, 'origem_tempos': 'PALAVRAS_MEDIDAS'}


def registrar(n, unit, video, frames, recibo, *, run, tecnica):
    """Policy entry + E314 packet for one verified segment (run-local)."""
    digest = _sha(video)
    if tecnica.get('sha256') not in (None, digest):
        raise ValueError('E409-CENA-BYTES')
    key = PREFIXO + digest[:24]
    entry = {'status': 'CANDIDATO', 'reference_sha256': digest, 'reference_run': int(run), 'frames': frames, 'fps': 30,
             'dimensions': [1080, 1920], 'clean_layout': 'E402_EXPANDED_TAIWAN_PRIVATE', 'source': unit['source'],
             'credit': 'Esquema de dados próprio · ' + unit['source'], 'allowed_actions': [n['mostrar']], 'routing_actions': [n['mostrar']]}
    verif = {**recibo, 'unidade_texto': unit['text'], 'tecnica': {k: tecnica.get(k) for k in ('quadros', 'fps', 'largura', 'altura', 'movimento_palco', 'bloqueio_tecnico')}}
    packet = {'publicar': False, 'direitos_aprovados': False, 'origem': ORIGEM, 'necessidade_id': n['id'], 'fatos': n['fatos'],
              'acao': n['mostrar'], 'lacuna': n['lacuna'], 'midia_adequada': False, 'motivo_lacuna': 'IMPOSSIVEL_FILMAR',
              'revisao_id': hashlib.sha256(_canon(verif).encode()).hexdigest(), 'verificacao_dados': verif,
              'justificativa': 'Esquema de dados proporcional com valores ancorados no brief; revisão artística por pixels pendente.',
              'renderer': key, 'sha256': digest, 'referencia': unit['source'], 'local_source': str(video)}
    return key, entry, packet


def verificacao_valida(packet):
    """Deterministic receipt check used by E314 for this origin only."""
    import os
    v = packet.get('verificacao_dados') or {}
    if (v.get('tecnica') or {}).get('bloqueio_tecnico') and os.getenv('CORINGA_E409_LAB_CONDICIONAL') != '1':
        return False
    return (str(packet.get('renderer', '')).startswith(PREFIXO) and v.get('schema') == SCHEMA and v.get('publicar') is False
            and v.get('origem_tempos') == 'PALAVRAS_MEDIDAS' and isinstance(v.get('valores'), list) and v['valores']
            and hashlib.sha256(_canon(v).encode()).hexdigest() == packet.get('revisao_id'))


def produzir(root, *, run=0, motor='motor4', render=None, tecnica=None, condicional=False):
    """Canonical stage: render + verify + write ``cenas-dados-e409.json``.
    Returns the artifact; NEVER credits coverage by itself."""
    root = Path(root)
    report = aplicar(json.loads((root / 'revisao.json').read_text(encoding='utf8')))
    out = {'schema': SCHEMA, 'publicar': False, 'credito_cobertura': False, 'itens': [], 'cenas': []}
    if not report.get('cenas_dados_e409'):
        out['motivo'] = 'SEM_CENA_REGISTRADA'
    from . import asset_first_e405 as AF
    case = report['case'];u = AF.units(case);tri = AF.tri_by(report['triagem'])
    if tecnica is None:
        from scripts.complemento_autonomo_e405 import technical as tecnica
    for cena in report.get('cenas_dados_e409') or []:
        frames = fronteiras(cena, case)
        if frames is None:
            out['cenas'].append({'id': cena['id'], 'estado': 'SEM_PALAVRAS_MEDIDAS'});continue
        try:
            dados = dados_render(cena, frames)
            recibo = recibo_dados(cena, frames)
            segs = renderizar(cena, frames, root / 'cenas-dados' / cena['id'], motor=motor, render=render)
            bloqueios = []
            for k, video, nf in segs:
                try:
                    q = tecnica(video, nf)
                except ValueError as exc:
                    # The native technical gate is NOT relaxed: the segment is
                    # recorded as blocked. Only an explicit LAB run may carry it
                    # to a conditional planner verdict (never to production).
                    bloqueios.append({'unidade': k, 'erro': str(exc)[:200]})
                    if not condicional:
                        continue
                    q = {'bloqueio_tecnico': str(exc)[:200]}
                key, entry, packet = registrar(tri[cena['necessidades'][k]], u[k], video, nf, recibo, run=run, tecnica=q)
                out['itens'].append({'unidade': k, 'entry': entry, 'packet': packet})
            out['cenas'].append({'id': cena['id'], 'estado': 'SEGMENTOS_COM_BLOQUEIO' if bloqueios else 'SEGMENTOS_VERIFICADOS', 'bloqueios': bloqueios, 'fronteiras': frames, 'dados_sha256': recibo['dados_sha256'],
                                 'necessidades': cena['necessidades'], 'segundos': round(frames[-1] / 30, 3)})
        except (ValueError, OSError, subprocess.SubprocessError, KeyError) as exc:
            out['cenas'].append({'id': cena['id'], 'estado': 'BLOQUEADA', 'erro': type(exc).__name__ + ':' + str(exc)[:240]})
    (root / ARTEFATO).write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding='utf8')
    return out


def pacotes(root, candidatos):
    """Register verified segments (run-local policy) and offer their packets
    to E314 next to any other reviewed complement. Byte-checked again."""
    p = Path(root) / ARTEFATO
    if not p.is_file():
        return candidatos
    d = json.loads(p.read_text(encoding='utf8'))
    if d.get('schema') != SCHEMA or d.get('publicar') is not False or d.get('credito_cobertura') is not False:
        raise ValueError('E409-CENAS-ARTEFATO')
    from . import politica_animacao as PA
    out = list(candidatos or [])
    for x in d.get('itens') or []:
        pk, en = x['packet'], x['entry']
        if not Path(pk['local_source']).is_file() or _sha(pk['local_source']) != pk['sha256'] or en.get('reference_sha256') != pk['sha256'] or not verificacao_valida(pk):
            raise ValueError('E409-CENAS-BYTES-OU-RECIBO')
        PA.POLICY['external_candidates'][pk['renderer']] = en
        out.append(pk)
    return out


# ───────── elastic segments: rendered AFTER the joint sync, exact frames ─────────
RAIZ = {'raiz': None}
FOLGA_QUADROS = 36          # the same J/L limit the post-voice solver uses
MIN_QUADROS = 24            # component contract: a beat lasts >= 0.8 s


def opcao(n, report):
    """Planner option for a bound obligation: elastic [min, cap] around the
    measured sentence (never below the component minimum). None if unbound."""
    tag = n.get('cena_dados_e409')
    if not tag:
        return None
    cena = next((c for c in report.get('cenas_dados_e409') or [] if c['id'] == tag['cena']), None)
    if cena is None:
        return None
    from . import asset_first_e405 as AF, duracoes_medidas_e407 as DM
    u = AF.units(report['case'])
    s = DM.segundos([u[tag['unidade']]['text']]) if tag['unidade'] in u else None
    if s is None:
        return None
    q = round(s * 30)
    return {'need': n, 'kind': 'animation_clip', 'cap': (q + FOLGA_QUADROS) / 30, 'min': max(MIN_QUADROS, q - FOLGA_QUADROS) / 30,
            'cena_dados': {'cena': cena, 'unidade': tag['unidade'], 'quadros_medidos': q}}


def renderizar_plano(shots, pendentes, *, tecnica=None, render=None, run=0):
    """``pendentes``: [(shot_index, chosen_entry, count)] in film order. One
    timeline per scene from the ACTUAL cut lengths; every segment rendered,
    technically checked, registered and bound like any E314 clip."""
    import os
    from . import complemento_integral_e314 as E, politica_animacao as PA, asset_first_e405 as AF
    root = Path(RAIZ['raiz'] or 'stage_documental/e254')
    if root.is_absolute():
        root = root.resolve().relative_to(Path.cwd().resolve())   # E314 requires a relative stage path
    if tecnica is None:
        from scripts.complemento_autonomo_e405 import technical as tecnica
    by = {}
    for j, x, count in pendentes:
        by.setdefault(x['cena_dados']['cena']['id'], []).append((j, x, count))
    for sid, segs in by.items():
        cena = segs[0][1]['cena_dados']['cena']
        if [x['cena_dados']['unidade'] for _, x, _ in segs] != cena['unidades']:
            raise ValueError('E409-CENA-INCOMPLETA-OU-FORA-DE-ORDEM ' + sid)
        frames = [0]
        for _, _, c in segs:
            frames.append(frames[-1] + c)
        recibo = recibo_dados(cena, frames)
        videos = renderizar(cena, frames, root / 'cenas-dados' / sid / ('quadros-' + '-'.join(map(str, frames))), render=render)
        u = AF.units(case_de(cena))
        for (j, x, count), (k, video, nf) in zip(segs, videos):
            n = x['need']
            try:
                q = tecnica(video, nf)
            except ValueError as exc:
                if os.getenv('CORINGA_E409_LAB_CONDICIONAL') != '1':
                    raise
                q = {'bloqueio_tecnico': str(exc)[:200]}
            unit = {'text': cena['_textos'][k], 'source': cena['_fontes'][k]}
            key, entry, packet = registrar(n, unit, Path(video), nf, recibo, run=run, tecnica=q)
            PA.POLICY['external_candidates'][key] = entry
            # run-local policy file read by the compositor (same pattern as
            # reuso_nativos_e406.registrar); never committed.
            pol = PA.ROOT / 'motor4/remotion/src/formatos/animation-policy.json'
            base = json.loads(pol.read_text(encoding='utf8'))
            if base['external_candidates'].get(key) != entry:
                base['external_candidates'][key] = entry
                pol.write_text(json.dumps(base, ensure_ascii=False, indent=2) + '\n', encoding='utf8')
            proof = E.B.verificar(key, E.source_path(packet['local_source']))
            proof.update(acao=n['mostrar'], lacuna=n['lacuna'], motivo_lacuna=packet['motivo_lacuna'], midia_adequada=False)
            sh = shots[j]
            sh.update({'type': 'animation_clip', 'asset': 'animation_e213/' + proof['sha256'] + '.mp4', 'animation_proof': proof,
                       'animation_local_source': packet['local_source'], 'animation_review': packet, 'evidence': 'explainer',
                       'source': entry['source'], 'source_display': entry['credit'], 'lead': 'Esquema de dados',
                       'cena_dados_e409': {'cena': sid, 'unidade': k, 'fronteiras': frames, 'publicar': False}})
            if round((sh['end'] - sh['start']) * 30) != nf:
                raise ValueError('E409-CENA-QUADROS')
            E.validar(sh)
    return shots


def case_de(cena):
    return {'fatos': cena['_fatos'], 'editorial_asset_first': {'schema': cena['_schema'], 'core_units': [cena['unidades'][0]], 'motion_units': [], 'subject_queries': ['x x']}}
