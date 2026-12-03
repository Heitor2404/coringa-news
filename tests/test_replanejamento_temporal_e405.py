"""P12/P13 — replanejamento após medir a narração e sincronia por afirmação."""
import pytest

from src.v4.formatos import replanejamento_temporal_e405 as RT
from src.v4.formatos.ponte_cobertura_filme import _distribuir


def _chosen(**caps):
    return {i: {'cap': c, 'min': 1.4} for i, c in caps.items()}


def test_capitulo_mais_longo_que_a_evidencia_e_absorvido_pelo_vizinho():
    """Reproduz E254-TEMPO-CAPITULO: cap. 1 tem 7,6 s de evidência e a voz durou 8,4 s."""
    case = {'chapters': [{'title': 'A', 'needs': ['a1', 'a2']}, {'title': 'B', 'needs': ['b1', 'b2', 'b3']}]}
    chosen = _chosen(a1=3.8, a2=3.8, b1=3.8, b2=3.8, b3=3.8)
    ends = [252, 560]  # 8,4 s + 10,27 s medidos
    with pytest.raises(ValueError, match='E254-TEMPO-CAPITULO'):
        _distribuir(['a1', 'a2'], chosen, ends[0], 'A')  # comportamento antigo: filme abandonado
    novo, rep = RT.fronteiras_capitulos(case, chosen, ends)
    assert novo == [228, 560] and rep['status'] == 'AJUSTADO' and rep['desvios_quadros'] == [-24, 0]
    assert rep['narracao_preservada'] and rep['esticar_ou_congelar'] is False
    starts = [0] + novo[:-1]
    for ch, s, e in zip(case['chapters'], starts, novo):
        fr = _distribuir(ch['needs'], chosen, e - s, ch['title'])
        assert all(42 <= f <= 114 for f in fr)  # dentro de [min, cap] revisados


def test_desvio_maior_que_j_l_cut_vira_diagnostico_seletivo():
    case = {'chapters': [{'title': 'A', 'needs': ['a1']}, {'title': 'B', 'needs': ['b1', 'b2']}]}
    chosen = _chosen(a1=3.8, b1=3.8, b2=3.8)
    novo, rep = RT.fronteiras_capitulos(case, chosen, [200, 330])  # A precisa de 86 quadros a mais
    assert novo is None and rep['status'] == 'FALA_EXCEDE_EVIDENCIA_REPLANEJAR'
    assert rep['capitulos_a_corrigir'] == ['A'] and rep['capitulos'][0]['deficit_quadros'] == 86


def test_capacidade_total_insuficiente_nunca_e_inflada():
    case = {'chapters': [{'title': 'A', 'needs': ['a1']}]}
    novo, rep = RT.fronteiras_capitulos(case, _chosen(a1=3.8), [200])
    assert novo is None and rep['fala_total_quadros'] > rep['capacidade_total_quadros']


def test_ajuste_escolhe_o_menor_desvio_e_respeita_limites():
    lim = [(42, 114), (84, 228), (42, 114)]
    assert RT.ajustar(lim, [100, 250, 360], 36) == [100, 250, 360]
    out = RT.ajustar(lim, [130, 250, 360], 36)
    assert out == [114, 250, 360]
    assert RT.ajustar(lim, [10, 250, 360], 36) == [42, 250, 360]
    assert RT.ajustar(lim, [0, 250, 360], 36) is None


def _words(text, t0, step=0.3):
    return [{'w': w, 's': round(t0 + k * step, 3), 'e': round(t0 + k * step + .25, 3)} for k, w in enumerate(text.split())]


def test_imagem_de_cada_afirmacao_comeca_quando_a_frase_e_falada():
    c1 = 'As baleias sopram bolhas em espiral.'
    c2 = 'Elas fecham o cardume por baixo e sobem juntas.'
    case = {'chapters': [{'title': 'A', 'needs': ['x', 'y', 'z'], 'claims': [
        {'unit': 'f:1', 'text': c1, 'needs': ['x']}, {'unit': 'f:2', 'text': c2, 'needs': ['y', 'z']}]}]}
    chosen = _chosen(x=3.8, y=3.8, z=3.8)
    words = _words(c1, 0.0, 0.55) + _words(c2, 3.4, 0.4)
    subs, rep = RT.subdivisoes_por_afirmacao(case, chosen, [250], words)
    assert rep['capitulos'][0]['status'] == 'SINCRONIZADO_POR_AFIRMACAO'
    assert subs[0] == [(['x'], 102), (['y', 'z'], 250)]  # 3,4 s = quadro 102
    # Antes: distribuição uniforme punha a 2ª imagem em ~83 quadros, durante a 1ª frase.
    assert _distribuir(['x', 'y', 'z'], chosen, 250, 'A')[0] == 84


def test_palavras_medidas_divergentes_nao_inventam_sincronia():
    case = {'chapters': [{'title': 'A', 'needs': ['x', 'y'], 'claims': [
        {'unit': 'f:1', 'text': 'Uma frase curta aqui.', 'needs': ['x']}, {'unit': 'f:2', 'text': 'Outra frase.', 'needs': ['y']}]}]}
    subs, rep = RT.subdivisoes_por_afirmacao(case, _chosen(x=3.8, y=3.8), [150], _words('Uma frase curta', 0))
    assert subs == {} and rep['capitulos'][0]['status'] == 'PALAVRAS_MEDIDAS_NAO_CORRESPONDEM'


def test_plano_aceita_subdivisao_e_recusa_subdivisao_inconsistente():
    from src.v4.formatos import ponte_cobertura_filme as P
    case = {'chapters': [{'title': 'A', 'needs': ['x', 'y']}]}
    with pytest.raises(ValueError, match='SUBDIVISAO'):
        P.plano(case, _chosen(x=3.8, y=3.8), [150], subdivisoes={0: [(['y'], 60), (['x'], 150)]})


def test_e254_usa_replanejamento_antes_de_desistir():
    src = open('scripts/qa_documentario_integral_e254.py', encoding='utf8').read()
    assert 'RT.fronteiras_capitulos(case,chosen,ends)' in src and 'subdivisoes=subdivisoes' in src
    assert "'voz_preservada':True" in src
