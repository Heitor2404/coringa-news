"""E406: replay the editorial planning of a finished private run, read-only.

Restores EVERY persisted object of the run (reviews, originals, verified
facts, ATLAS and native deliveries) by exact tag, re-registers only native
clips whose private proof passed the pixel review, then runs the canonical
planner and the pre-voice preflight. No provider search, no vision, no TTS,
no render, no vault write, no Telegram. Prints a sanitized planning table
(ids, capacities, kinds, short hashes, conflicts) so the planning can be
reproduced offline exactly.

    python -m scripts.replay_planejamento_e406 <pedido-replay.json>
"""
import shutil
import json
import os
import subprocess
import sys
from pathlib import Path

from scripts.qa_recuperar_cofre_e405 import LeituraExata, TransporteHistorico, C
from scripts.portao_validacao_privada_e405 import ROOT, STRUCT_BRANCH, struct_cases
from scripts.retomar_lancamento_e406 import localizar_por_tag, coletar_nativos, _slug
from src.v4.checkpoint_incremental_e405 import ObjetosPersistentes

SCHEMA = 'coringa.e406.replay.v1'


def validar(doc):
    if (not isinstance(doc, dict) or set(doc) != {'schema', 'id', 'case', 'run_id', 'commit', 'publish'} or doc['schema'] != SCHEMA
            or doc['publish'] is not False or doc['case'] not in struct_cases()
            or type(doc['run_id']) is not int or not isinstance(doc['commit'], str) or len(doc['commit']) != 12):
        raise ValueError('E406-REPLAY-PEDIDO')
    return doc


def restaurar(client, doc):
    case = doc['case']
    tag = f"review-objetos-e405-rota-{_slug(case)}-{doc['run_id']}-{doc['commit']}"
    rel = localizar_por_tag(client, tag, paginas=10)
    t = TransporteHistorico(client, rel, tag)
    stage = (ROOT / 'stage_documental/e254').resolve()
    public = ROOT / 'motor4/remotion/public'
    limites = [stage, ROOT / 'stage_atlas/e405-integral' / case, *[public / d for d in ('film_editorial', 'e202', 'animation_e213')]]
    # E407: maps of ANOTHER run left in the shared ATLAS folder were kept by
    # preservar_existentes and silently failed their expected SHA (stale
    # cache). The run's own maps always replace them.
    shutil.rmtree(ROOT / 'stage_atlas/e405-integral' / case, ignore_errors=True)
    obj = ObjetosPersistentes(t, raiz=ROOT.resolve(), limites=limites, bases_referencias=[public])
    obj.restaurar(ROOT.resolve(), preservar_existentes=True)
    if obj.invalidos:
        raise ValueError('E406-REPLAY-MANIFESTO:' + json.dumps(list(obj.invalidos)[:8], default=str))
    return stage, len(obj.mapa)


def tabela(stage):
    """Sanitized option table of the full (expanded) portfolio."""
    from src.v4.formatos import narrativa_evidencia_e406 as NE, ponte_cobertura_filme as P
    from src.v4 import verificacao_factual_e405 as VF
    report = NE.aplicar_derivados(json.loads((stage / 'revisao.json').read_text()), NE.ler_derivados(stage))
    report, case, _ = VF.restringir_relatorio(report, json.loads((stage / 'verificacao-factual.json').read_text()))
    report, case, slots = NE.expandir_slots(report, case)
    ent = json.loads((stage / 'entregas_verificadas.json').read_text())
    aud = {}
    chosen, gate = P.preparar_cobertura(report, case, atlas=ent.get('atlas'), progressao=ent.get('progressao'), animacoes=ent.get('animacoes'),
                                        complementos_revisados=ent.get('complementos_revisados'), minimo_s=0, auditoria=aud)
    from src.v4.formatos import asset_first_e405 as AF
    u = AF.units(case)
    mapped = {**case['editorial_asset_first'].get('review_units', {}), **case['editorial_asset_first'].get('complement_units', {})}
    tri = {n['id']: n for n in report['triagem']}
    needs = {i: {'unit': mapped.get(aud['base'].get(i, i)) or mapped.get(i), 'kind_need': n['necessidade'], 'evidencia': n.get('evidencia_visual'),
                 'papel': n.get('papel_visual'), 'reconstrucao': bool(n.get('reconstrucao_explicativa')), 'slot_de': n.get('slot_de'),
                 'estado': next((r['estado'] for r in report['cobertura'] if r['necessidade_id'] == i), None)} for i, n in tri.items()}
    return {'schema': 'coringa.e406.tabela_planejamento.v1', 'publicar': False, 'unidades': {k: {'fato': v['fact'], 'palavras': len(v['text'].split())} for k, v in u.items()},
            'core': case['editorial_asset_first']['core_units'], 'motion': case['editorial_asset_first']['motion_units'],
            'dependencias': AF.dependencias(case, u), 'anaforicas': sorted(AF.anaforicas(case, u)), 'ordem_fatos': [f['id'] for f in case['fatos']],
            'necessidades': needs, 'opcoes': aud['opcoes'], 'conflitos': aud['conflitos'], 'nativos': aud['nativos'],
            'rejeicoes': aud['rejeicoes'], 'slots': slots.get('slots'), 'lacunas_opcionais': gate.get('lacunas_opcionais'),
            'capacidade_total_s': gate.get('capacidade_s')}


