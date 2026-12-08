"""P17 (2ª rodada) — índice append-only pelo contrato REAL de arquivamento (gh simulado)."""
import hashlib
import json
import re
import subprocess
from pathlib import Path

import pytest

from scripts import cofre_release_resiliente as C
from scripts import recuperar_checkpoints_documentais as R
from src.v4 import indice_acervo_e405 as IX


class R_:
    def __init__(self, code=0, out='', err=''):
        self.returncode, self.stdout, self.stderr = code, out, err


class FakeGh:
    """Remote transport only: keeps draft releases and asset bytes like GitHub."""
    def __init__(self):
        self.rels, self.blobs, self.next_id = {}, {}, 1
        self.fail_upload_after = None   # simulate interruption mid-upload
        self.view_404_once = set()      # simulate concurrent creation race

    def _rel_json(self, tag):
        r = self.rels[tag]
        return {'id': r['id'], 'tag_name': tag, 'draft': True}

    def _asset(self, tag, path):
        data = Path(path).read_bytes()
        self.blobs[(tag, Path(path).name)] = data
        self.rels[tag]['assets'].append({'name': Path(path).name, 'size': len(data), 'digest': 'sha256:' + hashlib.sha256(data).hexdigest()})

    def __call__(self, args):
        if args[:3] == ['api', '--method', 'POST']:
            # E406 direct upload by release ID; GitHub answers with the asset receipt.
            m = re.fullmatch(r'https://uploads\.github\.com/repos/.+/releases/(\d+)/assets\?name=(.+)', args[5])
            tag = next(t for t, r in self.rels.items() if r['id'] == int(m[1]))
            if self.fail_upload_after is not None:
                self.fail_upload_after = None
                return R_(1, '', 'HTTP 502: bad gateway')
            src = Path(args[args.index('--input') + 1])
            data = src.read_bytes()
            self.blobs[(tag, m[2])] = data
            a = {'id': 1000 + len(self.blobs), 'name': m[2], 'size': len(data), 'digest': 'sha256:' + hashlib.sha256(data).hexdigest()}
            self.rels[tag]['assets'].append({k: a[k] for k in ('name', 'size', 'digest')})
            return R_(0, json.dumps(a))
        if args[:2] == ['api', 'repos/' + C.REPO]:
            return R_(0, json.dumps({'private': True, 'id': 1454059520}))
        if args[0] == 'release' and args[1] == 'view':
            tag = args[2]
            if tag in self.view_404_once:
                self.view_404_once.discard(tag); return R_(1, '', 'HTTP 404: release not found')
            if tag not in self.rels:
                return R_(1, '', 'release not found')
            return R_(0, json.dumps({'isDraft': True, 'tagName': tag, 'apiUrl': f'https://api.github.com/repos/{C.REPO}/releases/{self.rels[tag]["id"]}'}))
        m = re.fullmatch(r'repos/.+/releases/(\d+)(/assets\?per_page=100&page=(\d+))?', args[1]) if args[0] == 'api' else None
        if m:
            tag = next(t for t, r in self.rels.items() if r['id'] == int(m[1]))
            if m[2]:
                return R_(0, json.dumps(self.rels[tag]['assets'] if m[3] == '1' else []))
            return R_(0, json.dumps(self._rel_json(tag)))
        if args[0] == 'api' and 'releases?per_page' in args[1]:
            return R_(0, json.dumps([{**self._rel_json(t), 'assets': r['assets']} for t, r in self.rels.items()]))
        if args[:2] == ['release', 'create']:
            tag = args[2]
            if tag in self.rels:
                return R_(1, '', 'HTTP 422: tag_name already exists')
            self.rels[tag] = {'id': self.next_id, 'assets': []}; self.next_id += 1
            for f in [a for a in args[3:] if not a.startswith('--') and Path(a).is_file()]:
                self._asset(tag, f)
            return R_(0)
        if args[:2] == ['release', 'upload']:
            tag = args[2]
            files = [a for a in args[3:] if Path(a).is_file()]
            for k, f in enumerate(files):
                if self.fail_upload_after is not None and k >= self.fail_upload_after:
                    self.fail_upload_after = None
                    return R_(1, '', 'HTTP 502: bad gateway')
                self._asset(tag, f)
            return R_(0)
        raise AssertionError(args)


