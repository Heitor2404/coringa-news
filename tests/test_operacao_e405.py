"""P22/P03 — interface operacional canônica e inventário visual compartilhado."""
import hashlib
import json

from src.v4 import operacao_e405 as OP


def _w(root, name, data):
    p = root / name
    p.write_text(json.dumps(data)) if not isinstance(data, bytes) else p.write_bytes(data)
    return p


def _sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def _pronto_ate_render(root):
    _w(root, 'operacao.json', {'case_id': 'estuario', 'publish': False})
    _w(root, 'revisao.json', {'publish': False, 'cobertura': []})
    _w(root, 'integral.json', {'pronto_para_render_privado': True})
    v = _w(root, 'filme.mp4', b'film'); pr = _w(root, 'props.json', {'shots': []})
    _w(root, 'qa.json', {'video_sha256': _sha(v), 'props_sha256': _sha(pr)})
    return v


def test_estado_vazio_aponta_primeira_etapa():
    import tempfile, pathlib
    r = OP.estado(pathlib.Path(tempfile.mkdtemp()))
    assert r['proxima_acao']['etapa'] == 'operacao' and r['homologado'] is False and r['production_release'] is False
    assert all(e['status'] == 'AGUARDANDO_DEPENDENCIA' for e in r['etapas'][1:])


def test_retomada_reaproveita_etapas_verificadas_e_aponta_o_fiscal(tmp_path):
    v = _pronto_ate_render(tmp_path)
    r = OP.estado(tmp_path)
    st = {e['etapa']: e['status'] for e in r['etapas']}
    assert st['render'] == 'CONCLUIDA' and st['entregas_nativas'] == 'OPCIONAL_AUSENTE'
    assert r['proxima_acao']['etapa'] == 'fiscal_deterministico'


def test_filme_alterado_invalida_seletivamente_o_que_vem_depois(tmp_path):
    v = _pronto_ate_render(tmp_path)
    _w(tmp_path, 'qa-deterministico.json', {'status': 'PASS', 'video_sha256': _sha(v)})
    v.write_bytes(b'outro filme')
    r = OP.estado(tmp_path)
    st = {e['etapa']: e['status'] for e in r['etapas']}
    assert st['roteiro_e_voz'] == 'CONCLUIDA'  # upstream preservado
    assert st['render'] == 'INVALIDA' and st['fiscal_deterministico'] == 'INVALIDADA_POR_DEPENDENCIA'
    assert r['proxima_acao']['etapa'] == 'render'


def test_bloqueio_editorial_e_relatado_sem_avancar(tmp_path):
    _w(tmp_path, 'operacao.json', {'case_id': 'x', 'publish': False})
    _w(tmp_path, 'revisao.json', {'publish': False, 'cobertura': []})
    _w(tmp_path, 'integral.json', {'pronto_para_tts': False, 'motivo': 'CENTRAL_PROMISE_NOT_DEMONSTRATED'})
    r = OP.estado(tmp_path)
    assert r['proxima_acao'] == {'etapa': 'roteiro_e_voz', 'status': 'BLOQUEADA', 'comando': OP.ETAPAS[3][2], 'motivo': 'CENTRAL_PROMISE_NOT_DEMONSTRATED'}


def test_inventario_nao_credita_capacidade_nativa_potencial(tmp_path):
    _w(tmp_path, 'revisao.json', {'publish': False, 'asset_first': {'uninspected_asset_ids': ['a1']}, 'cobertura': [
        {'necessidade_id': 'n1', 'estado': 'CANDIDATO_PRIVADO_REVISADO', 'selecionado': ['commons', 'x']},
        {'necessidade_id': 'n2', 'estado': 'DELEGAR_ATLAS'},
        {'necessidade_id': 'n3', 'estado': 'LACUNA_PENDENTE', 'rodadas': [{'cobertura': {'trilha': [{'decisao': {'estado': 'FALHA_VISAO', 'falha_tecnica': True, 'categoria_falha': 'SOBRECARGA'}}]}}]},
        {'necessidade_id': 'n4', 'estado': 'LACUNA_PENDENTE', 'rodadas': [{'cobertura': {'trilha': [{'decisao': {'estado': 'INSUFICIENTE', 'motivo': 'SEM_JANELA'}}]}}]},
        {'necessidade_id': 'n5', 'estado': 'LACUNA_PENDENTE'}]})
    inv = OP.inventario(tmp_path)
    est = {i['id']: i['estado'] for i in inv['itens']}
    assert est == {'a1': 'DESCOBERTA', 'n1': 'REVISADA_APROVADA', 'n2': 'CAPACIDADE_NATIVA_POTENCIAL', 'n3': 'FALHA_TECNICA', 'n4': 'REJEITADA', 'n5': 'LACUNA_SEM_SOLUCAO'}
    assert inv['evidencia_creditada'] == 1 and inv['potencial_nao_creditado'] == 1
    _w(tmp_path, 'entregas_verificadas.json', {'atlas': {'n2': {}}})
    assert OP.inventario(tmp_path)['evidencia_creditada'] == 2


def test_selecao_usa_contrato_registrado_sem_segredos():
    r = OP.selecionar('estuario')
    assert r['publish'] is False and r['spec'] == 'benchmarks/e405/validacao_integral_nova.json'
    import pytest
    with pytest.raises(ValueError, match='NAO-REGISTRADO'):
        OP.selecionar('anatomia_humana')


def test_rendimento_por_fonte_conta_so_bytes_adquiridos_e_aprovados(tmp_path):
    _w(tmp_path, 'descoberta-compartilhada.json', {'provider_stats': {'noaa': {'calls': 27, 'empty': 25, 'errors': 0, 'leads': 19}, 'commons_video': {'calls': 33, 'empty': 29, 'errors': 1, 'leads': 6}}})
    cand = lambda fonte, sid, d, **k: {'fonte': fonte, 'source_id': sid, 'decisao': d, **k}
    _w(tmp_path, 'revisao.json', {'publish': False, 'cobertura': [{'necessidade_id': 'n1', 'rodadas': [{'pesquisa': {'candidatos': [
        cand('commons_video', 'a', {'estado': 'PERTINENTE_PRIVADO'}, tipo='video', aquisicao={'sha256': 'x'}, licenca='CC BY', selecao_janela={'duracao_s': 3.2}),
        cand('commons_video', 'b', {'estado': 'INSUFICIENTE'}, tipo='video', aquisicao={'sha256': 'y'}),
        cand('noaa', 'c', {'estado': 'FALHA_AQUISICAO', 'falha_tecnica': True}, tipo='video')]}}]}]})
    r = OP.rendimento_fontes(tmp_path)['fontes']
    assert r['noaa']['consultas'] == 27 and r['noaa']['pistas'] == 19 and r['noaa']['adquiridos'] == 0 and r['noaa']['falhas_tecnicas'] == 1
    cv = r['commons_video']
    assert (cv['inspecionados'], cv['adquiridos'], cv['aprovados'], cv['rejeitados']) == (2, 2, 1, 1)
    assert cv['segundos_brutos_aprovados'] == 3.2 and cv['sem_licenca_declarada'] == 1
