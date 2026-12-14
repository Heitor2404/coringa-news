"""E409 — per-beat visual readiness in topic pre-qualification."""
import json
from pathlib import Path
from src.v4 import selecao_pautas_e407 as S

BASE = {'id': 'p', 'gancho': 'forte', 'fontes_factuais': ['https://a.org/x', 'https://b.org/y', 'https://c.org/z'],
        'atlas': {'lonlat': [0, 0]}}
RES = {'licencas': {'aberta_pendente_recibo': 30}, 'kinds': {'video': 6}}


def test_beat_central_sem_rota_reprova_a_pauta():
    p = {**BASE, 'beats': [{'id': 'b1', 'papel': 'gancho', 'rotas': ['video_real']}, {'id': 'b2', 'papel': 'mecanismo', 'rotas': []}]}
    r = S.avaliar(p, RES)
    assert not r['apto_preflight'] and any('COBERTURA_POR_BEAT' in x for x in r['portas_reprovadas'])


def test_mecanismo_so_com_animacao_e_sinalizado_e_ordena_abaixo():
    tibete = {**BASE, 'id': 't', 'beats': [{'id': 'b1', 'papel': 'gancho', 'rotas': ['video_real']},
                                          {'id': 'b2', 'papel': 'mecanismo', 'rotas': ['nativo_dados']}]}
    real = {**BASE, 'id': 'r', 'beats': [{'id': 'b1', 'papel': 'gancho', 'rotas': ['satelite_movimento']},
                                        {'id': 'b2', 'papel': 'mecanismo', 'rotas': ['satelite_movimento', 'atlas']}]}
    a, b = S.avaliar(tibete, RES), S.avaliar(real, RES)
    assert a['beats'] == 'parcial' and a['beats_detalhe']['centrais_so_animacao'] == ['b2'] and a['apto_preflight']
    assert b['beats'] == 'forte'
    assert [r['id'] for r in S.ordenar([a, b])] == ['r', 't']


def test_lead_por_beat_zero_rebaixa_mas_desconhecido_nao_conta_como_zero():
    p = {**BASE, 'beats': [{'id': 'b1', 'papel': 'gancho', 'rotas': ['video_real']}, {'id': 'b2', 'papel': 'mecanismo', 'rotas': ['foto_real']}]}
    assert S.avaliar(p, RES, {'b1': 0, 'b2': 0})['beats'] == 'ausente'
    assert S.avaliar(p, RES, {'b1': None, 'b2': 4})['beats'] == 'forte'


def test_sem_plano_de_beats_mantem_comportamento_anterior():
    r = S.avaliar(BASE, RES)
    assert r['beats'] == 'desconhecida' and r['apto_preflight']


def test_fila_registrada_tem_beats_validos_e_fatos_ancorados():
    d = json.loads(Path('benchmarks/e407/fila_pautas.json').read_text())
    novas = {p['id']: p for p in d['propostas'] if p['id'] in ('hunga_tonga_2022', 'mar_de_aral', 'darvaza_portao_inferno')}
    assert len(novas) == 3
    for p in novas.values():
        assert p['publico'] == 'pt-BR' and p['premissa_absoluta_falsa'] is False and len(p['fatos_ancorados']) >= 4
        assert all(set(b['rotas']) <= set(S.ROTAS) for b in p['beats'])
        assert S.avaliar(p, RES)['apto_preflight']