def _vault(gh, n, version=0):
    """Documentary review releases (as E247 archives them)."""
    for k in range(n):
        tag = f'review-e254-coverage-x-{100 + k}-1'
        mid = 'cm-' + f'{k:012x}'
        row = {'id': mid, 'sha256': f'{k:064x}', 'tipo': 'foto', 'titulo': f'Estuary tide {k} v{version}'}
        man = (json.dumps({'_manifesto': 'biblioteca-coringa'}) + '\n' + json.dumps(row) + '\n').encode()
        gh.rels.setdefault(tag, {'id': gh.next_id, 'assets': []})
        if gh.rels[tag]['id'] == gh.next_id:
            gh.next_id += 1
        gh.rels[tag]['assets'] = []
        for name, data in (('manifesto-revisoes.jsonl', man), (mid + '.zip', b'zip' + bytes([k]))):
            gh.blobs[(tag, name)] = data
            gh.rels[tag]['assets'].append({'name': name, 'size': len(data), 'digest': 'sha256:' + hashlib.sha256(data).hexdigest()})


def _run(gh, tmp, monkeypatch, run_id, downloads):
    monkeypatch.setenv('GITHUB_RUN_ID', str(run_id)); monkeypatch.setenv('GITHUB_RUN_ATTEMPT', '1')
    monkeypatch.setattr(R, 'api', lambda path: {'private': True, 'id': 1454059520} if path == '' else [])
    monkeypatch.setattr(R, 'listar_releases', lambda m: [{**gh._rel_json(t), 'assets': list(r['assets'])} for t, r in gh.rels.items()])

    def dl(tag, a, root):
        downloads.append((tag, a['name'])); root.mkdir(parents=True, exist_ok=True)
        p = root / a['name']; p.write_bytes(gh.blobs[(tag, a['name'])])
        if a.get('digest') and 'sha256:' + hashlib.sha256(p.read_bytes()).hexdigest() != a['digest']:
            raise ValueError('E259-DOWNLOAD-SHA')
        return p
    monkeypatch.setattr(R, 'verified_download', dl)
    monkeypatch.setattr(R.P, 'extrair_checkpoint', lambda p, d, expected_sha256: d)
    rep = R.discover([{'id': 'n1', 'necessidade': 'registro', 'consultas_en': ['estuary tide']}], tmp / f'r{run_id}', max_packages=50)
    files = [p for p in (rep['indice']['delta'], rep['indice']['base']) if p]
    if files:
        C.archive(IX.TAG, files, run=gh, pause=lambda s: None)  # the REAL archive contract
    return rep


def test_tres_execucoes_acumulam_sem_rebaixar_manifestos_e_reindexam_alterados(tmp_path, monkeypatch):
    gh = FakeGh(); _vault(gh, 3)
    d1, d2, d3 = [], [], []
    r1 = _run(gh, tmp_path, monkeypatch, 1, d1)
    assert r1['indice']['releases_novas_indexadas'] == 3                       # 1. cria
    _vault(gh, 5)                                                                # 2 releases novas
    r2 = _run(gh, tmp_path, monkeypatch, 2, d2)
    assert r2['indice']['releases_do_indice'] == 3 and r2['indice']['releases_novas_indexadas'] == 2  # 2. acrescenta
    assert sum(n == 'manifesto-revisoes.jsonl' for _, n in d2) == 2             # 5. inalterados não rebaixados
    gh.blobs.pop(('review-e254-coverage-x-100-1', 'manifesto-revisoes.jsonl'))
    _vault(gh, 1, version=1)                                                     # 6. manifesto alterado (mesmos pacotes)
    r3 = _run(gh, tmp_path, monkeypatch, 3, d3)
    assert ('review-e254-coverage-x-100-1', 'manifesto-revisoes.jsonl') in d3     # reindexado
    assert r3['indice']['releases_do_indice'] == 4 and r3['indice']['releases_novas_indexadas'] == 1  # 3. outros dados
    names = sorted(a['name'] for a in gh.rels[IX.TAG]['assets'])
    assert names == ['indice-delta-1-1.json', 'indice-delta-2-1.json', 'indice-delta-3-1.json']  # 4. anteriores preservados
    docs = [(n, json.loads(gh.blobs[(IX.TAG, n)])) for n in names]
    idx = IX.carregar(docs)
    assert len(idx) == 5 and 'v1' in idx['review-e254-coverage-x-100-1']['linhas'][0]['titulo']


