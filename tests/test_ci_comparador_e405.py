"""P24/P25 (3ª rodada): o comparador do CI não mascara regressões."""
from scripts import ci_comparar_falhas_e405 as C


def _xml(tmp_path, nome, casos):
    body = []
    for cls, name, st in casos:
        inner = {'failed': '<failure message="x"/>', 'error': '<error message="boom"/>', 'skipped': '<skipped message="sem chrome"/>',
                 'coleta': '<error message="collection failure"/>'}.get(st, '')
        body.append(f'<testcase classname="{cls}" name="{name}">{inner}</testcase>')
    p = tmp_path / nome
    p.write_text('<testsuites><testsuite>' + ''.join(body) + '</testsuite></testsuites>')
    return p


def test_nova_variante_parametrizada_nao_e_mascarada(tmp_path):
    base = _xml(tmp_path, 'b.xml', [('tests.test_a', 'test_x[1]', 'failed'), ('tests.test_a', 'test_x[2]', 'passed')])
    atual = _xml(tmp_path, 'a.xml', [('tests.test_a', 'test_x[1]', 'failed'), ('tests.test_a', 'test_x[2]', 'failed')])
    r = C.comparar(C.resultados(atual), C.falhas(base), base=C.resultados(base))
    assert r['novas'] == ['tests/test_a.py::test_x[2]'] and not r['aprovado']


def test_distingue_falha_erro_coleta_ignorado_e_classe(tmp_path):
    x = _xml(tmp_path, 'a.xml', [('tests.test_a.Classe', 'test_f', 'failed'), ('tests.test_b', 'test_e', 'error'), ('', 'tests.test_c', 'coleta'),
                                 ('tests.test_d', 'test_s', 'skipped'), ('tests.test_d', 'test_ok', 'passed')])
    r = C.resultados(x)
    assert r == {'tests/test_a.py::Classe::test_f': 'failed', 'tests/test_b.py::test_e': 'error', 'tests/test_c.py': 'collection_error',
                 'tests/test_d.py::test_s': 'skipped', 'tests/test_d.py::test_ok': 'passed'}


def test_suite_vazia_ou_incompleta_nao_equivale_a_base(tmp_path):
    base = _xml(tmp_path, 'b.xml', [('tests.test_a', f'test_{i}', 'passed') for i in range(40)])
    vazia = _xml(tmp_path, 'v.xml', [])
    assert 'SUITE_VAZIA' in C.comparar(C.resultados(vazia), set(), base=C.resultados(base))['motivos_reprovacao']
    curta = _xml(tmp_path, 'c.xml', [('tests.test_a', f'test_{i}', 'passed') for i in range(10)])
    r = C.comparar(C.resultados(curta), set(), base=C.resultados(base))
    assert any(m.startswith('SUITE_INCOMPLETA') for m in r['motivos_reprovacao']) and len(r['ausentes']) == 30


def test_obrigatorio_ignorado_por_falta_de_chrome_reprova(tmp_path):
    x = _xml(tmp_path, 'a.xml', [('tests.test_render_224_e405', 'test_render', 'skipped'), ('tests.test_ok', 'test_1', 'passed')])
    r = C.comparar(C.resultados(x), set(), obrigatorios=['tests/test_render_224_e405.py', 'tests/test_inexistente.py'])
    assert r['obrigatorios_nao_executados'] == [{'tests/test_render_224_e405.py': ['skipped']}, {'tests/test_inexistente.py': ['AUSENTE']}] and not r['aprovado']


def test_preexistente_continua_aceito_e_cli(tmp_path):
    base = _xml(tmp_path, 'b.xml', [('tests.test_a', 'test_x[1]', 'failed'), ('tests.test_a', 'test_y', 'passed')])
    atual = _xml(tmp_path, 'a.xml', [('tests.test_a', 'test_x[1]', 'failed'), ('tests.test_a', 'test_y', 'passed')])
    lista = tmp_path / 'pre.txt'; lista.write_text('\n'.join(sorted(C.falhas(base))))
    assert C.main([str(atual), str(lista), '--base-xml', str(base)]) == 0
