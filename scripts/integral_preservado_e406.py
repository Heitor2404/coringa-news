"""E406: full canonical flow on the PRESERVED materials of a finished run.

Development environment that reproduces production without repeating what is
already preserved: acervo, reviews, verified facts, derived obligations,
reviewed natives, the recorded narration and its script. Nothing is searched,
downloaded from an origin or reviewed again by vision for acquisition.

    acervo -> roteiro -> narração medida -> planejamento -> sincronia ->
    complementos -> identidade Taiwan -> render -> fiscalização final

Only what the flow itself still lacks may call a model: a native explanatory
insert whose earlier version fails a quality gate (its archived scene proposal
is re-used, only the independent pixel review is new), and a new voice ONLY
when the selected script differs from the recorded one. Results stay private
(vault); nothing is published or sent.

    python -m scripts.integral_preservado_e406 <pedido.json>
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from scripts.qa_recuperar_cofre_e405 import LeituraExata, TransporteHistorico, C
from scripts.portao_validacao_privada_e405 import ROOT, STRUCT_BRANCH, struct_cases
from scripts.retomar_lancamento_e406 import coletar_nativos, _slug
from scripts.replay_planejamento_e406 import restaurar

SCHEMA = 'coringa.e406.integral_preservado.v1'
ART_BRANCH = 'chatgpt-direcao-artistica-20261209'


def validar(doc):
    if (not isinstance(doc, dict) or set(doc) != {'schema', 'id', 'case', 'run_id', 'commit', 'publish'} or doc['schema'] != SCHEMA
            or doc['publish'] is not False or doc['case'] not in struct_cases()
            or type(doc['run_id']) is not int or not isinstance(doc['commit'], str) or len(doc['commit']) != 12):
        raise ValueError('E406-INTEGRAL-PEDIDO')
    return doc


def say(tag, x):
    print('E406 INTEGRAL ' + tag + ' ' + json.dumps(x, ensure_ascii=False, default=str), flush=True)


def ler(p):
    p = Path(p)
    return json.loads(p.read_text()) if p.is_file() else None


def alinhar_brief(client, stage, commit):
    """The preserved materials were produced under the brief of THAT run. The
    current code is validated on them with that exact brief: when the spec
    changed since (e.g. reserve facts added), the spec of the run's commit is
    read, bound to the SHA-256 recorded by the run, and used in this isolated
    runner only."""
    import base64
    import hashlib
    op = ler(stage / 'operacao.json')
    spec = ROOT / op['spec']
    if hashlib.sha256(spec.read_bytes()).hexdigest() == op.get('spec_sha256'):
        return 'IDENTICO'
    path = f"/repos/Heitor2404/coringa-news/contents/{op['spec']}?ref={commit}"
    try:
        d = client.get(path)
    except Exception:
        import requests
        d = requests.get('https://api.github.com' + path, headers={'Accept': 'application/vnd.github+json'}, timeout=(10, 60)).json()
    raw = base64.b64decode(d.get('content') or '')
    if hashlib.sha256(raw).hexdigest() != op.get('spec_sha256'):
        raise ValueError('E406-INTEGRAL-BRIEF-DO-RUN')
    spec.write_bytes(raw)
    return 'BRIEF_DO_RUN'


def propostas_arquivadas(client, case, stage):
    """Latest archived scene proposal of every native obligation of this case
    (any run), placed where the native lane re-uses it for the SAME need and
    sentence instead of asking the model again."""
    import re
    from src.v4.formatos import narrativa_evidencia_e406 as NE, asset_first_e405 as AF
    rep = NE.aplicar_derivados(ler(stage / 'revisao.json'), NE.ler_derivados(stage))
    pol = rep['case']['editorial_asset_first']; u = AF.units(rep['case'])
    alvo = {i: u[k]['text'] for i, k in (pol.get('complement_units') or {}).items() if k in u}
    pat = re.compile(r'review-e405-native-' + re.escape(_slug(case)) + r'-(.+)-(\d+)-(\d+)')
    achados = {}
    for page in range(1, 11):
        rows = client.get(f'/repos/{C.REPO}/releases?per_page=100&page={page}')
        if not isinstance(rows, list):
            break
        for r in rows:
            m = pat.fullmatch(str(r.get('tag_name') or ''))
            if m and r.get('draft') is True:
                achados.setdefault(m.group(1), []).append((int(m.group(2)), r))
        if len(rows) < 100:
            break
    out = {}
    for slug_need, rels in achados.items():
        need = next((i for i in alvo if _slug(i) == slug_need or i.replace('_', '-') == slug_need), None)
        if need is None:
            continue
        for _, r in sorted(rels, key=lambda x: -x[0]):
            t = TransporteHistorico(client, r, r['tag_name'])
            nomes = sorted(a for a in t.assets if a.startswith('proposta-resposta-'))
            if not nomes:
                continue
            with tempfile.TemporaryDirectory() as d:
                resp = json.loads(t.baixar(nomes[-1], Path(d) / nomes[-1]).read_text()).get('response')
            if not isinstance(resp, dict) or not resp.get('scene'):
                continue
            dest = stage / 'complementos-autonomos' / need
            dest.mkdir(parents=True, exist_ok=True)
            (dest / 'proposta-reaproveitada.json').write_text(json.dumps({'publish': False, 'need': need, 'fact': alvo[need], 'response': resp,
                                                                          'origem': r['tag_name']}, ensure_ascii=False))
            out[need] = r['tag_name']
            break
    return out


def run(cmd, env=None):
    r = subprocess.run(cmd, cwd=ROOT, env={**os.environ, **(env or {})})
    return r.returncode


def main(a=None):
    a = list(sys.argv[1:] if a is None else a)
    doc = validar(json.loads(Path(a[0]).read_text()))
    ref=os.environ.get('GITHUB_REF')
    art=ref=='refs/heads/'+ART_BRANCH
    if ref!='refs/heads/'+STRUCT_BRANCH and not art:raise ValueError('E406-INTEGRAL-REF')
    if art:
        from scripts.qa_replay_artistico_e406 import validar_pedido
        validar_pedido(doc)
        if os.environ.get('CORINGA_E406_SEM_NOVA_VOZ')!='1' or os.environ.get('CAIXA_TETO_USD')!='0':raise ValueError('E406-ART-REPLAY-RECURSOS')
    client = LeituraExata()
    meta = client.get('/repos/' + C.REPO)
    if meta.get('private') is not True or meta.get('id') != 1454059520:
        raise ValueError('COFRE_PRIVADO_NAO_CONFIRMADO')
    stage, n = restaurar(client, doc)
    # canonical lanes require repository-relative stage paths (E314-CAMINHO)
    stage = Path(os.path.relpath(stage, ROOT))
    say('RESTAURADOS', {'objetos': n, 'brief': alinhar_brief(client, stage, doc['commit'])})
    # recorded narration of the run (re-measured only if the script is the same)
    for nome in ('narracao48k-raw.wav', 'narracao-palavras-medidas.json', 'duracoes-medidas-e407.json'):
        if (stage / nome).is_file():
            (stage / 'voz-preservada').mkdir(exist_ok=True)
            shutil.copyfile(stage / nome, stage / 'voz-preservada' / nome)
    say('VOZ PRESERVADA', {'existe': (stage / 'voz-preservada' / 'narracao48k-raw.wav').is_file()})
    if art:
        from scripts.qa_replay_artistico_e406 import preparar_baseline
        preparar_baseline(client,stage)
    for f in ('integral.json', 'props.json', 'filme.mp4', 'qa.json'):
        (stage / f).unlink(missing_ok=True)
    nat = coletar_nativos(client, doc['case'], {'run_id': doc['run_id']}, stage, stage)
    say('NATIVOS REUTILIZAVEIS', nat)
    # derived explanatory obligations recomputed by the CURRENT planner
    from src.v4.formatos import narrativa_evidencia_e406 as NE
    NE.derivar_para_raiz(stage)
    say('PROPOSTAS REAPROVEITADAS', propostas_arquivadas(client, doc['case'], stage))
    base = 'e405-validacao-' + _slug(doc['case'])
    env = {'CORINGA_E405_CANONICAL': '1', 'CORINGA_SEM_COTA_DOCUMENTAL': '1', 'CAIXA_TETO_USD': '0', 'USAR_CLAUDE': '0',
           'GITHUB_RUN_ID': os.environ.get('GITHUB_RUN_ID', '0'), 'E405_CASE': doc['case'], 'E405_CASE_SLUG': _slug(doc['case']),
           'E405_CASE_REQUEST': doc['case'], 'E405_OPERATION_MODE': 'private_validation', 'E405_SPEC': 'benchmarks/e405/validacao_integral_nova.json',
           'CORINGA_AUTORIZACAO_VISAO': base, 'CORINGA_TTS_AUTORIZACAO': 'tts-' + base, 'CORINGA_ACQUISITION_SCOPE': base}
    if art:
        env.update(CORINGA_E406_SEM_NOVA_VOZ='1',CORINGA_ART_REPLAY_BASELINE=str(stage/'baseline-artistica'/'props.json'))
    rc = run([sys.executable, '-m', 'scripts.entregas_integral_e405', str(stage), '--autonomo', '--preservado'], env)
    if art and rc:raise SystemExit('E406-ART-COMPLEMENTOS-BLOQUEADOS')
    ent = ler(stage / 'entregas_verificadas.json') or {}
    rot = ler(stage / 'roteamento-entregas.json') or {}
    say('COMPLEMENTOS', {'rc': rc, 'revisados': [(p.get('necessidade_id'), p.get('renderer')) for p in ent.get('complementos_revisados') or []],
                         'autonomos': [{k: x.get(k) for k in ('id', 'status', 'attempt', 'categoria', 'reason', 'proposta_reaproveitada')} for x in rot.get('complementos_autonomos') or []]})
    rc = run([sys.executable, '-m', 'scripts.qa_documentario_integral_e254', str(stage)], env)
    integ = ler(stage / 'integral.json') or {}
    if art:
        from scripts.qa_replay_artistico_e406 import confirmar_voz
        if rc or integ.get('pronto_para_render_privado') is not True:
            say('ART-BLOQUEIO',{'stage':'preflight','reason':integ.get('motivo'),'rc':rc})
            raise SystemExit('E406-ART-PREFLIGHT-BLOQUEADO')
        confirmar_voz(stage)
    say('ROTEIRO E VOZ', {'rc': rc, 'voz': ler(stage / 'voz-reaproveitamento-e406.json'),
                          **{k: integ.get(k) for k in ('motivo', 'duracao_voz', 'pronto_para_render_privado', 'capitulos', 'bloqueios')},
                          'plano': {k: (ler(stage / 'plano-adaptativo-e405.json') or {}).get(k) for k in ('applied', 'reason', 'selected_units', 'skipped_units', 'fala_estimada_s', 'faixa_duracao', 'fracao_reconstrucao')},
                          'sincronia': {k: (ler(stage / 'sincronia-afirmacoes.json') or {}).get(k) for k in ('status', 'capitulos_sem_sincronia', 'metodo', 'sincronia_conjunta')},
                          'sincronia_medida': ler(stage / 'sincronia-medida.json'),
                          'realinhamento': {k: v for k, v in (ler(stage / 'realinhamento.json') or {}).items() if k != 'palavras'}})
    if integ.get('pronto_para_render_privado') is True:
        rc = run(['bash', 'scripts/render_integral_e254.sh'], env)
        qa = ler(stage / 'qa.json') or {}
        say('FILME', {'rc': rc, 'qa': qa, 'deterministico': ler(stage / 'qa-deterministico.json'),
                      'pixels_finais': {k: (ler(stage / 'qa-pixels-finais.json') or {}).get(k) for k in ('status', 'ok', 'aprovado', 'bloqueios', 'motivo')},
                      'aderencia': (ler(stage / 'aderencia-cenas.json') or {}).get('status'), 'audio': ler(stage / 'audio-final.json')})
        if art:
            from scripts.qa_replay_artistico_e406 import comparar
            comparar(stage)
            if rc:raise SystemExit('E406-ART-FISCAL-FINAL-REPROVADO')
            from scripts.documentario_telegram import validar as validar_entrega
            validar_entrega(stage,canonical=True)
    else:
        say('FILME', {'renderizado': False})
        if art:raise SystemExit('E406-ART-SEM-FILME')


if __name__ == '__main__':
    main()