def auditoria_nativos(client, doc):
    """Sanitized status of every native attempt of the run (PASS or the
    blocking category and short reason), from the private archives."""
    import re, tempfile
    pat = re.compile(r'review-e405-native-' + re.escape(_slug(doc['case'])) + r'-(.+)-' + str(doc['run_id']) + r'-(\d+)')
    out = []
    for page in range(1, 11):
        rows = client.get(f'/repos/{C.REPO}/releases?per_page=100&page={page}')
        if not isinstance(rows, list):
            break
        for r in rows:
            m = pat.fullmatch(str(r.get('tag_name') or ''))
            if not m or r.get('draft') is not True:
                continue
            t = TransporteHistorico(client, r, r['tag_name'])
            nome = 'proof.json' if 'proof.json' in t.assets else 'blocked.json' if 'blocked.json' in t.assets else None
            if nome is None:
                out.append({'need': m.group(1), 'estado': 'SEM_REGISTRO'}); continue
            with tempfile.TemporaryDirectory() as d:
                x = json.loads(t.baixar(nome, Path(d) / nome).read_text())
            if nome == 'proof.json':
                out.append({'need': m.group(1), 'estado': 'PASS'})
            else:
                props = {}
                for nome_p in sorted(a for a in t.assets if a.startswith('proposta-resposta-')):
                    with tempfile.TemporaryDirectory() as d2:
                        props[nome_p] = json.loads(t.baixar(nome_p, Path(d2) / nome_p).read_text()).get('response')
                out.append({'need': m.group(1), 'estado': 'BLOQUEADO', 'categoria': x.get('categoria'), 'tipo': x.get('tipo_lacuna'),
                            'motivo': str(x.get('reason') or '')[:400], 'propostas': props})
        if len(rows) < 100:
            break
    return out


def diag_nativos(stage):
    """Pixel-motion gate of the final film (fiscal_progressao) applied to each
    reusable native clip, as measured by the gate (whole frame, letterboxed
    into 160x90) and over the clip's content box only. Sanitized numbers."""
    import numpy as np
    from src.v4 import reuso_nativos_e406 as NR
    from src.v4.formatos import fiscal_progressao as FP
    d = NR.ler(stage) or {}
    out = []
    for x in d.get('itens') or []:
        pk = x['packet']; clip = ROOT / pk['local_source']
        try:
            pr = json.loads(subprocess.check_output(['ffprobe', '-v', 'error', '-select_streams', 'v:0', '-show_entries', 'stream=width,height:format=duration', '-of', 'json', str(clip)]))
            w, h = pr['streams'][0]['width'], pr['streams'][0]['height']; dur = float(pr['format']['duration'])
            g = FP.diagnosticar_janela_video(clip, 0.0, dur)
            raw = subprocess.check_output(['ffmpeg', '-v', 'error', '-i', str(clip), '-vf', 'cropdetect=24:2:0', '-f', 'null', '-'], stderr=subprocess.STDOUT, text=True)
            crops = [l.split('crop=')[-1].strip() for l in raw.splitlines() if 'crop=' in l]
            crop = crops[-1] if crops else f'{w}:{h}:0:0'
            cw, ch_, cx, cy = (int(v) for v in crop.split(':'))
            sw = 160; sh = max(2, int(round(ch_ * sw / cw / 2)) * 2)
            if sh > 160:
                sh = 160; sw = max(2, int(round(cw * sh / ch_ / 2)) * 2)
            buf = subprocess.check_output(['ffmpeg', '-v', 'error', '-i', str(clip), '-vf', f'crop={crop},fps=2,scale={sw}:{sh},format=gray', '-an', '-f', 'rawvideo', '-'])
            fr = np.frombuffer(buf, dtype=np.uint8).reshape((-1, sh, sw))
            c = FP.diagnosticar_quadro_parado(fr)
            out.append({'necessidade': pk.get('necessidade_id'), 'dimensoes': [w, h], 'duracao_s': round(dur, 3), 'gate': g.get('status'), 'gate_maior_pausa_s': g.get('longest_gap_s'),
                        'conteudo': crop, 'conteudo_status': c['status'], 'conteudo_maior_pausa_s': c['longest_gap_s'],
                        'linhas_gate': [(r['t'], r['changed_fraction'], r['mean_delta']) for r in g.get('rows') or []],
                        'linhas_conteudo': [(r['t'], r['changed_fraction'], r['mean_delta']) for r in c['rows']]})
        except Exception as e:  # diagnostic only
            out.append({'necessidade': pk.get('necessidade_id'), 'erro': type(e).__name__ + ':' + str(e)[:200]})
    print('E406 REPLAY NATIVOS PIXELS ' + json.dumps(out, ensure_ascii=False, default=str), flush=True)


