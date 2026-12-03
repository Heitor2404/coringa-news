"""P01/P03/P04/P05/P14/P15/R01/R02 — diretor editorial genérico (3ª rodada E405).

Interfaces externas simuladas (provedores, visão, nativos); as DECISÕES são do
diretor real. Nenhum arquivo de caso contém a solução esperada."""
import json
import shutil
from pathlib import Path

import pytest

from src.v4 import contratos_editoriais_e405 as CE, diretor_editorial_e405 as D, interfaces_offline_e405 as IO

REPO = Path(__file__).resolve().parents[1]
CASOS = REPO / 'benchmarks/e405/casos_contrastantes'
pytestmark = pytest.mark.skipif(not shutil.which('ffmpeg'), reason='FFmpeg ausente')


@pytest.fixture(scope='module', autouse=True)
def _midia():
    from scripts.midia_sintetica_casos_e405 import gerar
    gerar()


def _rodar(nome, tmp_path, **kw):
    caso, itf = IO.carregar_caso(CASOS / nome)
    itf.update(kw)
    r, d = D.dirigir(tmp_path / 'stage_documental' / caso['caso'], caso['pautas'], modo=caso['modo'], minimo_s=caso['minimo_s'], **itf)
    return caso, itf, r, d


# ───────────────────────── R01/R02: contratos ─────────────────────────
def _doc(tmp_path, texto='O canal tem 193 km de extensão desde 1869.'):
    p = tmp_path / 'doc.txt'; p.write_text(texto, encoding='utf8')
    return {'documento': 'doc.txt', 'sha256': CE._sha(p)}


def test_url_https_nao_e_evidencia(tmp_path):
    a = CE.verificar_afirmacao({'id': 'x', 'texto': 't', 'fonte': 'https://exemplo.org'}, raiz=tmp_path)
    assert a['estado_verificacao'] == 'FONTE_SEM_EVIDENCIA_DOCUMENTAL' and not CE.sustentavel(a)


def test_trecho_sha_unidade_e_contradicao(tmp_path):
    d = _doc(tmp_path)
    ok = CE.verificar_afirmacao({'id': 'x', 'texto': 't', 'fonte': 'https://e', 'valor': '193', 'unidade': 'km',
                                 'evidencia_documental': [{**d, 'trecho': 'O canal tem 193 km de extensão'}]}, raiz=tmp_path)
    assert ok['estado_verificacao'] == CE.VERIFICADA
    assert CE.verificar_afirmacao({'id': 'x', 'texto': 't', 'fonte': 'https://e', 'evidencia_documental': [{**d, 'trecho': 'O canal tem 200 km de extensão'}]},
                                  raiz=tmp_path)['estado_verificacao'] == 'EVIDENCIA_NAO_CONFERE'
    assert CE.verificar_afirmacao({'id': 'x', 'texto': 't', 'fonte': 'https://e', 'evidencia_documental': [{**d, 'sha256': '0' * 64, 'trecho': 'O canal tem 193 km'}]},
                                  raiz=tmp_path)['motivos'] == ['DOCUMENTO_SHA_DIVERGENTE']
    assert CE.verificar_afirmacao({'id': 'x', 'texto': 't', 'fonte': 'https://e', 'valor': '250', 'evidencia_documental': [{**d, 'trecho': 'O canal tem 193 km de extensão'}]},
                                  raiz=tmp_path)['estado_verificacao'] == 'EVIDENCIA_NAO_CONFERE'
    assert CE.verificar_afirmacao({'id': 'x', 'texto': 't', 'fonte': 'https://e', 'contradicoes': [{'fonte': 'outra', 'resolvida': False}],
                                   'evidencia_documental': [{**d, 'trecho': 'O canal tem 193 km de extensão'}]}, raiz=tmp_path)['estado_verificacao'] == 'CONTRADITADA'


