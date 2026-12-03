"""Prova integral OFFLINE (>= 60 s) pela rota canônica, via orquestrador E405.

Real: brief inédito validado, acervo local com SHA/proveniência, ponte de
cobertura (planejamento global + todas as verificações finais de bytes,
procedência, janelas e direitos), replanejamento temporal, plano, identidade
Taiwan (filme_editorial.preparar), render Remotion FilmeEditorial, fiscal
determinístico, aderência por cena, persistência endereçada por conteúdo,
retomada, entrega com livro de estado.

Substituído (interfaces externas indisponíveis, explicitamente marcado):
  * revisão de visão por IA  -> decisão sintética PERTINENTE_PRIVADO
  * voz Gemini               -> áudio SINTÉTICO (pulsos tonais por palavra)
  * Telegram                 -> API simulada (nenhum envio)

Uso: python -m scripts.prova_integral_offline_e405 <workdir> [--cofre <dir>]
"""
from __future__ import annotations
import hashlib
import json
import math
import shutil
import subprocess
import sys
import wave
from pathlib import Path
from urllib.parse import unquote, urlsplit

import numpy as np

REPO = Path(__file__).resolve().parents[1]
BRIEF = REPO / 'benchmarks/e405/prova_offline/brief_canais.json'
RASTER = REPO / 'motor4/formatos/dados/raster'
TAXA_FALA = 1.86  # palavras/s do áudio sintético

RASTERS = {
    'ne2_pacifico': ('ne2_pacifico.jpg', 'Natural Earth PD', 'Natural Earth II (domínio público)', 'https://www.naturalearthdata.com/downloads/10m-raster-data/10m-natural-earth-2/', 'Oceano Pacífico em relevo sombreado'),
    'ne2_istmo_panama': ('ne2_istmo_panama.jpg', 'Natural Earth PD', 'Natural Earth II (domínio público)', 'https://www.naturalearthdata.com/downloads/10m-raster-data/10m-natural-earth-2/', 'istmo do Panamá em relevo'),
    'ne2_mundo': ('ne2_mundo.jpg', 'Natural Earth PD', 'Natural Earth II (domínio público)', 'https://www.naturalearthdata.com/downloads/10m-raster-data/10m-natural-earth-2/', 'mapa-múndi em relevo'),
    'ne2_asia_leste': ('ne2_asia_leste.jpg', 'Natural Earth PD', 'Natural Earth II (domínio público)', 'https://www.naturalearthdata.com/downloads/10m-raster-data/10m-natural-earth-2/', 'leste da Ásia em relevo'),
    'bmng_asia_continente': ('bmng_asia_continente.jpg', 'NASA PD', 'NASA Blue Marble (domínio público)', 'https://visibleearth.nasa.gov/collection/1484/blue-marble', 'continente asiático visto de órbita'),
    's2_panama_canal': ('s2_panama_canal.webp', 'CC BY 4.0', 'Sentinel-2 cloudless 2016 · EOX IT Services GmbH', 'https://s2maps.eu', 'Canal do Panamá visto de órbita'),
    's2_miraflores_eclusas': ('s2_miraflores_eclusas.webp', 'CC BY 4.0', 'Sentinel-2 cloudless 2016 · EOX IT Services GmbH', 'https://s2maps.eu', 'eclusas de Miraflores vistas de órbita'),
    's2_gatun_eclusas': ('s2_gatun_eclusas.webp', 'CC BY 4.0', 'Sentinel-2 cloudless 2016 · EOX IT Services GmbH', 'https://s2maps.eu', 'eclusas de Gatún vistas de órbita'),
}
VIDEOS = {'timelapse': ('tests/midia/video_horizontal_timelapse.mp4', 'tests/midia/video_horizontal_timelapse.json', 'travessia do Canal do Panamá em timelapse'),
          'navio': ('tests/midia/video_horizontal_navio.mp4', 'tests/midia/video_horizontal_navio.json', 'navio atravessando o Canal do Panamá')}
JANELA = 3.0


def sha(p):
    with Path(p).open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def write(p, x):
    Path(p).write_text(json.dumps(x, ensure_ascii=False, indent=2), encoding='utf8')


def read(p):
    return json.loads(Path(p).read_text(encoding='utf8'))


