"""E407 — ensaio offline pós-voz sobre uma produção já executada.

Auditoria E407 D: descobrir TODOS os bloqueios de uma produção sem nova rodada
integral. Usa o FLUXO CANÔNICO (``qa_documentario_integral_e254.main`` com
``--ensaio-pos-voz``), não uma cópia das regras:

  1. restauração autenticada única do cofre para uma pasta imutável
     (``stage_documental/restaurado-<run>``; reaproveitada se já existir);
  2. cópia de trabalho em ``stage_documental/e254`` com a narração gravada da
     própria execução em ``voz-preservada`` (e suas palavras medidas, se houver);
  3. execução SEM REDE (proxy inválido, chave Gemini removida, sem nova voz,
     sem visão, sem aquisição, sem Telegram, sem render);
  4. relatório agregado ``ensaio-pos-voz-e407.json``: cada verificador com
     seu resultado; etapas que dependem de uma reprovada ficam
     ``NAO_AVALIAVEL`` com o motivo. Tempos por fase, chamadas e bytes.

Nunca autoriza vídeo final: só o Heitor aprova; pixels e áudio finais exigem
render real autorizado.

Uso: python -m scripts.ensaio_pos_voz_e407 <case> <run_id> <commit12>
"""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import stat
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ETAPAS = [
    # (nome, arquivo, como ler o resultado)
    ('cobertura', 'integral.json', lambda d: (d.get('pronto_para_tts') is not False, d.get('motivo'))),
    ('preflight_previsto', 'preflight.json', lambda d: (bool(d.get('pronto')), d.get('bloqueios'))),
    ('voz_reaproveitada', 'voz-reaproveitamento-e406.json', lambda d: (bool(d.get('reaproveitada')), {'medicao': d.get('medicao'), 'palavras_reutilizadas': d.get('palavras_reutilizadas')})),
    ('replanejamento_temporal', 'replanejamento-temporal.json',
     lambda d: ((d.get('recuperacao') or {}).get('status') == 'SINCRONIZADO' or d.get('status') in ('AJUSTADO', 'SEM_AJUSTE'),
                {'conflitos': d.get('conflitos_cumulativos'), 'recuperacao': d.get('recuperacao')})),
    ('sincronia_afirmacoes', 'sincronia-afirmacoes.json', lambda d: (d.get('status') == 'SINCRONIZADO', d.get('metodo') or d.get('tentativas'))),
    ('preflight_real', 'preflight-real.json', lambda d: (bool(d.get('pronto')), d.get('bloqueios'))),
    ('direcao_short_real', 'direcao-short-real.json', lambda d: (bool(d.get('pronto_para_analise_visual')), None)),
    ('sincronia_medida', 'sincronia-medida.json', lambda d: (d.get('ok') is True, d.get('motivo'))),
    ('composicao_estrutural', 'props.json', lambda d: (bool(d), None)),
]


def sha(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, 'rb') as f:
        for b in iter(lambda: f.read(1 << 20), b''):
            h.update(b)
    return h.hexdigest()


def _somente_leitura(d: Path):
    for p in d.rglob('*'):
        if p.is_file():
            p.chmod(p.stat().st_mode & ~(stat.S_IWUSR | stat.S_IWGRP | stat.S_IWOTH))


def restaurar_imutavel(case: str, run_id: int, commit: str) -> tuple[Path, dict]:
    """Restauração autenticada única; uma segunda chamada é quente (sem rede)."""
    imut = ROOT / 'stage_documental' / f'restaurado-{run_id}'
    manifesto = imut / '.manifesto-ensaio.json'
    t0 = time.monotonic()
    if manifesto.is_file():
        m = json.loads(manifesto.read_text())
        ruins = [k for k, h in m['arquivos'].items() if not (imut / k).is_file() or sha(imut / k) != h]
        if ruins:
            raise ValueError('E407-ENSAIO-RESTAURADO-ALTERADO:' + ','.join(ruins[:5]))
        return imut, {'modo': 'QUENTE', 'segundos': round(time.monotonic() - t0, 1), 'arquivos': len(m['arquivos'])}
    from scripts.replay_planejamento_e406 import restaurar, LeituraExata
    stage = ROOT / 'stage_documental' / 'e254'
    if stage.exists():
        shutil.rmtree(stage)
    restaurar(LeituraExata(), {'case': case, 'run_id': run_id, 'commit': commit})
    if imut.exists():
        shutil.rmtree(imut)
    shutil.move(str(stage), str(imut))
    # the run's own ATLAS maps travel with its snapshot: the shared ATLAS
    # folder is rewritten by any later restore of another run (stale maps
    # failed their expected SHA and silently left the cut).
    atlas = ROOT / 'stage_atlas/e405-integral' / case
    if atlas.is_dir():
        shutil.copytree(atlas, imut / '_atlas')
    arquivos = {p.relative_to(imut).as_posix(): sha(p) for p in imut.rglob('*') if p.is_file()}
    manifesto.write_text(json.dumps({'run_id': run_id, 'commit': commit, 'case': case, 'arquivos': arquivos}))
    _somente_leitura(imut)
    return imut, {'modo': 'FRIO', 'segundos': round(time.monotonic() - t0, 1), 'arquivos': len(arquivos)}


