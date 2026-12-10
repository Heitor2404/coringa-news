"""E406: resume the declared vault progress and seed declared originals.

Driven only by the authorized declarative launch request (v2). For the case of
this job it (1) restores the acquisition journal, its packages and auxiliary
states from the EXACT release/tag of the declared run (never old stages,
authorizations or receipts), checking the brief identity; (2) downloads each
declared original and its receipt by exact asset id and digest from the
private vault, re-verifies bytes and the individual licence receipt, and
inserts it into the journal unless its SHA is already there. Zero requests to
any origin; nothing is approved. A sanitized summary is printed.
"""
import json
import os
import shutil
import subprocess
import tempfile
from pathlib import Path

from scripts.qa_recuperar_cofre_e405 import LeituraExata, TransporteHistorico, read, C
from scripts.portao_validacao_privada_e405 import launch_proof, struct_path, validar_pedido_v2, STRUCT_BRANCH, ROOT
from src.v4.checkpoint_incremental_e405 import ObjetosPersistentes
from src.v4.aquisicao_dirigida_e405 import PersistenciaAquisicao
from src.v4 import semeadura_originais_e406 as S


def _slug(case):
    return case.replace('_', '-')


def localizar_por_tag(client, tag, paginas=5):
    """Release id not known when the request was written (produced by the
    previous run): exactly one private draft with that exact tag, else stop."""
    achados = []
    for page in range(1, paginas + 1):
        rows = client.get(f'/repos/{C.REPO}/releases?per_page=100&page={page}')
        if not isinstance(rows, list):
            raise ValueError('E406-RETOMADA-LISTA')
        achados += [r for r in rows if r.get('tag_name') == tag]
        if len(rows) < 100:
            break
    if len(achados) != 1 or achados[0].get('draft') is not True:
        raise ValueError('E406-RETOMADA-TAG-NAO-UNICA')
    return achados[0]


def coletar_nativos(client, case, prog, old, stage, attempt=1):
    """E406: every native clip of this case that PASSED the independent pixel
    review in ANY earlier run (newest first), from its private archive or the
    run's persisted objects, re-verified by bytes; written as
    nativos-reutilizaveis-e406.json. Failed/blocked attempts are never reused."""
    import re
    from src.v4 import reuso_nativos_e406 as NR
    itens, vistos = [], set()

    def aceitar(proof, fonte_clip):
        p = (proof or {}).get('packet') or {}
        need = p.get('necessidade_id')
        if not need or need in vistos or ((proof.get('visual_review') or {}).get('status') != 'PASS'):
            return
        dst = Path(str(p.get('local_source') or ''))
        if dst.is_absolute() or not dst.as_posix().startswith('stage_documental/e254/complementos-autonomos/'):
            return
        dst.parent.mkdir(parents=True, exist_ok=True)
        if not dst.is_file():
            fonte_clip(dst)
        try:
            entry = NR.validar_prova(proof, p, dst)
        except (ValueError, OSError) as exc:
            print('E406 NATIVO NAO REUTILIZAVEL', need, str(exc), flush=True)
            return
        vistos.add(need)
        itens.append({'packet': p, 'entry': entry, 'proof': proof})

    # 1) persisted objects of the resumed run (includes recovery-pass natives)
    base = Path(old) / 'complementos-autonomos'
    for pr in sorted(base.glob('*/proof.json')) if base.is_dir() else []:
        clip = pr.parent / 'portrait.mp4'
        aceitar(json.loads(pr.read_text()), lambda dst, clip=clip: shutil.copyfile(clip, dst) if clip.is_file() and clip.resolve() != dst.resolve() else None)
    # 1b) packets in the run's canonical stage output whose proof was not archived
    ev = Path(old) / 'entregas_verificadas.json'
    if ev.is_file():
        for p in json.loads(ev.read_text()).get('complementos_revisados') or []:
            need = p.get('necessidade_id')
            if not str(p.get('renderer', '')).startswith('native_e405_') or need in vistos:
                continue
            dst = Path(str(p.get('local_source') or ''))
            src = Path(old).parents[1] / dst
            if dst.is_absolute() or not dst.as_posix().startswith('stage_documental/e254/complementos-autonomos/'):
                continue
            dst.parent.mkdir(parents=True, exist_ok=True)
            if src.is_file() and not dst.is_file():
                shutil.copyfile(src, dst)
            try:
                entry = NR.entrada_de_pacote(p, dst, prog['run_id'])
            except (ValueError, OSError, subprocess.SubprocessError) as exc:
                print('E406 NATIVO NAO REUTILIZAVEL', need, str(exc), flush=True)
                continue
            vistos.add(need)
            itens.append({'packet': p, 'entry': entry, 'proof': None, 'origem': 'ENTREGA_CANONICA_PERSISTIDA'})
    # 2) private native archives of every earlier run of this case
    pat = re.compile(r'review-e405-native-' + re.escape(_slug(case)) + r'-(.+)-(\d+)-(\d+)')
    rels = []
    for page in range(1, 11):
        rows = client.get(f'/repos/{C.REPO}/releases?per_page=100&page={page}')
        if not isinstance(rows, list):
            break
        rels += [(int(m.group(2)), r) for r in rows if r.get('draft') is True and (m := pat.fullmatch(str(r.get('tag_name') or '')))]
        if len(rows) < 100:
            break
    for _, rel in sorted(rels, key=lambda x: -x[0]):
        t = TransporteHistorico(client, rel, rel['tag_name'])
        if 'proof.json' not in t.assets or 'portrait.mp4' not in t.assets:
            continue
        with tempfile.TemporaryDirectory() as d:
            proof = json.loads(t.baixar('proof.json', Path(d) / 'proof.json').read_text())
        aceitar(proof, lambda dst, t=t: t.baixar('portrait.mp4', dst))
    (stage / 'nativos-reutilizaveis-e406.json').write_text(json.dumps({'schema': NR.SCHEMA, 'publicar': False, 'itens': itens}, ensure_ascii=False, indent=2))
    return len(itens)