def test_direitos_nunca_inferidos_e_portao_fechado():
    base = {'origem': 'commons', 'proveniencia': 'https://commons.wikimedia.org/wiki/File:x', 'sha256': 'a' * 64}
    assert CE.avaliar_direitos(base)['estado_autorizacao'] == 'LICENCA_DESCONHECIDA'
    assert CE.avaliar_direitos({**base, 'licenca': 'CC BY 4.0'})['estado_autorizacao'] == 'ATRIBUICAO_AUSENTE'
    r = CE.avaliar_direitos({**base, 'licenca': 'CC BY 4.0', 'autor': 'Fulano'})
    assert r['estado_autorizacao'] == 'LICENCA_DECLARADA_PENDENTE_AUTORIZACAO' and r['uso_privado_permitido'] and not r['publicacao_permitida']
    pub = CE.avaliar_direitos({**base, 'licenca': 'CC0', 'autorizacao_publicacao': {'registro': 'dono 2026-12-03', 'sha256': 'a' * 64}})
    assert pub['publicacao_permitida']
    hold = json.loads((REPO / 'docs/arquitetura/PORTAO_CONSOLIDACAO_E405.json').read_text())
    g = CE.portao_producao([{'id': 'a', 'estado_verificacao': CE.VERIFICADA}], [pub], hold)
    assert g['producao_permitida'] is False and {'motivo': 'HOLD_DE_PRODUCAO'} in g['bloqueios']


# ───────────────────────── A1 modo 1: pauta automática ─────────────────────────
def test_pauta_com_mais_volume_bruto_perde_para_evidencia_melhor(tmp_path):
    caso, itf, r, d = _rodar('caso_a_geografia.json', tmp_path)
    s = {x['pauta']: x for x in r['sondagem']}
    assert s['caracas']['brutos'] > s['panama']['brutos']          # inicialmente "mais promissora" pelo volume
    assert s['caracas']['centrais_sustentaveis'] < s['caracas']['centrais']  # k2 não confere com o documento
    assert r['pauta'] == 'panama' and r['viavel'] and r['tentativas_pauta'] == [{'pauta': 'panama', 'viavel': True, 'capacidade_s': r['capacidade_revisada_s']}]
    assert r['verificacao']['p1'] == CE.VERIFICADA


# ───────────────────────── A2: inventário decide a próxima operação ─────────────────────────
def test_territorio_resolvido_pelo_atlas_sem_buscar_filmagem(tmp_path):
    caso, itf, r, d = _rodar('caso_a_geografia.json', tmp_path)
    prod = [x for x in r['decisoes'] if x['acao'] == 'PRODUZIR_COMPLEMENTO']
    assert {x['necessidade'] for x in prod} >= {'p1n1', 'p3n1', 'p3n2'} and all(x['motivo'] == 'HIERARQUIA_NATUREZA' for x in prod)
    # nenhuma inspeção de filmagem para necessidades cartográficas
    assert not [x for x in r['decisoes'] if x['acao'] == 'INSPECAO' and x['necessidade'] in ('p1n1', 'p3n1', 'p3n2')]
    # registro de navios usou mídia real revisada
    assert any(x['acao'] == 'INSPECAO' and x['necessidade'] == 'p2n1' and x['aprovado'] for x in r['decisoes'])
    est = {(i['necessidade'], i['estado']) for i in r['inventario']['itens']}
    assert ('p1n1', 'COMPLEMENTO_VALIDADO') in est and ('p2n1', 'REVISADA_APROVADA') in est


def test_mecanismo_recebe_complemento_apos_buscas_reais_sem_ganho_e_tema_preservado(tmp_path):
    caso, itf, r, d = _rodar('caso_b_engenharia.json', tmp_path)
    assert r['tema'] == caso['pautas'][0]['tema'] and r['pauta'] == 'suez'  # modo 2: assunto preservado
    s1 = [x for x in r['decisoes'] if x.get('necessidade') == 's1n1']
    assert any(x['acao'] == 'INSPECAO' and x['motivo'] == 'NAO_MOSTRA_O_REFERENTE' for x in s1)  # vídeos do Panamá rejeitados
    assert any(x['acao'] == 'PRODUZIR_COMPLEMENTO' and x['motivo'] == 'BUSCAS_REAIS_SEM_GANHO' and x['estado'] == 'VALIDADO' for x in s1)
    # afirmação com apenas URL sai da narrativa (não essencial), sem inventar evidência
    assert {'afirmacao': 's4', 'motivo': 'FONTE_SEM_EVIDENCIA_DOCUMENTAL'} in r['afirmacoes_removidas']
    assert 's1' in r['afirmacoes_mantidas'] and r['lacunas_essenciais'] == []