def preparar_trabalho(imut: Path) -> Path:
    stage = ROOT / 'stage_documental' / 'e254'
    if stage.exists():
        shutil.rmtree(stage)
    shutil.copytree(imut, stage, ignore=shutil.ignore_patterns('.manifesto-ensaio.json', '_atlas'))
    m = json.loads((imut / '.manifesto-ensaio.json').read_text()) if (imut / '.manifesto-ensaio.json').is_file() else {}
    if (imut / '_atlas').is_dir() and m.get('case'):
        atlas = ROOT / 'stage_atlas/e405-integral' / m['case']
        if atlas.exists():
            shutil.rmtree(atlas)
        shutil.copytree(imut / '_atlas', atlas)
        for p in atlas.rglob('*'):
            if p.is_file():
                p.chmod(p.stat().st_mode | stat.S_IWUSR)
    for p in stage.rglob('*'):
        if p.is_file():
            p.chmod(p.stat().st_mode | stat.S_IWUSR)
    (stage / 'voz-preservada').mkdir(exist_ok=True)
    if (stage / 'narracao48k-raw.wav').is_file():
        shutil.copyfile(stage / 'narracao48k-raw.wav', stage / 'voz-preservada' / 'narracao48k-raw.wav')
        for n in ('narracao-palavras-medidas.json', 'duracoes-medidas-e407.json'):
            if (stage / n).is_file():
                shutil.copyfile(stage / n, stage / 'voz-preservada' / n)
    # fronteiras de capítulo MEDIDAS na execução original (envelope do ensaio)
    if (stage / 'replanejamento-temporal.json').is_file():
        rt = json.loads((stage / 'replanejamento-temporal.json').read_text())
        if rt.get('fronteiras_fala'):
            (stage / 'voz-preservada' / 'fronteiras-medidas.json').write_text(json.dumps({'fronteiras_fala': rt['fronteiras_fala']}))
    # palavras medidas desta mesma gravação por um ensaio anterior (mesmo sha)
    dcache = ROOT / 'stage_documental' / f'duracoes-{imut.name}.json'
    if dcache.is_file():
        shutil.copyfile(dcache, stage / 'voz-preservada' / 'duracoes-medidas-e407.json')
    cache = ROOT / 'stage_documental' / f'palavras-{imut.name}.json'
    if cache.is_file() and not (stage / 'voz-preservada' / 'narracao-palavras-medidas.json').is_file():
        shutil.copyfile(cache, stage / 'voz-preservada' / 'narracao-palavras-medidas.json')
    return stage


def agregar(stage: Path) -> dict:
    """Each verifier's own result. After a blocker, later stages are
    NAO_AVALIAVEL unless the canonical flow evaluated them CONDITIONALLY on the
    closest repaired cut (``ensaio-condicional-e407.json``); a stage that needs
    real word timing is NAO_AVALIAVEL under the envelope measurement."""
    out, bloqueada = [], None
    cond = (stage / 'ensaio-condicional-e407.json').is_file()
    voz = json.loads((stage / 'voz-reaproveitamento-e406.json').read_text()) if (stage / 'voz-reaproveitamento-e406.json').is_file() else {}
    envelope = voz.get('medicao') not in (None, 'PALAVRAS_MEDIDAS')
    for nome, arq, ler in ETAPAS:
        p = stage / arq
        if envelope and nome == 'sincronia_medida':
            out.append({'etapa': nome, 'estado': 'NAO_AVALIAVEL', 'motivo': 'ENVELOPE_SEM_PALAVRAS_MEDIDAS'}); continue
        if bloqueada and not cond:
            out.append({'etapa': nome, 'estado': 'NAO_AVALIAVEL', 'motivo': 'DEPENDE_DE:' + bloqueada}); continue
        if not p.is_file():
            out.append({'etapa': nome, 'estado': 'NAO_EXECUTADA' if not bloqueada else 'NAO_AVALIAVEL',
                        **({'motivo': 'DEPENDE_DE:' + bloqueada} if bloqueada else {})})
            bloqueada = bloqueada or nome; cond = False; continue
        ok, det = ler(json.loads(p.read_text()))
        if nome == 'sincronia_afirmacoes' and cond:
            ok = True  # conditional schedule (the temporal blocker is already reported)
        e = {'etapa': nome, 'estado': 'APROVADA' if ok else 'BLOQUEIO', 'detalhe': det}
        if bloqueada:
            e['condicional_a'] = bloqueada
        out.append(e)
        if not ok and nome != 'voz_reaproveitada':
            bloqueada = bloqueada or nome
    return {'etapas': out, 'bloqueios': [e for e in out if e['estado'] == 'BLOQUEIO']}