def rerender_movimento(doc, aud):
    """Re-render, in THIS runner, the archived proposals of natives refused for
    motion and measure them with the same gate (environment check). No model
    call, no review, nothing registered or archived."""
    import tempfile
    from scripts import complemento_autonomo_e405 as CA
    from src.v4.formatos import fiscal_progressao as FP, asset_first_e405 as AF
    spec = json.loads((ROOT / 'benchmarks/e405/validacao_integral_nova.json').read_text())
    case = next(c for c in spec['cases'] if c['id'] == doc['case'])
    u = AF.units(case)
    out = {'versoes': {}}
    for cmd, k in ((['ffmpeg', '-version'], 'ffmpeg'), (['google-chrome', '--version'], 'chrome'), (['npx', '--no-install', 'remotion', 'versions'], 'remotion')):
        try:
            out['versoes'][k] = subprocess.run(cmd, capture_output=True, text=True, timeout=60, cwd=ROOT / 'motor4').stdout.splitlines()[:3]
        except Exception as e:
            out['versoes'][k] = type(e).__name__
    for x in aud:
        if x.get('categoria') != 'MOVIMENTO_INSUFICIENTE':
            continue
        need = 'dyn-exp-' + x['need'].split('dyn-exp-')[-1] if 'dyn-exp-' in x['need'] else x['need']
        for nome, resp in sorted((x.get('propostas') or {}).items()):
            try:
                fid = (resp.get('scene') or {}).get('beats', [{}])[0].get('fatos', [None])[0]
                k = next(k for k, v in u.items() if v['fact'] == fid and v['text'] in json.dumps(resp, ensure_ascii=False)) if False else None
                texto = ' '.join(v['text'] for kk, v in u.items() if v['fact'] == fid)
                unit = {'text': texto, 'source': u[next(kk for kk, v in u.items() if v['fact'] == fid)]['source']}
                n = {'id': resp['scene']['id'], 'fatos': [fid], 'mostrar': 'Explicar em esquema conceitual: ' + texto, 'necessidade': 'lacuna_explicativa', 'lacuna': 'x'}
                p, frames = CA.proposal(n, unit, resp); p['case_id'] = case['id']
                props, alerts = CA.compile_proposal(case, n, p)
                with tempfile.TemporaryDirectory(dir=ROOT / 'stage_documental') as d:
                    v = CA.render(props, frames, unit, Path(d))
                    g = FP.diagnosticar_nativo(v, frames / 30)
                out[nome] = {'status': g['status'], 'maior_pausa': g['longest_gap_s'], 'linhas': [(r['t'], r['changed_fraction']) for r in g['rows']]}
            except Exception as e:
                out[nome] = {'erro': type(e).__name__ + ':' + str(e)[:300]}
    print('E406 RERENDER MOVIMENTO ' + json.dumps(out, ensure_ascii=False, default=str), flush=True)