def _licenca_do_credito(credito):
    import re
    m = re.search(r'\((CC [A-Z-]+ [0-9.]+|Public domain)\)', credito)
    return m[1] if m else None


def _pagina_commons(url):
    path = urlsplit(url).path.split('/')
    nome = path[-1]
    if '/thumb/' in url:
        nome = path[-2]
    return 'https://commons.wikimedia.org/wiki/File:' + unquote(nome)


# ── etapas ──────────────────────────────────────────────────────────────────
def etapa_brief(root):
    from src.v4.operacao_e405 import validar_brief
    b = validar_brief(read(BRIEF))
    write(root / 'brief.json', b)
    # Evidence mapping is a separate artifact: text edits must not invalidate acquisition.
    write(root / 'evidencias.json', [[a['evidencias'] for a in c['afirmacoes']] for c in b['capitulos']])


def etapa_acervo(root):
    """Local acquisition (offline source): bytes copied to stage_documental, SHA bound."""
    stage = root / 'acervo'; stage.mkdir(exist_ok=True)
    acervo = {}
    piloto = {x['arquivo'][:-4]: x for x in read(REPO / 'tests/piloto_ever_given/acervo.json') if x.get('arquivo')}
    usados = {e.split('@')[0] for ch in read(root / 'evidencias.json') for a in ch for e in a}
    for k in sorted(usados):
        if k in RASTERS:
            f, lic, cred, origem, mostra = RASTERS[k]; src = RASTER / f; tipo = 'foto'
            pag = 'https://github.com/Heitor2404/coringa-news/blob/atlas-direcao-visual-20261118/motor4/formatos/dados/raster/' + f
            cred = cred + ' · derivado: ' + origem
        elif k in VIDEOS:
            f, meta, mostra = VIDEOS[k]; src = REPO / f; m = read(REPO / meta); tipo = 'video'
            lic = {'Public domain': 'Public domain'}.get(m['licenca'], m['licenca']); cred = (m.get('autor') or '') + ' · ' + m['licenca']; pag = m['pagina']
        elif k in piloto:
            x = piloto[k]; src = REPO / 'tests/piloto_ever_given/img' / x['arquivo']; tipo = 'foto'
            lic = _licenca_do_credito(x['credito']); cred = x['credito']; pag = _pagina_commons(x['url']); mostra = x['titulo']
            if lic is None:
                acervo[k] = {'estado': 'SEM_LICENCA_DECLARADA'}; continue
        else:
            raise ValueError('E405-PROVA-EVIDENCIA-DESCONHECIDA ' + k)
        dst = stage / (k + src.suffix); shutil.copyfile(src, dst)
        if tipo == 'video':
            q = json.loads(subprocess.check_output(['ffprobe', '-v', 'error', '-select_streams', 'v:0', '-show_entries', 'stream=width,height:format=duration', '-of', 'json', str(dst)]))
            w, h, d = q['streams'][0]['width'], q['streams'][0]['height'], float(q['format']['duration'])
        else:
            from PIL import Image
            with Image.open(dst) as im:
                w, h = im.size
            d = None
        acervo[k] = {'tipo': tipo, 'arquivo': str(dst.relative_to(root.parent.parent)), 'original': str(src.relative_to(REPO)), 'sha256': sha(dst), 'width': w, 'height': h, 'duration_s': d,
                     'licenca': lic, 'credito': cred, 'pagina': pag, 'mostra': mostra}
    write(root / 'acervo.json', acervo)


