"""P22/P16/P12/P13 (3ª rodada): rota canônica única, E254 conectado, autorização,
retomada, perda total, invalidação seletiva e reexecução com originais recuperados.

Simulados SOMENTE: provedores, visão, nativos e narração (interfaces externas).
Planejador, persistência e invalidação são reais."""
import inspect
import json
import shutil
from pathlib import Path

import pytest
import yaml

from src.v4 import operacao_e405 as OP, rota_canonica_e405 as R

REPO = Path(__file__).resolve().parents[1]
CASOS = REPO / 'benchmarks/e405/casos_contrastantes'
WF = REPO / '.github/workflows/qa-documentario-integral-e254.yml'
pytestmark = pytest.mark.skipif(not shutil.which('ffmpeg'), reason='FFmpeg ausente')


@pytest.fixture(scope='module', autouse=True)
def _midia():
    from scripts.midia_sintetica_casos_e405 import gerar
    gerar()


def _run_steps():
    d = yaml.safe_load(WF.read_text())
    return [s.get('run', '') for s in d['jobs']['documentary']['steps']]


def test_workflow_e254_executa_as_etapas_pela_rota_canonica():
    runs = '\n'.join(_run_steps())
    for etapa in R.ETAPAS_REAIS:
        assert f'scripts.rota_canonica_e405 real stage_documental/e254 {etapa}' in runs
    # nenhuma decisão editorial chamada fora do Orquestrador
    assert 'python -m scripts.qa_revisao_documental_e247 "$E405_SPEC"' not in runs
    assert 'python -m scripts.qa_documentario_integral_e254 stage_documental/e254' not in runs
    assert 'qa_clean_compositor_e4022.mjs' not in runs
    corpo = (REPO / 'scripts/render_integral_e254.sh').read_text()
    for x in ('qa_clean_compositor_e4022.mjs', 'fiscalizar_cenas', 'restaurar_motion_documental', 'qa_deterministico_e405', 'qa_pixels_finais_e405', 'verificado=true'):
        assert x in corpo


def test_rotas_offline_e_real_compartilham_a_logica_editorial():
    from scripts import qa_documentario_integral_e254 as E
    from src.v4.formatos import ponte_cobertura_filme as P
    assert 'planejador_global_e405' in inspect.getsource(P.preparar_cobertura)  # autoridade de seleção única
    assert 'ponte_cobertura_filme' in inspect.getsource(E)                       # rota real usa a mesma ponte
    assert 'preparar_cobertura' in inspect.getsource(R.selecionar)               # rota offline idem
    assert 'POLITICA' in inspect.getsource(R.ingerir_revisao_real)               # mesma hierarquia do diretor


def test_etapa_externa_bloqueada_e_chamador_nao_amplia_autorizacao(tmp_path):
    (tmp_path / 'operacao.json').write_text('{}')
    with pytest.raises(OP.OperacaoBloqueada, match='EXTERNA'):
        R.executar_real(tmp_path, 'cobertura_midia', env={})
    o = OP.Orquestrador(tmp_path, autorizacao={'operacoes_externas': True, 'producao': True, 'publicacao': True}, env={})
    assert o.aut == {'operacoes_externas': False, 'producao': False, 'publicacao': False}
    with pytest.raises(OP.OperacaoBloqueada, match='PRODUCAO'):
        o.etapa('producao', lambda: pytest.fail('produziu'), producao=True)
    with pytest.raises(OP.OperacaoBloqueada, match='PUBLICACAO'):
        o.etapa('publicar', lambda: pytest.fail('publicou'), publicacao=True)
    a = OP.autorizacao_efetiva({})
    assert a['producao'] is False and a['publicacao'] is False and 'E405-HOLD-DE-PRODUCAO' in a['motivos']


def test_brief_inedito_sem_codigo_novo_e_tema_preservado(tmp_path):
    caso = json.loads((CASOS / 'caso_b_engenharia.json').read_text())
    caso['caso'] = 'inedito'
    caso['pautas'][0]['tema'] = 'Um canal sem degraus: o nível do mar em Suez'
    p = tmp_path / 'inedito.json'; p.write_text(json.dumps(caso, ensure_ascii=False))
    raiz = REPO / 'stage_documental' / 'teste_rota_inedito'
    shutil.rmtree(raiz, ignore_errors=True)
    o = R.executar(raiz, R.PerfilOffline(p, renderizar=False), ate='roteiro')
    assert [s for _, s in o.execucoes] == ['EXECUTADA'] * 5
    rot = json.loads((raiz / 'roteiro.json').read_text())
    assert rot['tema'] == caso['pautas'][0]['tema']
    assert 's4' not in [a for c in rot['capitulos'] for a in c['afirmacoes']]  # só-URL fora