def brief_compativel(client, commit, prior, op, *, repo='Heitor2404/coringa-news'):
    """E406 elastic script: a brief that changed ONLY by its reserve (facts the
    director may add or drop, never central) keeps every journaled review
    valid: the base facts, needs and policy must be identical. The previous
    spec is read at the exact commit of the resumed run and bound to the
    recorded SHA-256; anything else stops the resumption."""
    import base64
    import hashlib
    from src.v4.formatos import roteiro_elastico_e406 as RL
    if not isinstance(commit, str) or not commit or not all(ch in '0123456789abcdef' for ch in commit):
        raise ValueError('E406-RETOMADA-BRIEF')
    path = f"/repos/{repo}/contents/{op['spec']}?ref={commit}"
    try:
        doc = client.get(path)
    except Exception:
        import requests   # public repository: same content without the vault credential
        r = requests.get('https://api.github.com' + path, headers={'Accept': 'application/vnd.github+json'}, timeout=(10, 60))
        if r.status_code != 200:
            raise ValueError('E406-RETOMADA-BRIEF-ANTERIOR')
        doc = r.json()
    raw = base64.b64decode(doc.get('content') or '')
    if hashlib.sha256(raw).hexdigest() != prior.get('spec_sha256'):
        raise ValueError('E406-RETOMADA-BRIEF-ANTERIOR')
    antigo = next((c for c in json.loads(raw)['cases'] if c['id'] == op['case_id']), None)
    novo = next((c for c in json.loads((ROOT / op['spec']).read_text())['cases'] if c['id'] == op['case_id']), None)
    if antigo is None or novo is None:
        raise ValueError('E406-RETOMADA-BRIEF')
    if antigo == novo:
        return 'CASO_IDENTICO_OUTROS_CASOS_ALTERADOS'
    RL.validar(novo)
    if RL.sem_reserva(antigo) == RL.sem_reserva(novo):
        return 'AMPLIADO_SOMENTE_NA_RESERVA'
    # E407: rewritten facts/needs keep the journal of everything else; only
    # the reviews of the changed needs are dropped (re-reviewed).
    mud = RL.necessidades_alteradas(antigo, novo)
    if mud is None:
        raise ValueError('E406-RETOMADA-BRIEF')
    return {'estado': 'NECESSIDADES_ALTERADAS', 'necessidades': mud, 'fatos': RL.fatos_alterados(antigo, novo)}