def etapa_revisao(root):
    """Vision review is an EXTERNAL interface (unavailable): synthetic decisions, marked."""
    ev = read(root / 'evidencias.json'); acervo = read(root / 'acervo.json')
    tri, cov = [], []
    k = 0
    for ci, ch in enumerate(ev):
        for ai, refs in enumerate(ch):
            for r in refs:
                k += 1; nid = f'n{k:02d}'; base, _, t = r.partition('@'); a = acervo[base]
                if a.get('estado'):
                    continue
                n = {'id': nid, 'fatos': [f'c{ci}a{ai}'], 'mostrar': a['mostra'], 'sujeito': a['mostra'][:60], 'evidencia_visual': 'estatica',
                     'papel_visual': 'contexto', 'exigir_evidencia_direta': True, 'necessidade': 'registro'}
                c = {'fonte': 'commons', 'source_id': r, 'tipo': a['tipo'], 'pagina': a['pagina'], 'credito': a['credito'], 'licenca': a['licenca'],
                     'local_source': a['arquivo'], 'aquisicao': {'sha256': a['sha256'], 'width': a['width'], 'height': a['height'], 'duration_s': a['duration_s']},
                     'decisao': {'estado': 'PERTINENTE_PRIVADO', 'necessidade_id': nid, 'revisao_id': 'sintetica-' + nid, 'publicar': False, 'direitos_aprovados': False,
                                 'origem': 'REVISAO_SINTETICA_OFFLINE'}}
                if a['tipo'] == 'video':
                    c['selecao_janela'] = {'source_in_seconds': float(t or 0), 'duracao_s': JANELA}
                tri.append(n)
                cov.append({'necessidade_id': nid, 'estado': 'CANDIDATO_PRIVADO_REVISADO', 'selecionado': ['commons', r], 'rodadas': [{'pesquisa': {'candidatos': [c]}}]})
    write(root / 'revisao.json', {'publish': False, 'triagem': tri, 'cobertura': cov, 'revisao_visual': 'SINTETICA_OFFLINE'})


def _case(root):
    b = read(root / 'brief.json'); rev = read(root / 'revisao.json')
    by = {}
    for n in rev['triagem']:
        by.setdefault(n['fatos'][0], []).append(n['id'])
    chapters = []
    for ci, ch in enumerate(b['capitulos']):
        claims = [{'unit': f'c{ci}a{ai}', 'text': a['texto'], 'needs': by.get(f'c{ci}a{ai}', [])} for ai, a in enumerate(ch['afirmacoes'])]
        chapters.append({'title': ch['titulo'], 'speech': ' '.join(a['texto'] for a in ch['afirmacoes']), 'needs': [i for c in claims for i in c['needs']], 'claims': claims})
    return {'id': 'prova-offline', 'tema': b['tema'], 'chapters': chapters, 'fatos': [{'id': f"c{ci}a{ai}", 'texto': a['texto'], 'fonte': a['fonte']} for ci, ch in enumerate(b['capitulos']) for ai, a in enumerate(ch['afirmacoes'])],
            'composicao_documental': 'PRIVATE_V4'}


def _cobertura(root):
    from src.v4.formatos import ponte_cobertura_filme as P
    return P.preparar_cobertura(read(root / 'revisao.json'), _case(root), minimo_s=60)


def etapa_cobertura(root):
    chosen, gate = _cobertura(root)
    write(root / 'cobertura.json', {'pronto': gate['pronto_para_tts'], 'capacidade_s': gate['capacidade_s'], 'lacunas': gate['lacunas'],
                                    'planejamento_global': gate.get('planejamento_global'), 'escolhidos': sorted(chosen)})
    if not gate['pronto_para_tts']:
        raise RuntimeError('E405-PROVA-COBERTURA ' + json.dumps(gate['lacunas'])[:400])


def etapa_narracao(root):
    """SYNTHETIC audio (no TTS available offline): one tonal pulse per word at a
    fixed pace; word times are exact for this signal. NOT a voice."""
    b = read(root / 'brief.json'); sr = 48000; words = []; t = 0.0
    for ch in b['capitulos']:
        for a in ch['afirmacoes']:
            ws = a['texto'].split(); slot = 1 / TAXA_FALA
            for w in ws:
                words.append({'w': w, 's': round(t, 3), 'e': round(t + .82 * slot, 3), 'hl': any(c.isdigit() for c in w)}); t += slot
    total = math.ceil(t * 30) / 30
    sig = np.zeros(int(total * sr), dtype=np.float32)
    for k, w in enumerate(words):
        a, e = int(w['s'] * sr), int(w['e'] * sr); n = e - a; tt = np.arange(n) / sr
        env = np.sin(np.pi * np.arange(n) / n) ** 2
        sig[a:e] += .22 * env * np.sin(2 * np.pi * (150 + 25 * (k % 4)) * tt)
    pcm = (np.clip(sig, -1, 1) * 32767).astype('<i2').tobytes()
    with wave.open(str(root / 'narracao48k.wav'), 'wb') as f:
        f.setnchannels(1); f.setsampwidth(2); f.setframerate(sr); f.writeframes(pcm)
    write(root / 'narracao.json', {'origem': 'AUDIO_SINTETICO_OFFLINE_SEM_VOZ', 'audio_sha256': sha(root / 'narracao48k.wav'), 'duration_s': total, 'words': words, 'publish': False})