def test_retomada_perda_total_e_invalidacao_seletiva_com_originais_recuperados(tmp_path):
    """Perda total após aquisição, revisão, complemento e narração; restauração só
    pelos objetos; depois uma etapa posterior é invalidada e REEXECUTADA com os
    originais recuperados (o preflight relê e confere o SHA de cada mídia)."""
    caso = CASOS / 'prova_60s_canais.json'
    raiz = REPO / 'stage_documental' / 'teste_rota_retomada'
    shutil.rmtree(raiz, ignore_errors=True)
    cofre = tmp_path / 'cofre'
    perfil = R.PerfilOffline(caso, renderizar=False)
    # interrupção: o runner morre depois da narração
    o1 = R.executar(raiz, perfil, cofre=cofre, ate='narracao')
    assert [n for n, _ in o1.execucoes][-1] == 'narracao'
    originais = sorted(p.relative_to(raiz).as_posix() for p in (raiz / 'originais').iterdir())
    assert any(x.startswith('originais/commons_busca-') for x in originais) and any(x.startswith('originais/nativo-') for x in originais)
    shutil.rmtree(raiz)                                    # perda TOTAL do diretório local
    o2 = R.executar(raiz, perfil, cofre=cofre)
    assert [s for n, s in o2.execucoes][:6] == ['REUTILIZADA'] * 6  # nada refeito até a narração
    assert sorted(p.relative_to(raiz).as_posix() for p in (raiz / 'originais').iterdir()) == originais
    assert ('planejamento_temporal', 'EXECUTADA') in o2.execucoes
    plano1 = (raiz / 'plano.json').read_bytes()
    # invalidação seletiva: adulterar a saída de uma etapa posterior
    (raiz / 'plano.json').write_text('{}')
    o3 = R.executar(raiz, perfil, cofre=cofre)
    st = dict(o3.execucoes)
    assert st['direcao'] == 'REUTILIZADA' and st['narracao'] == 'REUTILIZADA' and st['planejamento_temporal'] == 'EXECUTADA'
    assert (raiz / 'plano.json').read_bytes() == plano1 and json.loads((raiz / 'preflight.json').read_text())['pronto']


def test_selecao_global_chama_o_diretor_so_para_o_que_falta(tmp_path):
    raiz = REPO / 'stage_documental' / 'teste_rota_selecao'
    shutil.rmtree(raiz, ignore_errors=True)
    R.executar(raiz, R.PerfilOffline(CASOS / 'prova_60s_canais.json', renderizar=False), ate='selecao_global')
    cob = json.loads((raiz / 'cobertura.json').read_text())
    r0, r1 = cob['rodadas'][0], cob['rodadas'][-1]
    assert r0['lacunas'] and not r1['lacunas']                         # 1ª rodada reprovou, o laço resolveu
    assert {x['motivo'] for x in r0['lacunas']} >= {'QUALIDADE_INSUFICIENTE'}  # a6 (486 px) rejeitada pelo portão real
    esc = cob['escolhidos']
    assert not {'a11-g', 'a22-g'} & {v['source_id'] for v in esc.values()}  # duplicatas perceptuais de a5 nunca escolhidas
    assert 'secao_ar' not in {v['source_id'] for v in esc.values()}        # diagrama em árabe = mesma informação
    assert 'a3-g' not in {v['source_id'] for v in esc.values()}            # sem licença declarada
    assert cob['capacidade_s'] >= 60


def test_workflows_sem_chaves_duplicadas():
    """O GitHub rejeita chaves duplicadas (o PyYAML aceita): regressão do push da 3ª rodada."""
    class U(yaml.SafeLoader):
        pass

    def cm(loader, node, deep=False):
        keys = [loader.construct_object(k, deep=deep) for k, _ in node.value]
        assert len(keys) == len(set(keys)), f'chave duplicada em {node.start_mark}'
        return yaml.SafeLoader.construct_mapping(loader, node, deep)
    U.add_constructor(yaml.resolver.BaseResolver.DEFAULT_MAPPING_TAG, cm)
    for f in ('qa-documentario-integral-e254.yml', 'qa-consolidacao-offline-e405.yml'):
        yaml.load((REPO / '.github/workflows' / f).read_text(), Loader=U)