def test_upload_interrompido_e_retomado_sem_sobrescrever(tmp_path):
    gh = FakeGh()
    a, b = tmp_path / 'indice-delta-1-1.json', tmp_path / 'indice-delta-2-1.json'
    a.write_text('{"a":1}'); b.write_text('{"b":2}')
    C.archive(IX.TAG, [a], run=gh, pause=lambda s: None)
    c = tmp_path / 'indice-delta-3-1.json'; c.write_text('{"c":3}')
    gh.fail_upload_after = 1  # sobe b, cai antes de c (HTTP 502, transitório)
    C.archive(IX.TAG, [b, c], run=gh, pause=lambda s: None)
    assert sorted(x['name'] for x in gh.rels[IX.TAG]['assets']) == ['indice-delta-1-1.json', 'indice-delta-2-1.json', 'indice-delta-3-1.json']
    C.archive(IX.TAG, [b, c], run=gh, pause=lambda s: None)  # idempotente
    assert len(gh.rels[IX.TAG]['assets']) == 3
    b.write_text('{"b":"outro"}')
    with pytest.raises(ValueError, match='DIVERGENTE'):  # nunca sobrescreve
        C.archive(IX.TAG, [b], run=gh, pause=lambda s: None)


def test_dois_escritores_concorrentes_nao_perdem_deltas(tmp_path):
    gh = FakeGh()
    a, b = tmp_path / 'indice-delta-7-1.json', tmp_path / 'indice-delta-8-1.json'
    a.write_text('{"a":1}'); b.write_text('{"b":2}')
    C.archive(IX.TAG, [a], run=gh, pause=lambda s: None)
    gh.view_404_once.add(IX.TAG)  # B consultou antes de A criar: tenta criar e encontra a release
    C.archive(IX.TAG, [b], run=gh, pause=lambda s: None)
    assert sorted(x['name'] for x in gh.rels[IX.TAG]['assets']) == ['indice-delta-7-1.json', 'indice-delta-8-1.json']


def test_arquivamento_documental_continua_estrito(tmp_path):
    gh = FakeGh()
    x, y = tmp_path / 'revisao.json', tmp_path / 'outro.json'
    x.write_text('{}'); y.write_text('{"y":1}')
    C.archive('review-e254-coverage-x-1-1', [x], run=gh, pause=lambda s: None)
    with pytest.raises(ValueError, match='COFRE_ASSET_INESPERADO'):
        C.archive('review-e254-coverage-x-1-1', [y], run=gh, pause=lambda s: None)
    with pytest.raises(ValueError, match='APPEND_SO_INDICE'):
        C.archive(IX.TAG, [x], run=gh, pause=lambda s: None)


def test_leitura_limitada_por_base_consolidada(tmp_path, monkeypatch):
    gh = FakeGh(); _vault(gh, 1)
    for k in range(IX.COMPACTAR_APOS):
        p = tmp_path / f'indice-delta-{k + 1}-1.json'
        p.write_text(json.dumps({'schema': IX.SCHEMA, 'publicar': False, 'releases': {f'review-old-{k}': {'pacotes': {}, 'manifest_digest': None, 'linhas': []}}}))
        C.archive(IX.TAG, [p], run=gh, pause=lambda s: None)
    _vault(gh, 2)
    d = []
    rep = _run(gh, tmp_path, monkeypatch, 99, d)
    assert rep['indice']['base']
    d2 = []
    _vault(gh, 3)
    rep2 = _run(gh, tmp_path, monkeypatch, 100, d2)
    lidos = [n for t, n in d2 if t == IX.TAG]
    assert lidos == ['indice-base-99-1.json']  # base + nenhum delta já incluído
    assert rep2['indice']['releases_indexadas'] == IX.COMPACTAR_APOS + 2


def test_ordem_numerica_nao_lexical():
    assert sorted(['indice-delta-10-1.json', 'indice-delta-9-1.json'], key=IX.ordem) == ['indice-delta-9-1.json', 'indice-delta-10-1.json']