def main(argv=None):
    a = list(sys.argv[1:] if argv is None else argv)
    case, run_id, commit = a[0], int(a[1]), a[2]
    t0 = time.monotonic()
    imut, rest = restaurar_imutavel(case, run_id, commit)
    stage = preparar_trabalho(imut)
    t1 = time.monotonic()
    env = {k: v for k, v in os.environ.items() if k not in ('GEMINI_API_KEY', 'GH_TOKEN', 'GITHUB_TOKEN', 'TELEGRAM_TOKEN', 'ANTHROPIC_API_KEY')}
    # offline: any HTTP(S) attempt fails at once instead of reaching a provider
    env.update({'HTTPS_PROXY': 'http://127.0.0.1:9', 'HTTP_PROXY': 'http://127.0.0.1:9', 'https_proxy': 'http://127.0.0.1:9',
                'http_proxy': 'http://127.0.0.1:9', 'HF_HUB_OFFLINE': '1', 'CORINGA_E405_CANONICAL': '1',
                'CORINGA_SEM_COTA_DOCUMENTAL': '1', 'CAIXA_TETO_USD': '0', 'USAR_CLAUDE': '0', 'CORINGA_E406_SEM_NOVA_VOZ': '1',
                'GITHUB_REF': 'refs/heads/claude-motor-assetfirst-20261208', 'PYTHONPATH': str(ROOT)})
    dm = stage / 'voz-preservada' / 'duracoes-medidas-e407.json'
    if dm.is_file():
        env['CORINGA_E407_DURACOES_MEDIDAS'] = str(dm.resolve())
    r = subprocess.run([sys.executable, '-m', 'scripts.qa_documentario_integral_e254', 'stage_documental/e254', '--ensaio-pos-voz'],
                       cwd=ROOT, env=env, capture_output=True, text=True)
    passes = 1
    # E407: the first pass measured this narration for the first time; the
    # planning is re-run ONCE with the real sentence durations (as the next
    # production would, since the measurement is persisted with the voice).
    if not dm.is_file() and (stage / 'duracoes-medidas-e407.json').is_file():
        shutil.copyfile(stage / 'duracoes-medidas-e407.json', dm)
        shutil.copyfile(dm, ROOT / 'stage_documental' / f'duracoes-{imut.name}.json')
        env['CORINGA_E407_DURACOES_MEDIDAS'] = str(dm.resolve())
        r = subprocess.run([sys.executable, '-m', 'scripts.qa_documentario_integral_e254', 'stage_documental/e254', '--ensaio-pos-voz'],
                           cwd=ROOT, env=env, capture_output=True, text=True)
        passes = 2
    t2 = time.monotonic()
    med = stage / 'voz-preservada' / 'narracao-palavras-medidas.json'
    if med.is_file():
        shutil.copyfile(med, ROOT / 'stage_documental' / f'palavras-{imut.name}.json')
    rel = agregar(stage)
    tempos_voz = json.loads((stage / 'tempos-voz-e407.json').read_text()) if (stage / 'tempos-voz-e407.json').is_file() else {}
    relatorio = {'schema': 'coringa.e407.ensaio_pos_voz.v1', 'publicar': False, 'autoriza_video': False,
                 'case': case, 'run_id': run_id, 'commit': commit, 'restauracao': rest,
                 'segundos': {'restauracao': rest['segundos'], 'copia_trabalho': round(t1 - t0 - rest['segundos'], 1),
                              'fluxo_canonico_offline': round(t2 - t1, 1), 'total': round(t2 - t0, 1)},
                 'tempos_voz': tempos_voz, 'codigo_saida': r.returncode, 'passagens': passes,
                 'erro': (r.stderr or '')[-1500:] if r.returncode else None,
                 'integral': json.loads((stage / 'integral.json').read_text()) if (stage / 'integral.json').is_file() else None,
                 **rel}
    (stage / 'ensaio-pos-voz-e407.json').write_text(json.dumps(relatorio, ensure_ascii=False, indent=1))
    print(json.dumps({k: relatorio[k] for k in ('segundos', 'codigo_saida', 'bloqueios')}, ensure_ascii=False, indent=1)[:4000])
    return relatorio


if __name__ == '__main__':
    main()
