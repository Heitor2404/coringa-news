"""P17 — índice persistente e incremental do acervo privado."""
import hashlib
import json
from pathlib import Path

from scripts import recuperar_checkpoints_documentais as R
from src.v4 import indice_acervo_e405 as IX


def _asset(name, data):
    return {'name': name, 'size': len(data), 'digest': 'sha256:' + hashlib.sha256(data).hexdigest()}


def _vault(tmp_path, n_releases=5):
    files, rels = {}, []
    for k in range(n_releases):
        mid = 'cm-' + f'{k:012x}'
        row = {'id': mid, 'sha256': f'{k:064x}', 'tipo': 'foto', 'titulo': f'Estuary tide {k}', 'analises': {}}
        man = (json.dumps({'_manifesto': 'biblioteca-coringa'}) + '\n' + json.dumps(row) + '\n').encode()
        z = b'zip' + bytes([k])
        tag = f'review-e254-coverage-x-{100 + k}-1'
        files[(tag, 'manifesto-revisoes.jsonl')] = man
        files[(tag, mid + '.zip')] = z
        rels.append({'tag_name': tag, 'draft': True, 'assets': [_asset('manifesto-revisoes.jsonl', man), _asset(mid + '.zip', z)]})
    return files, rels


def _patch(monkeypatch, files, rels, downloads):
    monkeypatch.setattr(R, 'api', lambda path: {'private': True, 'id': 1454059520} if path == '' else [])
    monkeypatch.setattr(R, 'listar_releases', lambda m: rels)

    def dl(tag, a, root):
        downloads.append(a['name'])
        root.mkdir(parents=True, exist_ok=True)
        p = root / a['name']
        p.write_bytes(files[(tag, a['name'])])
        return p
    monkeypatch.setattr(R, 'verified_download', dl)
    monkeypatch.setattr(R.P, 'extrair_checkpoint', lambda p, d, expected_sha256: d)


NEEDS = [{'id': 'n1', 'necessidade': 'registro', 'consultas_en': ['estuary tide']}]


def test_segunda_execucao_nao_baixa_manifestos_ja_indexados(tmp_path, monkeypatch):
    files, rels = _vault(tmp_path)
    monkeypatch.setenv('GITHUB_RUN_ID', '1'); monkeypatch.setenv('GITHUB_RUN_ATTEMPT', '1')
    d1 = []
    _patch(monkeypatch, files, rels, d1)
    r1 = R.discover(NEEDS, tmp_path / 'a', max_packages=10)
    assert d1.count('manifesto-revisoes.jsonl') == 5 and r1['indice']['releases_novas_indexadas'] == 5
    delta_path = Path(r1['indice']['delta'])
    delta = delta_path.read_bytes()
    # O delta passa a existir no cofre, numa release própria e append-only.
    files[(IX.TAG, delta_path.name)] = delta
    rels2 = rels + [{'tag_name': IX.TAG, 'draft': True, 'assets': [_asset(delta_path.name, delta)]}]
    d2 = []
    monkeypatch.setenv('GITHUB_RUN_ID', '2')
    _patch(monkeypatch, files, rels2, d2)
    r2 = R.discover(NEEDS, tmp_path / 'b', max_packages=10)
    assert 'manifesto-revisoes.jsonl' not in d2 and r2['indice']['releases_do_indice'] == 5
    assert sorted(Path(p).name for p in r2['pacotes']) == sorted(Path(p).name for p in r1['pacotes'])
    assert r2['indice']['delta'] is None  # nada novo a indexar


def test_release_com_pacotes_alterados_e_reindexada(tmp_path, monkeypatch):
    files, rels = _vault(tmp_path, 2)
    e = IX.entrada(rels[0], [json.loads(files[(rels[0]['tag_name'], 'manifesto-revisoes.jsonl')].splitlines()[1])])
    idx = {rels[0]['tag_name']: e}
    assert IX.indexado(idx, rels[0])
    changed = {**rels[0], 'assets': rels[0]['assets'] + [_asset('cm-ffffffffffff.zip', b'new')]}
    assert not IX.indexado(idx, changed)


def test_projecao_guarda_so_o_necessario_e_descarta_respostas_brutas():
    row = {'id': 'cm-000000000001', 'sha256': 'a' * 64, 'tipo': 'video', 'titulo': 't', 'url_pagina': 'https://x',
           'analises': {'documental:' + 'b' * 64: {'publicar': False, 'direitos_aprovados': False,
                                                   'revisao': {'revisao_id': 'r', 'resposta': {'grande': 'x' * 10000}, 'mostrar': 'm'},
                                                   'decisao': {'estado': 'PERTINENTE_PRIVADO', 'motivo': 'texto longo'}},
                        'outro': {'x': 1}}}
    p = IX.projetar_linha(row)
    a = p['analises']['documental:' + 'b' * 64]
    assert 'resposta' not in a['revisao'] and a['decisao'] == {'estado': 'PERTINENTE_PRIVADO'} and 'outro' not in p['analises']
    assert len(json.dumps(p)) < 600


def test_delta_invalido_e_recusado():
    import pytest
    with pytest.raises(ValueError):
        IX.carregar([{'schema': 'outro', 'publicar': False}])
    with pytest.raises(ValueError):
        IX.novo_delta({}, '../x')
