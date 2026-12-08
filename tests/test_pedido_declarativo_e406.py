"""E406: one declarative private launch contract (no per-launch code)."""
import copy
import json
from pathlib import Path

import pytest

from scripts import portao_validacao_privada_e405 as G

REF = 'refs/heads/' + G.STRUCT_BRANCH


def hold():
    return json.loads(Path('docs/arquitetura/PORTAO_CONSOLIDACAO_E405.json').read_text())


def pedido(cases=('jubartes',)):
    return {'schema': G.STRUCT_SCHEMA, 'id': 'e406-teste-estrutural-01', 'cases': list(cases), 'mode': 'private_validation', 'publish': False,
            'production_release': False,
            'progresso': {'jubartes': {'run_id': 47990271255, 'commit': '87d98323af07', 'release_id': 473257643}},
            'originais': {'jubartes': [{'release_id': 474081737, 'tag': 'review-frontiers-e405-48117311977-1', 'video_asset_id': 851488801,
                                        'video_sha256': '3d76ebea6388080c077602840ebd804b3f8de20bed309be00ed4b97a94fde0fa', 'receipt_asset_id': 851488806,
                                        'receipt_sha256': '00fe94a041148734acb8c555aa91e58ae7434c2c77a44bf7243f714dc9100dfa', 'provider': 'figshare'}]}}


@pytest.fixture
def repo(tmp_path, monkeypatch):
    monkeypatch.setattr(G, 'ROOT', tmp_path)
    (tmp_path / G.STRUCT_DIR).mkdir(parents=True)
    def put(doc):
        p = tmp_path / G.struct_path(doc['id']); p.write_text(json.dumps(doc)); return p
    return put


def args(case, launch):
    b = 'e405-validacao-' + case.replace('_', '-')
    return dict(mode='private_validation', case=case, ref=REF, event='push', vision=b, tts='tts-' + b, acquisition=b, launch=launch)


def test_pedido_declarativo_autoriza_somente_casos_declarados(repo):
    doc = pedido(('jubartes', 'estuario')); repo(doc)
    path = G.struct_path(doc['id'])
    kw = dict(ref=REF, attempt='1', event={'ref': REF, 'before': 'a', 'after': 'b', 'forced': False, 'created': False, 'deleted': False},
              before='a', after='b', parent='a', changed='A\t' + path)
    assert G._launch_from_change('A\t' + path) == doc['id']
    assert G.validate_launch(doc, **kw) == doc['id']
    q = G.authorize(hold(), **args('estuario', doc['id']))
    assert q['publish'] is False and q['production_release'] is False and q['paid_api_allowed'] is False and q['acquisition_only'] is False
    with pytest.raises(ValueError):
        G.authorize(hold(), **args('hidro_reversivel', doc['id']))
    for patch in ({'attempt': '2'}, {'changed': 'M\t' + path}, {'parent': 'z'}):
        with pytest.raises(ValueError):
            G.validate_launch(doc, **{**kw, **patch})


@pytest.mark.parametrize('mudar', [
    lambda d: d.update(publish=True),
    lambda d: d.update(cases=['ondas']),
    lambda d: d.update(production_release=True),
    lambda d: d['progresso'].update(estuario={'run_id': 1, 'commit': 'x', 'release_id': 2}),
    lambda d: d['originais']['jubartes'][0].update(provider='youtube'),
    lambda d: d['originais']['jubartes'][0].update(video_sha256='0'),
    lambda d: d.update(extra=1),
])
def test_pedido_fora_do_contrato_e_recusado(mudar):
    d = copy.deepcopy(pedido()); mudar(d)
    with pytest.raises(ValueError):
        G.validar_pedido_v2(d)


def test_autorizacao_estrutural_nao_pode_ser_ampliada(repo):
    doc = pedido(); repo(doc)
    for k, v in (('publish', True), ('paid_api_allowed', True), ('production_release', True), ('branch', 'main')):
        h = hold(); h['private_validation']['structural_validation'][k] = v
        with pytest.raises(ValueError):
            G.authorize(h, **args('jubartes', doc['id']))
    with pytest.raises(ValueError):
        G.authorize(hold(), **{**args('jubartes', doc['id']), 'event': 'workflow_dispatch'})
    with pytest.raises(ValueError):
        G.authorize(hold(), **{**args('jubartes', doc['id']), 'mode': 'production'})
