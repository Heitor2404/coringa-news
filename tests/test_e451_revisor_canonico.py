"""E451: o modelo local só pode escrever o que os validadores canônicos aceitam como forma; veredito nunca é forçado."""
import pytest
from jsonschema import ValidationError, validate
from scripts.e412_local_schema import response_schema
from src.v4 import revisor_canonico_e451 as RC

CX = lambda a, b, c, d: {'esquerda': a, 'topo': b, 'direita': c, 'base': d}
VIDEO = 'evidencia_direta sujeito_visivel Correspondencia_acao'


def janela(**k):
    r = {'veredito': 'pertinente', 'natureza_visual': 'registro_compativel', 'inspecao': 'A água despenca pela borda e levanta névoa branca.',
         'evidencia_direta': {'classe': 'direta', 'detalhe': 'queda de água caindo da borda da rocha', 'escala': 'xy_0_1000', 'bbox': CX(100, 200, 700, 900)},
         'sujeito_visivel': True, 'contexto_editorial': {'classe': 'especifico', 'ganho': 'mostra a água caindo na própria queda', 'limite': 'não prova a vazão'},
         'pontos': [{'indice': i, 'observacao': 'água caindo da borda', 'elementos': [{'nome': 'queda', 'bbox_xy': CX(100, 200, 700, 900)}]} for i in range(3)],
         'mudanca_observada': True, 'indices_mudanca': [0, 2], 'descricao_mudanca': 'a cortina de água desce e a névoa sobe',
         'correspondencia_acao': {'estado': 'direta', 'referente': 'queda', 'mudanca': 'a água desce pela borda', 'referencia_estavel': 'a rocha ao lado não se move'}}
    r.update(k)
    return r


def test_lote_de_duas_ou_tres_janelas_tem_esquema_proprio():
    """Runs 50410272741/50425113798/50428276981: 9 vídeos morreram em E412-LOCAL-BATCH-SCOPE sem julgamento."""
    for n in (1, 2, 3):
        validate({'janelas': [{'janela': i, 'resposta': janela()} for i in range(n)]}, response_schema('REGRAS POR JANELA: ' + VIDEO, 3 * n))
    with pytest.raises(ValueError):
        response_schema('REGRAS POR JANELA: ' + VIDEO, 4)


def test_foto_pode_declarar_a_regiao_que_o_corte_vertical_preserva():
    s = response_schema('evidencia_direta sujeito_visivel regiao_contextual', 1)
    assert 'regiao_contextual' in s['required'] and {'type': 'null'} in s['properties']['regiao_contextual']['anyOf']


def test_direta_sem_detalhe_ou_caixa_nao_e_escrita_e_toda_recusa_continua_possivel():
    s = response_schema(VIDEO, 3)
    validate(janela(), s)
    for ruim in ({'classe': 'direta', 'detalhe': 'curto', 'escala': 'xy_0_1000', 'bbox': CX(1, 1, 9, 9)},
                 {'classe': 'direta', 'detalhe': 'queda de água caindo da borda da rocha', 'escala': 'xy_0_1000', 'bbox': None}):
        with pytest.raises(ValidationError):
            validate(janela(evidencia_direta=ruim), s)
    validate(janela(veredito='insuficiente', evidencia_direta=None, mudanca_observada=False, indices_mudanca=[],
                    correspondencia_acao={'estado': 'nao_corresponde', 'referente': '', 'mudanca': '', 'referencia_estavel': ''}), s)
    validate(janela(veredito='contexto', evidencia_direta={'classe': 'incerta', 'detalhe': '', 'escala': 'xy_0_1000', 'bbox': None}), s)


def test_escala_nativa_convertida_e_aceita_pelos_validadores_canonicos():
    from src.v4.formatos import especificidade_movimento_e331 as M, revisao_documental as R
    r = RC.converter(janela())
    assert r['pontos'][0]['elementos'][0]['bbox_xy'] == CX(.1, .2, .7, .9)
    assert R.normalizar_evidencia_direta(r['evidencia_direta'])['bbox'] and M.avaliar(r)['estado'] == 'DIRETA_DECLARADA'


def test_so_defeito_de_forma_ganha_uma_repeticao_recusa_nunca():
    torta = janela(evidencia_direta={**janela()['evidencia_direta'], 'bbox': CX(700, 200, 100, 900)})
    ped = []

    def local(im, t, s, max_tokens):
        ped.append(t)
        return [torta, janela()][min(len(ped) - 1, 1)]
    cache = {}
    r = RC.pedir(local, 'm', cache, VIDEO, [b'a', b'b', b'c'])
    assert len(ped) == 2 and 'defeito de formato' in ped[1] and r['evidencia_direta']['bbox']['esquerda'] == 100
    RC.pedir(local, 'm', cache, VIDEO, [b'a', b'b', b'c'])
    assert len(ped) == 2                                                        # guardada: não pergunta de novo
    recusa = []
    RC.pedir(lambda *a, **k: recusa.append(1) or janela(veredito='insuficiente'), 'm', {}, VIDEO, [b'a', b'b', b'c'])
    assert len(recusa) == 1


def test_defeito_que_persiste_segue_malformado_para_o_validador_recusar():
    torta = janela(evidencia_direta={**janela()['evidencia_direta'], 'bbox': CX(700, 200, 100, 900)})
    from src.v4.formatos import revisao_documental as R
    r = RC.pedir(lambda *a, **k: torta, 'm', {}, VIDEO, [b'a', b'b', b'c'])
    assert R.normalizar_evidencia_direta(r['evidencia_direta']) is None


def test_video_recusado_tenta_outra_janela_do_mesmo_original_e_cada_uma_e_julgada(monkeypatch, tmp_path):
    from src.v4 import recuperador_e426 as R
    vistas = []

    def um(self, l, tiro, c, meta, f, ini, n, ctx):
        vistas.append(ini)
        return ('PROVADO', 'direta', c, {}) if ini == 12.0 else ('RECUSADO_CANONICO', 'MUDANCA_NAO_OBSERVADA', None, None)
    monkeypatch.setattr(R.Recuperador, '_provar', um)
    rc = R.Recuperador.__new__(R.Recuperador)
    rc.janelas = lambda x: [3.0, 12.0, 30.0]
    assert rc.provar({}, {}, {'tipo': 'video'}, {}, 'x', 3.0, 0)[0] == 'PROVADO' and vistas == [3.0, 12.0]
    vistas.clear()
    rc.janelas = lambda x: [3.0]
    assert rc.provar({}, {}, {'tipo': 'video'}, {}, 'x', 3.0, 0)[0] == 'RECUSADO_CANONICO' and vistas == [3.0]
    vistas.clear()
    rc.provar({}, {}, {'tipo': 'foto'}, {}, 'x', None, 0)
    assert vistas == [None]