def test_acao_biologica_exige_registro_real(tmp_path):
    caso, itf, r, d = _rodar('caso_c_biologia.json', tmp_path)
    j1 = {(x.get('ref'), x.get('janela') and x['janela'][0]): x for x in r['decisoes'] if x.get('necessidade') == 'j1n1' and x['acao'] == 'INSPECAO'}
    assert j1[('nadando', 0.0)]['motivo'] == 'ACAO_SOLICITADA_NAO_OBSERVADA'       # mídia genérica
    assert j1[('animacao', 0.0)]['motivo'] == 'REPRESENTACAO_NAO_E_REGISTRO'      # animação não vira registro
    assert j1[('rede-real', 3.0)]['aprovado'] and not j1[('rede-real', 0.0)]['aprovado']  # só a janela da ação
    assert 'foto-bolhas' not in itf['provedores'][1].downloads  # foto não prova ação: nunca adquirida
    assert D.Diretor.decidir({'natureza': 'acao_especifica', 'mostrar': 'x', 'acao': 'soltando bolhas'}, {'mostra_referente': True, 'acoes_observadas': ['soltando bolhas'], 'qualidade': 1}, 'foto') == (False, 'FOTO_NAO_DEMONSTRA_ACAO')
    assert itf['nativos'].produzidos == []  # ação específica nunca recebe complemento
    assert ('j2n1', 'LACUNA_SEM_SOLUCAO') in {(i['necessidade'], i['estado']) for i in r['inventario']['itens']}
    assert r['afirmacoes_removidas'] == [{'afirmacao': 'j2', 'motivo': 'SEM_EVIDENCIA_VISUAL'}] and r['tema'] == caso['pautas'][0]['tema']


# ───────────────────────── A3: eficiência real da aquisição ─────────────────────────
def test_ciclo_de_aquisicao_com_falhas_cobertura_memoria_e_comparacao(tmp_path):
    memoria = {}
    caso, itf, r, d = _rodar('caso_c_biologia.json', tmp_path / 'r1', memoria=memoria)
    ef = r['eficiencia']
    assert ef['retentativas'] == 1 and ef['falhas']['FALHA_TEMPORARIA'] == 1          # falha temporária recuperada
    assert ef['falhas']['REFERENCIA_SEM_ARQUIVO'] >= 1 and ef['falhas']['FONTE_SEM_RESULTADOS'] >= 1
    assert ef['revisoes_evitadas_equivalencia'] >= 2                                   # cópia redimensionada não reinspecionada
    galeria = itf['provedores'][0]
    assert galeria.downloads == []                                                     # referência sem arquivo nunca baixada
    # segunda execução com a memória persistida: nenhuma nova chamada de visão
    caso2, itf2, r2, _ = _rodar('caso_c_biologia.json', tmp_path / 'r2', memoria=json.loads(json.dumps(memoria)))
    assert itf2['revisor'].chamadas == 0 and r2['eficiencia']['revisoes_evitadas_memoria'] == r['eficiencia']['revisoes']
    assert r2['afirmacoes_mantidas'] == r['afirmacoes_mantidas']
    # linha de base sem otimizações (mesmo diretor, otimizar=False)
    caso3, itf3, r3, _ = _rodar('caso_c_biologia.json', tmp_path / 'r3', otimizar=False)
    assert itf3['revisor'].chamadas > itf['revisor'].chamadas
    assert r3['afirmacoes_mantidas'] == r['afirmacoes_mantidas']


def test_cobertura_comprovada_interrompe_buscas(tmp_path):
    caso, itf, r, d = _rodar('caso_b_engenharia.json', tmp_path)
    # s3n1: a primeira foto pertinente cobriu; a cópia (mesma foto em outro arquivo) nem foi adquirida
    assert 'eg-sat' in itf['provedores'][0].downloads and 'eg-sat-copia' not in itf['provedores'][0].downloads
    assert r['eficiencia']['aquisicoes_evitadas'] >= 1


def test_rendimento_prioriza_sem_banir_e_sem_historico_nao_e_reprovacao():
    class P:
        def __init__(self, n, esp=()): self.nome, self.especialidades = n, esp
    R = D.Rendimento()
    for _ in range(4):
        R.registrar('fraca', 'registro', consultas=1, consultas_vazias=1)
    R.registrar('boa', 'registro', consultas=2, aprovados=2, segundos_uteis=6)
    ordem = sorted([P('fraca'), P('boa'), P('nova')], key=lambda p: R.prioridade(p, 'registro', 6), reverse=True)
    assert ordem[-1].nome == 'fraca' and {o.nome for o in ordem} == {'fraca', 'boa', 'nova'}
    assert R.prioridade(P('nova'), 'registro', 6) >= R.prioridade(P('fraca'), 'registro', 6)
    assert R.prioridade(P('esp', ('registro',)), 'registro', 6)[0] == 1.0  # especialista não é barrada por ranking fixo
