"""Receive an exact private E444 editorial archive and re-run the canonical
prevoice gates independently of Claude. No acquisition, voice or publication.
The archive's claimed ready state is never sufficient by itself.
"""
from __future__ import annotations
import argparse, hashlib, json, math, os, re, shutil, stat, tempfile, zipfile
from pathlib import Path

TAG = re.compile(r'review-e426-[a-z0-9-]+-[0-9]+-[0-9]+')
MAX_BYTES = 2_000_000_000
MAX_FILES = 10_000

def digest(path):
    with Path(path).open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()

def read(p):
    return json.loads(Path(p).read_text(encoding='utf8'))

def write(p, row):
    p = Path(p)
    p.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(mode='w', encoding='utf8', dir=p.parent, delete=False) as f:
        json.dump(row, f, ensure_ascii=False, indent=2)
        tmp = Path(f.name)
    try:
        os.replace(tmp, p)
    finally:
        tmp.unlink(missing_ok=True)

def unpack(archive, dest):
    """Never execute archive files or permit path traversal, links or zip bombs."""
    dest = Path(dest)
    if dest.exists() or dest.is_symlink():
        raise ValueError('E445_HANDOFF_DESTINATION_EXISTS')
    dest.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(archive) as z, tempfile.TemporaryDirectory(dir=dest.parent) as tmp:
        base = Path(tmp) / 'payload'
        base.mkdir()
        items = z.infolist()
        if len(items) > MAX_FILES or sum(x.file_size for x in items) > MAX_BYTES:
            raise ValueError('E445_HANDOFF_ARCHIVE_LIMIT')
        seen = set()
        for x in items:
            name = x.filename
            p = Path(name)
            mode = stat.S_IFMT(x.external_attr >> 16)
            if (not p.parts or p.is_absolute() or '..' in p.parts or '\\' in name
                    or any(':' in component for component in p.parts)
                    or mode not in (0, stat.S_IFREG, stat.S_IFDIR)):
                raise ValueError('E445_HANDOFF_ARCHIVE_PATH')
            target = base / p
            normalized = p.as_posix()
            if normalized in seen:
                raise ValueError('E445_HANDOFF_ARCHIVE_DUPLICATE')
            seen.add(normalized)
            if x.is_dir():
                target.mkdir(parents=True, exist_ok=True)
            else:
                target.parent.mkdir(parents=True, exist_ok=True)
                with z.open(x) as source, target.open('xb') as out:
                    shutil.copyfileobj(source, out, length=1024*1024)
        os.rename(base, dest)

def metadata_hashes(payload):
    return {n:digest(Path(payload)/n) for n in ('estado.json','caso.json','estagio/revisao.json')
            if (Path(payload)/n).is_file() and not (Path(payload)/n).is_symlink()}

def receive(archive, root, expected_sha256=None):
    root = Path(root)
    sha = digest(archive)
    if expected_sha256 is not None and sha != expected_sha256:
        raise ValueError('E445_HANDOFF_ARCHIVE_HASH')
    payload = root / 'payload'
    receipt = root / 'archive.json'
    if payload.exists():
        if (not receipt.is_file() or read(receipt).get('archive_sha256') != sha
                or read(receipt).get('metadata_sha256') != metadata_hashes(payload)):
            raise ValueError('E445_HANDOFF_ARCHIVE_CONFLICT')
    else:
        unpack(archive, payload)
        write(receipt, {'publish': False, 'archive_sha256': sha, 'metadata_sha256':metadata_hashes(payload)})
    return payload

def scope(payload):
    payload = Path(payload)
    state = read(payload/'estado.json')
    review = read(payload/'estagio/revisao.json')
    case = read(payload/'caso.json')
    if (not isinstance(state, dict) or state.get('estado') not in
        ('BLOQUEADO', 'PRONTO_PARA_VOZ_APROVADA') or state.get('publish') is True
        or state.get('publicar') is not False or state.get('custo_usd') != 0
        or not isinstance(case,dict) or not case.get('id')
        or review.get('case',{}).get('id') != case['id']
        or state.get('caso') != case['id']
        or not (payload/'estagio/originais').is_dir()):
        raise ValueError('E445_HANDOFF_SCOPE')
    return state, review, case