def restaurar_diario(client, case, prog, stage, op):
    tag = f"review-objetos-e405-rota-{_slug(case)}-{prog['run_id']}-{prog['commit']}"
    if prog['release_id']:
        rel = client.get(f"/repos/{C.REPO}/releases/{prog['release_id']}")
        if rel.get('id') != prog['release_id']:
            raise ValueError('E406-RETOMADA-RELEASE')
    else:
        rel = localizar_por_tag(client, tag)
    transport = TransporteHistorico(client, rel, tag)
    with tempfile.TemporaryDirectory() as d:
        root = Path(d); old = root / 'stage_documental/e254'
        atlas_old = root / 'stage_atlas/e405-integral' / case
        obj = ObjetosPersistentes(transport, raiz=root, limites=[old, atlas_old])
        selected = {k: v for k, v in obj.mapa.items() if k == 'stage_documental/e254/operacao.json'
                    or k.startswith('stage_documental/e254/' + PersistenciaAquisicao.DIR + '/')
                    # E406: reviewed native complements of that run (reused, not regenerated)
                    or k == 'stage_documental/e254/entregas_verificadas.json'
                    or k == 'stage_documental/e254/complementos-derivados-e406.json'
                    or k.startswith('stage_documental/e254/complementos-autonomos/')
                    # E407: verified ATLAS clips of that run (reused when the review is identical)
                    or k.startswith('stage_atlas/e405-integral/' + case + '/')
                    # E407: factual documents already fetched from the network
                    # (SHA-bound, reused by AcervoDocumental; no refetch/timeout risk)
                    or k.startswith('stage_documental/e254/documentos-factuais/')
                    # E407: the recorded narration and its measured words; the
                    # canonical flow re-measures/re-checks it against the CURRENT
                    # script and only then reuses it (no TTS for a visual change)
                    or k in ('stage_documental/e254/narracao48k-raw.wav', 'stage_documental/e254/narracao-palavras-medidas.json',
                             'stage_documental/e254/duracoes-medidas-e407.json')}
        obj._carregar = lambda: selected
        obj.mapa = selected
        obj.restaurar(root)
        if obj.invalidos:
            raise ValueError('E406-RETOMADA-MANIFESTO')
        prior = read(old / 'operacao.json')
        if any(prior.get(k) != op.get(k) for k in ('case_id', 'spec', 'publish')):
            raise ValueError('E406-RETOMADA-BRIEF')
        brief = 'IDENTICO'
        if prior.get('spec_sha256') != op.get('spec_sha256'):
            brief = brief_compativel(client, prog['commit'], prior, op)
        src = old / PersistenciaAquisicao.DIR; dst = stage / PersistenciaAquisicao.DIR
        journal = read(src / 'progresso.json')
        if journal.get('schema') != PersistenciaAquisicao.SCHEMA or journal.get('publicar') is not False or dst.exists():
            raise ValueError('E406-RETOMADA-DIARIO')
        shutil.copytree(src, dst)
        if isinstance(brief, dict):
            mud = set(brief['necessidades'])
            # dynamic needs derived from a rewritten fact are stale (their
            # sentence no longer exists): dropped with their journal entries
            fdyn = dst / 'estado-necessidades-dinamicas.json'
            if fdyn.is_file():
                dyn = read(fdyn); fm = set(brief.get('fatos') or [])
                velhas = {n['id'] for n in dyn.get('necessidades') or [] if set(n.get('fatos') or []) & fm}
                if velhas:
                    dyn['necessidades'] = [n for n in dyn['necessidades'] if n['id'] not in velhas]
                    for k in ('review_units', 'complement_units'):
                        dyn[k] = {i: u for i, u in (dyn.get(k) or {}).items() if i not in velhas}
                    fdyn.write_text(json.dumps(dyn, ensure_ascii=False, indent=1))
                    mud |= velhas
            j = read(dst / 'progresso.json')
            antes = len(j.get('concluidas') or {})
            j['concluidas'] = {k: v for k, v in (j.get('concluidas') or {}).items() if k.split('|', 1)[0] not in mud and (v or {}).get('necessidade_id') not in mud}
            (dst / 'progresso.json').write_text(json.dumps(j, ensure_ascii=False, indent=1))
            brief = {**brief, 'revisoes_descartadas': antes - len(j['concluidas'])}
        nativos = coletar_nativos(client, case, prog, old, stage)
        # E407: ATLAS clips + their planning/proof, revalidated against the
        # current review before reuse (entregas_integral_e405.map_producer).
        mapas = 0
        if atlas_old.is_dir():
            dst_atlas = ROOT / 'stage_atlas/e405-integral' / case
            for f in atlas_old.rglob('*'):
                if f.is_file():
                    alvo = dst_atlas / f.relative_to(atlas_old)
                    if not alvo.exists():
                        alvo.parent.mkdir(parents=True, exist_ok=True); shutil.copyfile(f, alvo); mapas += f.name == 'mapa.mp4'
        docs = 0
        if (old / 'documentos-factuais').is_dir() and not (stage / 'documentos-factuais').exists():
            shutil.copytree(old / 'documentos-factuais', stage / 'documentos-factuais')
            docs = sum(1 for _ in (stage / 'documentos-factuais').glob('*.texto.txt'))
        # E407: blocked native attempts of the same inputs (not re-tried blindly)
        bloqueios = 0
        for b in (old / 'complementos-autonomos').glob('*/blocked.json') if (old / 'complementos-autonomos').is_dir() else []:
            alvo = stage / 'complementos-autonomos' / b.parent.name / 'bloqueio-anterior.json'
            alvo.parent.mkdir(parents=True, exist_ok=True); shutil.copyfile(b, alvo); bloqueios += 1
        voz_prev = 0
        if (old / 'narracao48k-raw.wav').is_file():
            (stage / 'voz-preservada').mkdir(exist_ok=True)
            for n in ('narracao48k-raw.wav', 'narracao-palavras-medidas.json', 'duracoes-medidas-e407.json'):
                if (old / n).is_file():
                    shutil.copyfile(old / n, stage / 'voz-preservada' / n); voz_prev += 1
        der = old / 'complementos-derivados-e406.json'
        if der.is_file():
            # obligations derived by the previous run's planner (re-validated on use)
            shutil.copyfile(der, stage / 'complementos-derivados-e406.json')
        return {'brief': brief, 'nativos_reutilizaveis': nativos, 'mapas_restaurados': mapas, 'documentos_factuais_restaurados': docs, 'bloqueios_nativos_restaurados': bloqueios, 'voz_preservada_restaurada': voz_prev, 'tag': tag, 'release_id': rel['id'], 'revisoes': len(journal.get('concluidas') or []),
                'pacotes': sum((p / 'index.json').is_file() for p in (dst / 'pacotes').glob('*'))}