def voz_diag(stage):
    """Sanitized post-voice diagnostics of the run as it FINISHED (before this
    replay overwrites anything): per-claim sync, temporal replanning, the final
    gate and the voiced script (texts, words, needs). No media, no URLs."""
    def ler(n):
        p = stage / n
        return json.loads(p.read_text()) if p.is_file() else None
    integ = ler('integral.json') or {}
    rot = ler('roteiro-factual-e405.json') or ler('plano-adaptativo-e405.json') or {}
    chs = (rot.get('case') or rot).get('chapters') if isinstance(rot, dict) else None
    out = {'integral': {k: integ.get(k) for k in ('motivo', 'capitulos', 'duracao_voz', 'voz_preservada', 'pronto_para_render', 'capitulos_a_corrigir')},
           'sincronia': ler('sincronia-afirmacoes.json'), 'replanejamento': ler('replanejamento-temporal.json'),
           'roteiro': [{'titulo': ch.get('title'), 'needs': ch.get('needs'),
                        'claims': [{'unit': c.get('unit'), 'units': c.get('units'), 'palavras': len((c.get('text') or '').split()), 'needs': c.get('needs'),
                                    'inicio': ' '.join((c.get('text') or '').split()[:3])} for c in ch.get('claims') or []]}
                       for ch in (chs or [])]}
    print('E406 REPLAY VOZ ' + json.dumps(out, ensure_ascii=False, default=str), flush=True)


def main(a=None):
    a = list(sys.argv[1:] if a is None else a)
    if os.environ.get('GITHUB_REF') != 'refs/heads/' + STRUCT_BRANCH:
        raise ValueError('E406-REPLAY-REF')
    doc = validar(json.loads(Path(a[0]).read_text()))
    client = LeituraExata()
    meta = client.get('/repos/' + C.REPO)
    if meta.get('private') is not True or meta.get('id') != 1454059520:
        raise ValueError('COFRE_PRIVADO_NAO_CONFIRMADO')
    stage, n = restaurar(client, doc)
    print('E406 REPLAY RESTAURADOS', n, flush=True)
    nat = coletar_nativos(client, doc['case'], {'run_id': doc['run_id']}, stage, stage)
    from src.v4 import reuso_nativos_e406 as NR
    reuso = NR.ler(stage)
    if reuso:
        NR.registrar(reuso)
    print('E406 REPLAY NATIVOS REVISADOS REUTILIZAVEIS', nat, flush=True)
    aud = auditoria_nativos(client, doc)
    print('E406 AUDITORIA NATIVOS ' + json.dumps(aud, ensure_ascii=False), flush=True)
    rerender_movimento(doc, aud)
    voz_diag(stage)
    diag_nativos(stage)
    t = tabela(stage)
    (stage / 'tabela-planejamento-e406.json').write_text(json.dumps(t, ensure_ascii=False))
    print('E406 TABELA ' + json.dumps(t, ensure_ascii=False, separators=(',', ':')), flush=True)
    env = {**os.environ, 'CORINGA_E405_CANONICAL': '1', 'CORINGA_SEM_COTA_DOCUMENTAL': '1', 'CAIXA_TETO_USD': '0'}
    subprocess.run([sys.executable, '-m', 'scripts.qa_documentario_integral_e254', str(stage), '--somente-preflight'], cwd=ROOT, env=env, check=False)
    plano = json.loads((stage / 'plano-adaptativo-e405.json').read_text()) if (stage / 'plano-adaptativo-e405.json').is_file() else {}
    integ = json.loads((stage / 'integral.json').read_text()) if (stage / 'integral.json').is_file() else {}
    print('E406 REPLAY PLANO ' + json.dumps({k: plano.get(k) for k in ('applied', 'reason', 'feasible_capacity_s', 'verified_capacity_s', 'selected_units', 'skipped_units',
                                                                    'missing_core_units', 'reconstrucoes_explicativas', 'fracao_reconstrucao', 'speech_words')}, ensure_ascii=False), flush=True)
    print('E406 REPLAY INTEGRAL ' + json.dumps({k: integ.get(k) for k in ('pronto_para_tts', 'motivo', 'somente_preflight', 'tempo_provisorio_s', 'capacidade_s', 'bloqueios')}, ensure_ascii=False, default=str), flush=True)


if __name__ == '__main__':
    main()
