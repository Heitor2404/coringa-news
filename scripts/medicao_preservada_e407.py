"""E407 — medição da narração PRESERVADA e ensaio pós-voz no executor (CI).

Leva a medição ao executor (não o modelo à sessão). Etapas, todas sem voz nova,
sem render e sem publicação:

  modelo <pasta_artefato>   confere o artefato da semeadura aprovada (revisão +
                            manifesto) e instala no cache do executor;
  ensaio <case> <run> <c12> restaura a produção indicada (rota do cofre já usada
                            pelo replay), mede as palavras do WAV preservado com o
                            modelo fixado e roda o ensaio pós-voz em 2 passagens;
                            decide se a revisão pontual do acervo é necessária;
  colocar                   após a retomada canônica, coloca palavras e durações
                            medidas em ``voz-preservada`` SE o SHA do WAV coincidir;
  persistir <tag>           grava palavras/durações/relatórios como objetos da
                            execução (retomadas futuras os restauram);
  final                     ensaio pós-voz sobre o estágio após a revisão do acervo.

Relatórios no log são resumidos e não sensíveis (sem texto da narração).
"""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
STAGE = ROOT / 'stage_documental' / 'e254'
SAIDA = ROOT / 'stage_documental' / 'medicao-e407'
MEDIDOS = ('narracao-palavras-medidas.json', 'duracoes-medidas-e407.json')


def sha(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, 'rb') as f:
        for b in iter(lambda: f.read(1 << 20), b''):
            h.update(b)
    return h.hexdigest()


def _saida(**kw):
    if os.getenv('GITHUB_OUTPUT'):
        with open(os.environ['GITHUB_OUTPUT'], 'a') as f:
            for k, v in kw.items():
                f.write(f'{k}={v}\n')


def modelo(pasta: str):
    from scripts import modelo_whisper_e407 as MW
    p, m = MW.instalar(Path(pasta), MW.REVISAO_APROVADA)
    print(json.dumps({'modelo': 'instalado', 'revisao': m['revisao'], 'manifesto': MW.hash_manifesto(m)}))


def resumo(rel: dict) -> dict:
    return {'segundos': rel.get('segundos'), 'passagens': rel.get('passagens'), 'codigo_saida': rel.get('codigo_saida'),
            'etapas': [(e['etapa'], e['estado']) for e in rel.get('etapas', [])]}


def ensaio(case: str, run_id: int, commit: str):
    os.environ.setdefault('CORINGA_WHISPER_FIXADO', 'exigir')
    backup = ROOT / 'stage_documental' / 'e254-antes-do-ensaio'
    if STAGE.exists():
        shutil.move(str(STAGE), str(backup))
    try:
        from scripts import ensaio_pos_voz_e407 as E
        rel = E.main([case, str(run_id), commit])
        SAIDA.mkdir(parents=True, exist_ok=True)
        vp = STAGE / 'voz-preservada'
        wav = vp / 'narracao48k-raw.wav'
        for n in MEDIDOS:
            if (vp / n).is_file():
                shutil.copyfile(vp / n, SAIDA / n)
        for n in ('ensaio-pos-voz-e407.json', 'replanejamento-temporal.json', 'voz-reaproveitamento-e406.json', 'integral.json',
                  'tempos-voz-e407.json', 'preflight.json', 'preflight-real.json', 'ensaio-condicional-e407.json'):
            if (STAGE / n).is_file():
                shutil.copyfile(STAGE / n, SAIDA / ('ensaio1-' + n))
        voz = json.loads((STAGE / 'voz-reaproveitamento-e406.json').read_text()) if (STAGE / 'voz-reaproveitamento-e406.json').is_file() else {}
        medido = voz.get('medicao') == 'PALAVRAS_MEDIDAS' and all((SAIDA / n).is_file() for n in MEDIDOS)
        (SAIDA / 'medicao.json').write_text(json.dumps({'publicar': False, 'medido': medido, 'wav_sha256': sha(wav) if wav.is_file() else None,
                                                        'run_origem': run_id, 'commit_origem': commit, 'resumo': resumo(rel)}, indent=1))
        revisar = medido and bool(rel.get('bloqueios'))
        print(json.dumps({'medido': medido, 'revisar_acervo': revisar, **resumo(rel)}, ensure_ascii=False))
        _saida(medido=str(medido).lower(), revisar=str(revisar).lower())
        shutil.move(str(STAGE), str(ROOT / 'stage_documental' / 'ensaio-e407'))
        if not medido:
            raise SystemExit('E407-MEDICAO-NAO-REALIZADA')
    finally:
        if backup.exists():
            if STAGE.exists():
                shutil.rmtree(STAGE)
            shutil.move(str(backup), str(STAGE))