def semear(client, rows, stage):
    dst = stage / PersistenciaAquisicao.DIR
    out = []
    for x in rows:
        rel = client.get(f"/repos/{C.REPO}/releases/{x['release_id']}")
        if rel.get('id') != x['release_id']:
            raise ValueError('E406-SEMEADURA-RELEASE')
        t = TransporteHistorico(client, rel, x['tag'])
        byid = {a['id']: (n, a) for n, a in t.assets.items()}
        with tempfile.TemporaryDirectory() as d:
            work = Path(d)
            files = {}
            for k in ('video', 'receipt'):
                name, a = byid.get(x[k + '_asset_id'], (None, None))
                if a is None or a.get('digest') != 'sha256:' + x[k + '_sha256']:
                    raise ValueError('E406-SEMEADURA-IDENTIDADE')
                files[k] = t.baixar(name, work / ('original.mp4' if k == 'video' else 'recibo.json'))
            receipt = json.loads(files['receipt'].read_text())
            if receipt.get('sha256') != x['video_sha256']:
                raise ValueError('E406-SEMEADURA-RECIBO')
            # Scratch library outside the stage; only the verified package enters the journal.
            r = S.inserir_no_diario(dst, files['video'], receipt, work / 'pacote')
        out.append({**r, 'release_id': x['release_id'], 'video_asset_id': x['video_asset_id']})
    return out