def decision(state, prepared, gate, editorial):
    cap = gate.get('capacidade_s',0)
    duration = prepared.get('duration_s',0)
    number = lambda x: isinstance(x,(int,float)) and not isinstance(x,bool) and math.isfinite(x)
    ready = (state['estado'] == 'PRONTO_PARA_VOZ_APROVADA'
             and gate.get('pronto_para_tts') is True and prepared.get('full') is True
             and prepared.get('tela_aprovada') is True
             and number(cap) and cap > 60 and number(duration) and duration > 60
             and not editorial.get('missing_core_units'))
    return {'status': 'READY_FOR_CANONICAL_VOICE_HANDOFF' if ready else 'BLOCKED_CANONICAL_PREFLIGHT',
            'publish': False, 'commercial_approval': False, 'voice_generated': False,
            'coverage_credit': False, 'cost_usd': 0, 'claude_status': state['estado'],
            'capacity_s': cap, 'prepared_duration_s': duration,
            'missing_core_units': editorial.get('missing_core_units') or [],
            'lacunas': gate.get('lacunas') or [], 'screen_pass': prepared.get('tela_aprovada') is True,
            'reason': editorial.get('reason') or gate.get('motivo')}

def preflight(payload, out, *, store=None, runner=None):
    state, review, case = scope(payload)
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    # No render of an incomplete film; the approved source/ROI gates are
    # independently reapplied by E413 -> canonical E412/E405.
    if runner is None:
        from scripts.e413_consolidar import executar
        runner = executar
    report = runner(Path(payload)/'estagio', out/'canonical', store=store, rede=False, render=False)
    gate = read(out/'canonical/strict-gate.json')
    editorial = read(out/'canonical/editorial.json')
    result = decision(state, report, gate, editorial)
    result.update(case_id=case['id'], input_review_sha256=digest(Path(payload)/'estagio/revisao.json'),
                  gate_sha256=digest(out/'canonical/strict-gate.json'),
                  editorial_sha256=digest(out/'canonical/editorial.json'))
    plan = out/'canonical/plano.json'
    if plan.is_file():
        result['plan_sha256'] = digest(plan)
    write(out/'handoff.json', result)
    return result

def restore(tag, root):
    if not TAG.fullmatch(tag):
        raise ValueError('E445_HANDOFF_TAG')
    from scripts.restaurar_geometria_e436 import transport
    root = Path(root)
    root.mkdir(parents=True, exist_ok=True)
    archive = root/'estagio.zip'
    binding = root/'source-tag.json'
    if archive.exists():
        if not binding.is_file() or read(binding).get('tag') != tag or read(binding).get('archive_sha256') != digest(archive):
            raise ValueError('E445_HANDOFF_TAG_CONFLICT')
    else:
        t = transport(tag)  # existing verified private cofre transport
        if not t.existe('estagio.zip'):
            raise ValueError('E445_HANDOFF_ARCHIVE_MISSING')
        t.baixar('estagio.zip', archive)
        write(binding,{'tag':tag,'archive_sha256':digest(archive),'publish':False})
    return receive(archive,root)

def main():
    p=argparse.ArgumentParser()
    group=p.add_mutually_exclusive_group(required=True)
    group.add_argument('--archive',type=Path)
    group.add_argument('--tag')
    p.add_argument('--root',type=Path,required=True)
    p.add_argument('--archive-sha256')
    p.add_argument('--store')
    a=p.parse_args()
    if a.tag:
        payload=restore(a.tag,a.root)
    else:
        if not a.archive_sha256 or not re.fullmatch(r'[a-f0-9]{64}',a.archive_sha256):
            p.error('--archive requires --archive-sha256')
        payload=receive(a.archive,a.root,a.archive_sha256)
    result=preflight(payload,a.root/'result',store=a.store)
    print('E445_HANDOFF',json.dumps(result,ensure_ascii=False),flush=True)

if __name__=='__main__':
    main()