def colocar():
    m = json.loads((SAIDA / 'medicao.json').read_text())
    wav = STAGE / 'voz-preservada' / 'narracao48k-raw.wav'
    if not wav.is_file() or sha(wav) != m['wav_sha256']:
        raise SystemExit('E407-MEDICAO-WAV-DIVERGENTE')
    for n in MEDIDOS:
        d = json.loads((SAIDA / n).read_text())
        if d.get('audio_sha256') and n == 'narracao-palavras-medidas.json' and d['audio_sha256'] != m['wav_sha256']:
            raise SystemExit('E407-MEDICAO-PALAVRAS-DE-OUTRO-AUDIO')
        shutil.copyfile(SAIDA / n, STAGE / 'voz-preservada' / n)
        shutil.copyfile(SAIDA / n, STAGE / n)
    print('E407: medicao colocada em voz-preservada (sha do WAV conferido)')


def persistir(tag: str):
    from src.v4.checkpoint_incremental_e405 import ObjetosPersistentes, TransporteCofre
    obj = ObjetosPersistentes(TransporteCofre(tag), raiz=ROOT.resolve(), limites=[STAGE.resolve()])
    feitos = []
    for n in ('narracao48k-raw.wav', *MEDIDOS):
        p = STAGE / n
        if not p.is_file() and (STAGE / 'voz-preservada' / n).is_file():
            shutil.copyfile(STAGE / 'voz-preservada' / n, p)
        if p.is_file():
            obj.put(p, dependencias=False); feitos.append(n)
    if hasattr(obj, 'flush'):
        obj.flush()
    print(json.dumps({'persistidos': feitos, 'tag': tag}))


def final():
    env = {k: v for k, v in os.environ.items() if k not in ('GEMINI_API_KEY', 'GEMINI_API_KEY_2', 'GH_TOKEN', 'TELEGRAM_BOT_TOKEN')}
    dm = STAGE / 'voz-preservada' / 'duracoes-medidas-e407.json'
    env.update({'CORINGA_E406_SEM_NOVA_VOZ': '1', 'CORINGA_WHISPER_FIXADO': 'exigir', 'CORINGA_E405_CANONICAL': '1',
                'CORINGA_SEM_COTA_DOCUMENTAL': '1', 'CAIXA_TETO_USD': '0', 'HF_HUB_OFFLINE': '1',
                'CORINGA_E407_DURACOES_MEDIDAS': str(dm.resolve())})
    r = subprocess.run([sys.executable, '-m', 'scripts.qa_documentario_integral_e254', 'stage_documental/e254', '--ensaio-pos-voz'],
                       cwd=ROOT, env=env, capture_output=True, text=True)
    from scripts import ensaio_pos_voz_e407 as E
    rel = {'schema': 'coringa.e407.ensaio_pos_voz.v1', 'publicar': False, 'autoriza_video': False, 'fase': 'APOS_REVISAO_ACERVO',
           'codigo_saida': r.returncode, 'erro': (r.stderr or '')[-1500:] if r.returncode else None, **E.agregar(STAGE)}
    (STAGE / 'ensaio-final-e407.json').write_text(json.dumps(rel, ensure_ascii=False, indent=1))
    print(json.dumps({'codigo_saida': r.returncode, 'etapas': [(e['etapa'], e['estado']) for e in rel['etapas']]}, ensure_ascii=False))


if __name__ == '__main__':
    a = sys.argv[1:]
    {'modelo': lambda: modelo(a[1]), 'ensaio': lambda: ensaio(a[1], int(a[2]), a[3]), 'colocar': colocar,
     'persistir': lambda: persistir(a[1]), 'final': final}[a[0]]()