def restaurar_medicao(client, case, med, stage):
    """E407: words/durations MEASURED on the preserved narration by another
    (measurement) run. Accepted only for the very same WAV (SHA-256 recorded in
    the measurement) and copied next to it in voz-preservada."""
    import hashlib
    tag = f"review-objetos-e405-rota-{_slug(case)}-{med['run_id']}-{med['commit']}"
    rel = localizar_por_tag(client, tag)
    nomes = ('narracao-palavras-medidas.json', 'duracoes-medidas-e407.json')
    with tempfile.TemporaryDirectory() as d:
        root = Path(d); old = root / 'stage_documental/e254'
        obj = ObjetosPersistentes(TransporteHistorico(client, rel, tag), raiz=root, limites=[old])
        sel = {k: v for k, v in obj.mapa.items() if k in {'stage_documental/e254/' + n for n in nomes}}
        obj._carregar = lambda: sel
        obj.mapa = sel
        obj.restaurar(root)
        if obj.invalidos or len(sel) != len(nomes):
            raise ValueError('E407-MEDICAO-OBJETOS')
        wav = stage / 'voz-preservada' / 'narracao48k-raw.wav'
        pal = json.loads((old / nomes[0]).read_text())
        if not wav.is_file() or pal.get('audio_sha256') != hashlib.sha256(wav.read_bytes()).hexdigest():
            raise ValueError('E407-MEDICAO-DE-OUTRO-AUDIO')
        for n in nomes:
            shutil.copyfile(old / n, stage / 'voz-preservada' / n)
    return {'run_id': med['run_id'], 'arquivos': list(nomes), 'audio_sha256': pal['audio_sha256'][:16]}


def main():
    if os.environ.get('GITHUB_REF') != 'refs/heads/' + STRUCT_BRANCH:
        raise ValueError('E406-RETOMADA-REF')
    launch = launch_proof(os.environ)
    doc = validar_pedido_v2(json.loads((ROOT / struct_path(launch)).read_text()))
    case = os.environ['E405_CASE']
    stage = Path('stage_documental/e254').resolve()
    op = read(stage / 'operacao.json')
    if op.get('case_id') != case or op.get('publish') is not False:
        raise ValueError('E406-RETOMADA-OPERACAO')
    summary = {'schema': 'coringa.e406.retomada.v1', 'case': case, 'request': launch, 'publish': False, 'origin_requests': 0}
    prog = doc['progresso'].get(case)
    if prog is None:
        summary['status'] = 'SEM_PROGRESSO_DECLARADO'
    else:
        client = LeituraExata()
        meta = client.get('/repos/' + C.REPO)
        if meta.get('private') is not True or meta.get('id') != 1454059520:
            raise ValueError('COFRE_PRIVADO_NAO_CONFIRMADO')
        summary['diario'] = restaurar_diario(client, case, prog, stage, op)
        summary['originais'] = semear(client, doc['originais'].get(case, []), stage)
        if (doc.get('medicoes') or {}).get(case):
            summary['medicao'] = restaurar_medicao(client, case, doc['medicoes'][case], stage)
        summary['status'] = 'RETOMADA_COM_DIARIO'
    (stage / 'retomada-e406.json').write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding='utf8')
    print('E406 RETOMADA ' + json.dumps(summary, ensure_ascii=False), flush=True)


if __name__ == '__main__':
    main()
