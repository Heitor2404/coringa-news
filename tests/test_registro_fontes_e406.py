"""E406: one source registry; unproductive sources abandoned by decision."""
import importlib
import json

from src.v4 import registro_fontes_e406 as RF, metricas_producao_e406 as M


def test_registro_referencia_modulos_existentes_e_alternativas_canonicas():
    for nome, f in RF.FONTES.items():
        importlib.import_module(f['modulo'])
        assert f['status'] in ('CANONICA', 'PISTA') and f['direitos']
    for alts in RF.ALTERNATIVAS.values():
        assert all(RF.FONTES[a]['status'] == 'CANONICA' for a in alts)


def test_diagnostico_abandona_fonte_improdutiva_e_indica_alternativa_legitima():
    d = RF.diagnosticar({'fontes': {'commons': {'inspecionados': 30, 'aprovados': 0}, 'figshare': {'inspecionados': 2, 'aprovados': 1, 'segundos_brutos_aprovados': 3.8},
                                    'noaa_galeria': {'inspecionados': 3, 'aprovados': 0}}},
                        {'falhas': [{'rota': 'commons', 'categoria': 'LIMITE_TEMPORARIO'}, {'rota': 'noaa_galeria', 'categoria': 'REFERENCIA_SEM_ARQUIVO'}]})
    f = d['fontes']
    assert f['commons']['estado'] == 'IMPRODUTIVA_ABANDONAR_PARA_LACUNAS_PENDENTES' and 'commons' not in f['commons']['alternativas']
    assert f['figshare']['estado'] == 'PRODUTIVA' and f['figshare']['alternativas'] == []
    assert f['noaa_galeria']['estado'] == 'SOMENTE_PISTA'
    assert [x['decisao'] for x in d['falhas']] == ['REPETIR_COM_ESPERA_LIMITADA', 'USAR_ALTERNATIVA']


def test_metricas_separam_segundos_reais_unicos_de_complementos(tmp_path):
    def w(n, x): (tmp_path / n).write_text(json.dumps(x))
    w('direcao-cobertura.json', {'decisions': [{'route': 'video', 'capacity_s': 3.8}, {'route': 'video', 'capacity_s': 2.5}, {'route': 'animation_clip', 'capacity_s': 6},
                                               {'route': None, 'capacity_s': 0}]})
    w('plano-adaptativo-e405.json', {'applied': True, 'reason': 'EVIDENCE_FIRST_FEASIBLE', 'feasible_capacity_s': 62.3, 'slots_e406': {'slots_total': 9}})
    w('revisao.json', {'diretor_aquisicao': {'parada': 'PROVEDOR_OU_TEMPO', 'contadores': {'inspecoes': 12, 'aprovacoes': 4}}, 'telemetria_visao': [{}, {}], 'reusos_bytes': 5})
    w('reserva-aquisicao-medicao.json', {'actual_bytes': 1_000_000, 'http': 7})
    M.main([str(tmp_path)])
    m = json.loads((tmp_path / 'metricas-producao-e406.json').read_text())
    assert m['cobertura']['segundos_reais_selecionados'] == 6.3 and m['cobertura']['segundos_complementares_selecionados'] == 6
    assert m['aquisicao']['chamadas_visao'] == 2 and m['aquisicao']['http'] == 7 and m['eficiencia']['bytes_por_segundo_real_util'] == 158730
    assert m['publicar'] is False and m['credito_cobertura'] is False