def etapa_plano(root):
    from src.v4.formatos import ponte_cobertura_filme as P, filme_editorial as F, replanejamento_temporal_e405 as RT
    chosen, gate = _cobertura(root); case = _case(root)
    nar = read(root / 'narracao.json'); words = nar['words']
    ends, i = [], 0
    for ch in case['chapters']:
        i += len(ch['speech'].split()); ends.append(round(words[i - 1]['e'] * 30) if i < len(words) else math.ceil(nar['duration_s'] * 30))
    ends[-1] = round(nar['duration_s'] * 30)
    adjusted, temporal = RT.fronteiras_capitulos(case, chosen, ends)
    write(root / 'replanejamento-temporal.json', temporal)
    if adjusted is None:
        raise RuntimeError('E405-PROVA-TEMPO ' + json.dumps(temporal['capitulos'])[:300])
    subs, sync = RT.subdivisoes_por_afirmacao(case, chosen, ends, words, imagem_ends=adjusted)
    write(root / 'sincronia-afirmacoes.json', sync)
    if sync['status'] != 'SINCRONIZADO':
        raise RuntimeError('E405-PROVA-SINCRONIA')
    plan = P.plano(case, chosen, adjusted, subdivisoes=subs)
    # Same bytes (SHA-verified) as the reviewed staged copy: point the composition
    # to the versioned original, which the private-proof preflight explicitly allows.
    originais = {a['sha256']: a['original'] for a in read(root / 'acervo.json').values() if a.get('sha256')}
    for m in plan['media'].values():
        o = originais.get(m['expected_sha256'])
        if o and sha(REPO / o) == m['expected_sha256']:
            m['local_source'] = o
    check = F.avaliar(plan)
    write(root / 'preflight.json', check)
    if not check['pronto']:
        raise RuntimeError('E405-PROVA-PREFLIGHT ' + json.dumps(check['bloqueios'])[:400])
    write(root / 'plano.json', plan)


def etapa_composicao(root):
    from src.v4.formatos import filme_editorial as F, diretor_visual_e202 as D, legenda_sync as LS
    PUBLIC = REPO / 'motor4/remotion/public'
    plan = read(root / 'plano.json')
    result = F.preparar(plan, root / 'documental', PUBLIC)
    props = read(result['props']); props['private_review_only'] = True; props['documentary_text_probe'] = True
    shutil.copyfile(root / 'documental/identidade-documental.json', root / 'identidade-documental.json')
    nar = read(root / 'narracao.json'); words = nar['words']; groups = []
    for g in LS.grupos(words, maximo=3):
        ws = words[g['i0']:g['i0'] + g['n']]; a = max(0, g['ini']); b = min(nar['duration_s'], g['fim'])
        if groups:
            a = max(a, groups[-1]['end'])
        if b > a:
            groups.append({'start': a, 'end': b, 'words': [{'w': w['w'], 'hl': w['hl']} for w in ws]})
    asset = 'e202/' + nar['audio_sha256'] + '.wav'
    (PUBLIC / 'e202').mkdir(exist_ok=True); shutil.copyfile(root / 'narracao48k.wav', PUBLIC / asset)
    props = D.anexar_audio_documental(props, asset, groups, PUBLIC, 'FRASES_MEDIDAS_LAB')
    write(root / 'props.json', props)
    (root / 'filme.mp4').unlink(missing_ok=True)
    import os
    env = {**os.environ}
    env.setdefault('REMOTION_CHROME', next((c for c in ('/usr/bin/google-chrome', '/usr/bin/chromium') if Path(c).exists()), ''))
    subprocess.run(['node', 'scripts/qa_clean_compositor_e4022.mjs', str(root.resolve()), 'filme.mp4', '0.5'], cwd=REPO / 'motor4', check=True, timeout=3000, env=env)


def etapa_fiscal(root):
    from src.v4.formatos.aderencia_motor_e405 import fiscalizar_cenas
    props = read(root / 'props.json')
    q = json.loads(subprocess.check_output(['ffprobe', '-v', 'error', '-show_streams', '-show_format', '-of', 'json', str(root / 'filme.mp4')]))
    v = next(s for s in q['streams'] if s['codec_type'] == 'video')
    qa = {'duration': props['duracao'], 'shots': len(props['shots']), 'video_sha256': sha(root / 'filme.mp4'), 'props_sha256': sha(root / 'props.json'),
          'width': v['width'], 'height': v['height'], 'probe_duration': float(q['format']['duration']),
          'has_audio': any(s['codec_type'] == 'audio' for s in q['streams']), 'publish': False, 'visual_approval': 'PENDING', 'voice_approval': 'PENDING'}
    probes = [read(root / n) if (root / n).is_file() else [] for n in ('text-probe.json', 'detail-probe.json', 'chart-probe.json', 'chart-context-probe.json')]
    ader = fiscalizar_cenas(props, read(root / 'identidade-documental.json'), *probes)
    write(root / 'aderencia-cenas.json', ader)
    qa.update(adherence_status=ader['status'], adherence_sha256=sha(root / 'aderencia-cenas.json'))
    write(root / 'qa.json', qa)
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', str(root / 'filme.mp4'), '-vf', 'fps=1/3,scale=216:384,tile=7x3', '-frames:v', '1', str(root / 'contato.jpg')], check=True)
    r = subprocess.run([sys.executable, '-m', 'scripts.qa_deterministico_e405', str(root)], cwd=REPO, capture_output=True, text=True)
    write(root / 'fiscal-resumo.json', {'aderencia': ader['status'], 'deterministico': read(root / 'qa-deterministico.json')['status'], 'saida': r.stdout[-300:]})


def executar(work, cofre=None, *, etapas_ate=None):
    from src.v4.operacao_e405 import Orquestrador
    from src.v4.checkpoint_incremental_e405 import ObjetosPersistentes, TransporteLocal
    work = Path(work).resolve(); root = work / 'stage_documental' / 'prova'
    import os
    os.chdir(work)
    obj = ObjetosPersistentes(TransporteLocal(cofre)) if cofre else None
    if obj and not (root / 'orquestracao.json').exists():
        obj.restaurar(root)  # P16: total loss of local dir -> rebuild from persisted objects
    o = Orquestrador(root, persistir=obj.put if obj else None)
    plano = [
        ('brief', lambda: etapa_brief(root), dict(parametros=read(BRIEF), saidas=('brief.json', 'evidencias.json'))),
        ('acervo', lambda: etapa_acervo(root), dict(insumos=('evidencias.json',), saidas=('acervo.json',))),
        ('revisao_visual', lambda: etapa_revisao(root), dict(insumos=('evidencias.json', 'acervo.json'), saidas=('revisao.json',))),
        ('cobertura', lambda: etapa_cobertura(root), dict(insumos=('brief.json', 'revisao.json', 'acervo.json'), saidas=('cobertura.json',))),
        ('narracao', lambda: etapa_narracao(root), dict(insumos=('brief.json',), saidas=('narracao48k.wav', 'narracao.json'))),
        ('plano', lambda: etapa_plano(root), dict(insumos=('cobertura.json', 'narracao.json', 'revisao.json'), saidas=('plano.json', 'sincronia-afirmacoes.json', 'replanejamento-temporal.json', 'preflight.json'))),
        ('composicao', lambda: etapa_composicao(root), dict(insumos=('plano.json', 'narracao48k.wav'), saidas=('props.json', 'filme.mp4', 'identidade-documental.json'), contrato='filme_editorial')),
        ('fiscal', lambda: etapa_fiscal(root), dict(insumos=('filme.mp4', 'props.json'), saidas=('qa.json', 'qa-deterministico.json', 'aderencia-cenas.json', 'contato.jpg', 'fiscal-resumo.json'))),
    ]
    for nome, fn, kw in plano:
        o.etapa(nome, fn, **kw)
        if etapas_ate == nome:
            break
    return o


if __name__ == '__main__':
    a = sys.argv[1:]
    cofre = a[a.index('--cofre') + 1] if '--cofre' in a else None
    o = executar(a[0], cofre)
    print(json.dumps(o.execucoes))
