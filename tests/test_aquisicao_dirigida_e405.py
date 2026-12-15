"""E405 4ª rodada — Tarefas A e B pela rota operacional real (E247 canônico).

Integration tests: the REAL executor ``scripts.qa_revisao_documental_e247`` runs
in the canonical mode; simulators exist only at the external boundaries
(search metadata, HTTP bytes, Gemini vision, ledgers) — see
``tests/harness_e247_e405.py``. Director, planner, inspector, checkpoints,
persistence and restoration are the production code.
"""
import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / 'tests'))
import harness_e247_e405 as H  # noqa: E402

VERDE, VERMELHO = (40, 200, 60), (200, 40, 40)


def _item(sid, titulo, desc, cor):
    return {'pagina': f'https://commons.wikimedia.org/wiki/File:{sid}.jpg', 'source_id': sid, 'titulo': titulo, 'desc': desc,
            'url': f'https://upload.wikimedia.org/fixture/{sid}.jpg', 'cor': list(cor)}


def caso_geografia():
    """Geografia (estuário): registro estático + território + segundo registro cujo
    primeiro candidato é reprovado pelo revisor."""
    case = {'id': 'geo', 'tema': 'Estuário controlado', 'publish': False,
            'fatos': [{'id': 'f1', 'tipo': 'fato_documental', 'descricao': 'Fato 1', 'fonte': 'https://example.org/1'},
                      {'id': 'f2', 'tipo': 'fato_documental', 'descricao': 'Fato 2', 'fonte': 'https://example.org/2'}],
            'necessidades': [
                {'id': 'n1', 'fatos': ['f1'], 'sujeito': 'estuary mouth', 'mostrar': 'estuary river mouth aerial', 'necessidade': 'registro',
                 'evidencia_visual': 'estatica', 'consultas_en': ['estuary river mouth aerial']},
                {'id': 'n2', 'fatos': ['f2'], 'sujeito': 'salt marsh', 'mostrar': 'salt marsh tidal channel', 'necessidade': 'registro',
                 'evidencia_visual': 'estatica', 'consultas_en': ['salt marsh tidal channel']},
                {'id': 'n3', 'fatos': ['f1'], 'sujeito': 'Chesapeake Bay', 'mostrar': 'mapa da baía', 'necessidade': 'territorio',
                 'evidencia_visual': 'estatica', 'consultas_en': ['chesapeake bay map']}],
            'chapters': [{'title': 'A', 'speech': 'Onde o rio encontra o mar forma-se um estuário amplo e cheio de vida.', 'needs': ['n1', 'n3']},
                         {'title': 'B', 'speech': 'Nas margens, marismas recebem a maré duas vezes ao dia.', 'needs': ['n2']}]}
    catalogo = [_item('EstuaryA', 'Estuary river mouth aerial view', 'aerial estuary river mouth', VERDE),
                _item('MarshBad', 'Salt marsh tidal channel wide', 'salt marsh tidal channel', VERMELHO),
                _item('MarshGood', 'Salt marsh tidal channel close', 'salt marsh tidal channel detail', VERDE)]
    return case, catalogo


def _cfg(tmp_path, case, catalogo, *, saida, **kw):
    spec = tmp_path / 'spec.json'
    spec.write_text(json.dumps({'publish': False, 'cases': [case]}))
    return {'spec': str(spec), 'saida': saida, 'caso': case['id'], 'catalogo': catalogo, **kw}


@pytest.fixture
def stage(tmp_path):
    """The film bridge only accepts originals under ``stage_documental/`` (relative
    to the repository), exactly like the E254 workflow; use a unique folder."""
    rel = Path('stage_documental') / ('teste-e405-' + tmp_path.name)
    shutil.rmtree(REPO / rel, ignore_errors=True)
    yield rel
    shutil.rmtree(REPO / rel, ignore_errors=True)


@pytest.fixture
def isolado(monkeypatch):
    monkeypatch.chdir(REPO)
    """In-process runs patch module attributes; restore them afterwards."""
    from src.v4 import acervo_v4 as A, orcamento_visao as OV, fontes_catalogos_e405 as FC
    from src import acervo, gemini
    import src.caixa as caixa
    from scripts import orcamento_documental_e405 as Budget
    for mod, nome in ((A, 'fontes_documentais'), (acervo, '_commons_infos'), (gemini, 'json_visao'), (Budget, 'Transporte'),
                      (OV, 'saldo'), (OV, 'reservar'), (OV, 'liquidar'), (caixa, 'faturamento'), (FC, 'discover'), (FC, 'acquisition_leads')):
        monkeypatch.setattr(mod, nome, getattr(mod, nome))
    monkeypatch.setattr(Budget.Store, 'connect', Budget.Store.connect)
    for k in ('CORINGA_ACQUISITION_SCOPE', 'CORINGA_ACQUISITION_ATTEMPT', 'GH_TOKEN', 'CORINGA_E405_CANONICAL', 'CORINGA_SEM_COTA_DOCUMENTAL',
              'CORINGA_AUTORIZACAO_VISAO', 'CORINGA_E405_OBJETOS_AQUISICAO'):
        monkeypatch.delenv(k, raising=False)
    monkeypatch.setattr(sys, 'argv', list(sys.argv))
    # the harness writes the canonical-mode variables into os.environ: restore the
    # WHOLE environment afterwards (delenv of an absent key is not recorded)
    import os
    antes = dict(os.environ)
    yield monkeypatch
    os.environ.clear(); os.environ.update(antes)


def test_diretor_comanda_a_aquisicao_real_e_reage_a_revisao(tmp_path, isolado, stage):
    from src.v4.formatos import asset_first_e405 as AF, revisao_documental as R
    isolado.setattr(AF, 'run', lambda *a, **k: pytest.fail('laço asset-first executado em paralelo ao diretor'))
    isolado.setattr(R, 'cobertura_progressiva', lambda *a, **k: pytest.fail('agendador legado executado em paralelo ao diretor'))
    case, catalogo = caso_geografia()
    # This test exercises director authority and rejection/retry, not the
    # landscape geometry veto. Provide genuine portrait fixture bytes and
    # matching dimensions; the 45% veto remains tested in test_cinema_e409.
    for item in catalogo:
        item['size'] = (1080, 1920)
    # The canonical director now consumes the actual editorial policy rather
    # than merely detecting its presence. Use a valid policy, not an empty
    # sentinel; keep both competing controllers forbidden above.
    case['editorial_asset_first'] = {
        'schema': AF.VERSION, 'core_units': ['f1:1', 'f2:1'], 'motion_units': [],
        'subject_queries': ['estuary river mouth aerial'],
        'review_units': {'n1': 'f1:1', 'n2': 'f2:1'},
        'complement_units': {'n3': 'f1:1'},
    }
    cont = H.executar(_cfg(tmp_path, case, catalogo, saida=str(stage)))
    out = REPO / stage
    rel = json.loads((out / 'diretor-aquisicao-e405.json').read_text())
    rev = json.loads((out / 'revisao.json').read_text())
    assert rel['autoridade'] == 'DIRETOR_E405' and rel['laco_legado_executado'] is False
    assert rev['diretor_aquisicao']['autoridade'] == 'DIRETOR_E405'
    assert rev['asset_first']['authority'] == 'DIRETOR_E405'
    assert {o['id']: o['unit'] for o in rev['asset_first']['options']} == {'n1':'f1:1','n2':'f2:1','n3':'f1:1'}
    assert not json.loads((out / 'diagnostico-editorial-e405.json').read_text())['applied']
    estados = {r['necessidade_id']: r['estado'] for r in rev['cobertura']}
    assert estados == {'n1': 'CANDIDATO_PRIVADO_REVISADO', 'n2': 'CANDIDATO_PRIVADO_REVISADO', 'n3': 'DELEGAR_ATLAS'}
    # território: inventário decide ANTES da aquisição (nenhuma busca de filmagem para o mapa)
    assert not any('chesapeake' in q.casefold() for q in cont['buscas'])
    # revisão reprovada -> a próxima operação do diretor é outro candidato da MESMA necessidade
    dec = rel['decisoes']
    i_rej = next(i for i, d in enumerate(dec) if d.get('acao') == 'ROTA' and d['necessidade'] == 'n2')
    trilha_n2 = next(r for r in rev['cobertura'] if r['necessidade_id'] == 'n2')['rodadas'][0]['cobertura']['trilha']
    assert [t['decisao']['estado'] for t in trilha_n2][-1] == 'PERTINENTE_PRIVADO'
    assert any(t['decisao']['estado'] == 'INSUFICIENTE' for t in trilha_n2) or len(trilha_n2) == 1
    assert i_rej >= 0
    # cada original baixado uma vez; uma chamada de visão por revisão (sem chamadas redundantes)
    assert len(cont['downloads']) == len(set(cont['downloads']))
    assert len(cont['visao']) == sum(len(r['rodadas'][0]['cobertura']['trilha']) for r in rev['cobertura'] if r['rodadas'])
    # o planejador global é a autoridade de seleção
    assert set(rel['plano_global']['escolhidas']) == {'n1', 'n2'}, rel['plano_global']
    assert rel['contadores']['avaliacoes_planejador'] >= 2
    assert rev['publish'] is False


def _subprocesso(cfg, tmp_path, nome):
    p = tmp_path / (nome + '.json')
    cfg = {**cfg, 'saida_contadores': str(tmp_path / (nome + '-contadores.json'))}
    p.write_text(json.dumps(cfg))
    r = subprocess.run([sys.executable, str(REPO / 'tests/harness_e247_e405.py'), str(p)], cwd=REPO, capture_output=True, text=True, timeout=600)
    return r, json.loads(Path(cfg['saida_contadores']).read_text())


def test_interrupcao_dura_durante_aquisicao_retoma_do_cofre_sem_repetir(tmp_path, stage):
    """Tarefa B: o executor é MORTO (os._exit, sem finally) no meio de uma revisão;
    o diretório local é apagado; a nova execução restaura do cofre (transporte
    local com o contrato do cofre) os originais e revisões concluídas, continua
    a partir das lacunas restantes e não repete download, busca nem visão."""
    case, catalogo = caso_geografia()
    catalogo[1]['titulo'], catalogo[1]['desc'] = 'Salt marsh tidal channel wide', 'salt marsh tidal channel aerial'
    catalogo[2]['titulo'], catalogo[2]['desc'] = 'Salt marsh close view', 'tidal channel detail'
    cofre = tmp_path / 'cofre'
    cfg = _cfg(tmp_path, case, catalogo, saida=str(stage), cofre_dir=str(cofre), matar_apos_rejeicao=True)
    r1, c1 = _subprocesso(cfg, tmp_path, 'execucao1')
    assert r1.returncode == 137, r1.stderr[-2000:]
    assert len(c1['visao']) == 3 and c1['rejeicoes'] == 1          # 3ª revisão interrompida no meio
    from src.v4.checkpoint_incremental_e405 import ObjetosPersistentes, TransporteLocal
    remoto = ObjetosPersistentes(TransporteLocal(cofre), raiz=REPO / stage)
    prog_rel = 'aquisicao-persistente/progresso.json'
    assert prog_rel in remoto.mapa
    tmp = tmp_path / 'p.json'; TransporteLocal(cofre).baixar(remoto.mapa[prog_rel]['objeto'], tmp)
    concl = json.loads(tmp.read_text())['concluidas'].values()
    assert sorted((e['necessidade_id'], e['estado']) for e in concl) == [('n1', 'PERTINENTE_PRIVADO'), ('n2', 'INSUFICIENTE')]
    # a revisão interrompida NÃO está no diário (nunca vira evidência aprovada)
    assert not any(e['identidade'][1] == 'MarshGood' for e in concl)
    # perda total do diretório local
    shutil.rmtree(REPO / stage)
    r2, c2 = _subprocesso({**cfg, 'matar_apos_rejeicao': False, 'tentativa': 'fixture-attempt-2'}, tmp_path, 'execucao2')
    assert r2.returncode == 0, r2.stderr[-3000:]
    assert 'E405 AQUISICAO RETOMADA' in r2.stdout
    url = {it['source_id']: it['url'] for it in catalogo}
    assert c2['downloads'] == [url['MarshGood']]                    # só o que não foi concluído
    assert len(c2['visao']) == 1                                    # aprovação de n1 refeita do armazenado, sem visão
    assert not set(c2['buscas']) & set(c1['buscas'])                # nenhuma busca repetida
    rev = json.loads((REPO / stage / 'revisao.json').read_text())
    est = {r['necessidade_id']: r['estado'] for r in rev['cobertura']}
    assert est == {'n1': 'CANDIDATO_PRIVADO_REVISADO', 'n2': 'CANDIDATO_PRIVADO_REVISADO', 'n3': 'DELEGAR_ATLAS'}
    n1 = next(r for r in rev['cobertura'] if r['necessidade_id'] == 'n1')
    c = next(c for c in n1['rodadas'][0]['pesquisa']['candidatos'] if c['decisao']['estado'] == 'PERTINENTE_PRIVADO')
    assert c['fonte'] == 'biblioteca_v3' and c.get('revisao_reutilizada') is True
    rel = json.loads((REPO / stage / 'diretor-aquisicao-e405.json').read_text())
    # diário: as 2 conclusões da 1ª execução + a revisão refeita (MarshGood) + a
    # reconfirmação de n1 a partir do original restaurado (sem visão)
    assert rel['persistencia']['concluidas_no_diario'] == 4 and rel['persistencia']['descargas'] >= 1
    # MarshBad (reprovado e concluído) nunca reinspecionado
    trilha = next(r for r in rev['cobertura'] if r['necessidade_id'] == 'n2')['rodadas'][0]['cobertura']['trilha']
    assert [t['key'][1] for t in trilha] == ['MarshGood']


def caso_engenharia():
    """Engenharia (hidrelétrica reversível): o mecanismo de bombeamento não tem
    registro literal no catálogo -> após buscas reais sem ganho o diretor encaminha
    o complemento nativo existente e para de procurar filmagem literal."""
    case = {'id': 'eng', 'tema': 'Hidrelétrica reversível controlada', 'publish': False,
            'fatos': [{'id': 'f1', 'tipo': 'fato_documental', 'descricao': 'Fato 1', 'fonte': 'https://example.org/1'},
                      {'id': 'f2', 'tipo': 'fato_documental', 'descricao': 'Fato 2', 'fonte': 'https://example.org/2'}],
            'necessidades': [
                {'id': 'e1', 'fatos': ['f1'], 'sujeito': 'upper reservoir dam', 'mostrar': 'upper reservoir dam concrete', 'necessidade': 'registro',
                 'evidencia_visual': 'estatica', 'consultas_en': ['upper reservoir dam concrete']},
                {'id': 'e2', 'fatos': ['f2'], 'sujeito': 'pumped storage cycle', 'mostrar': 'water pumped uphill at night', 'necessidade': 'lacuna_explicativa',
                 'lacuna': 'ciclo de bombeamento e geração', 'evidencia_visual': 'estatica', 'consultas_en': ['pumped storage pumping cycle diagram']}],
            'chapters': [{'title': 'A', 'speech': 'No alto da montanha, um reservatório guarda água para gerar energia.', 'needs': ['e1']},
                         {'title': 'B', 'speech': 'À noite, a água é bombeada de volta para cima usando energia barata.', 'needs': ['e2']}]}
    catalogo = [_item('DamTop', 'Upper reservoir dam concrete wall', 'upper reservoir dam concrete', VERDE),
                _item('DamOther', 'Concrete dam spillway', 'reservoir spillway concrete', VERMELHO)]
    return case, catalogo


def caso_biologia():
    """Biologia animal (jubartes): a AÇÃO específica (rede de bolhas) exige vídeo;
    fotos encontradas são descartadas sem download; o registro estático é aceito."""
    case = {'id': 'bio', 'tema': 'Jubartes controladas', 'publish': False,
            'fatos': [{'id': 'f1', 'tipo': 'fato_documental', 'descricao': 'Fato 1', 'fonte': 'https://example.org/1'},
                      {'id': 'f2', 'tipo': 'fato_documental', 'descricao': 'Fato 2', 'fonte': 'https://example.org/2'}],
            'necessidades': [
                {'id': 'b1', 'fatos': ['f1'], 'sujeito': 'humpback whale', 'mostrar': 'humpback whale breaching ocean', 'necessidade': 'registro',
                 'evidencia_visual': 'estatica', 'consultas_en': ['humpback whale breaching ocean']},
                {'id': 'b2', 'fatos': ['f2'], 'sujeito': 'bubble net feeding', 'mostrar': 'humpback whales bubble net feeding', 'necessidade': 'registro',
                 'evidencia_visual': 'movimento', 'consultas_en': ['humpback whales bubble net feeding']}],
            'chapters': [{'title': 'A', 'speech': 'A jubarte salta e cai de costas no oceano aberto.', 'needs': ['b1']},
                         {'title': 'B', 'speech': 'Em grupo, elas cercam cardumes com uma rede de bolhas.', 'needs': ['b2']}]}
    catalogo = [_item('WhaleBreach', 'Humpback whale breaching ocean', 'humpback whale breaching ocean surface', VERDE),
                _item('BubblePhoto', 'Humpback whales bubble net feeding', 'bubble net feeding humpback whales photo', VERDE)]
    return case, catalogo


def test_engenharia_mecanismo_sem_registro_vai_ao_complemento_apos_buscas_sem_ganho(tmp_path, isolado, stage):
    case, catalogo = caso_engenharia()
    cont = H.executar(_cfg(tmp_path, case, catalogo, saida=str(stage)))
    rel = json.loads((REPO / stage / 'diretor-aquisicao-e405.json').read_text())
    rev = json.loads((REPO / stage / 'revisao.json').read_text())
    row = {r['necessidade_id']: r for r in rev['cobertura']}
    assert row['e1']['estado'] == 'CANDIDATO_PRIVADO_REVISADO'
    assert row['e2']['estado'] == 'LACUNA_PENDENTE' and row['e2']['diretor_e405']['proxima_acao'] == 'PRODUZIR_COMPLEMENTO_NATIVO'
    enc = [d for d in rel['decisoes'] if d.get('acao') == 'ENCAMINHAR_COMPLEMENTO_NATIVO']
    assert [d['necessidade'] for d in enc] == ['e2'] and enc[0]['motivo'] == 'BUSCAS_REAIS_SEM_GANHO'
    # depois do encaminhamento o diretor não faz mais nenhuma busca literal para e2
    i = next(k for k, d in enumerate(rel['decisoes']) if d.get('acao') == 'ENCAMINHAR_COMPLEMENTO_NATIVO')
    assert not any(d.get('necessidade') == 'e2' and d.get('acao') == 'ROTA' for d in rel['decisoes'][i + 1:])
    # o diretor de entregas (etapa inventario_diretor) lê a mesma decisão
    from src.v4 import rota_canonica_e405 as RC
    raiz = REPO / stage
    RC.ingerir_revisao_real(raiz)
    dec = json.loads((raiz / 'decisao-diretor.json').read_text())
    assert dec['complementos_necessarios'] == ['e2']


def test_biologia_acao_exige_video_foto_descartada_sem_download(tmp_path, isolado, stage):
    case, catalogo = caso_biologia()
    cont = H.executar(_cfg(tmp_path, case, catalogo, saida=str(stage)))
    rel = json.loads((REPO / stage / 'diretor-aquisicao-e405.json').read_text())
    rev = json.loads((REPO / stage / 'revisao.json').read_text())
    row = {r['necessidade_id']: r for r in rev['cobertura']}
    assert row['b1']['estado'] == 'CANDIDATO_PRIVADO_REVISADO'
    assert row['b2']['estado'] == 'LACUNA_PENDENTE'          # sem vídeo real revisado: lacuna precisa, nunca uma foto
    url = {it['source_id']: it['url'] for it in catalogo}
    assert url['BubblePhoto'] not in cont['downloads']       # inventário decide DURANTE a aquisição: sem download inútil
    assert len(cont['visao']) == 1
    assert row['b2']['diretor_e405']['proxima_acao'] == 'LACUNA'   # ação específica nunca vira complemento


def test_conflito_do_plano_global_dispara_alternativa_admissivel(tmp_path, isolado, stage):
    """O mesmo original é aprovado para duas necessidades: o planejador global usa-o
    em uma só; o diretor replaneja a outra excluindo o original em uso e revisa a
    alternativa admissível (sem novo download do original compartilhado)."""
    case, catalogo = caso_geografia()
    case['necessidades'][1].update(mostrar='estuary river mouth aerial view', sujeito='estuary river mouth',
                                   consultas_en=['estuary river mouth aerial view'])
    catalogo = [catalogo[0], _item('EstuaryAlt', 'Estuary channel', 'river estuary channel seen from boat', VERDE)]
    cont = H.executar(_cfg(tmp_path, case, catalogo, saida=str(stage)))
    rel = json.loads((REPO / stage / 'diretor-aquisicao-e405.json').read_text())
    assert set(rel['plano_global']['escolhidas']) == {'n1', 'n2'}
    rep = [d for d in rel['decisoes'] if d.get('acao') == 'REPLANEJAR_ALTERNATIVA']
    assert rep and rep[0]['motivo'] == 'APROVADA_NAO_SELECIONADA_PELO_PLANO_GLOBAL'
    rev = json.loads((REPO / stage / 'revisao.json').read_text())
    usados = {r['necessidade_id']: r['selecionado'][1] for r in rev['cobertura'] if r['estado'] == 'CANDIDATO_PRIVADO_REVISADO'}
    escolhidos = rel['plano_global']['escolhidas']
    assert len(escolhidos) == 2 and len(cont['downloads']) == len(set(cont['downloads'])) == 2
    n2 = next(r for r in rev['cobertura'] if r['necessidade_id'] == rep[0]['necessidade'])
    assert [t['key'][1] for t in n2['rodadas'][0]['cobertura']['trilha']][-1] == 'EstuaryAlt'


def test_original_maior_que_40mb_persistido_segmentado_e_restaurado_sem_novo_download(tmp_path, stage):
    from src.v3 import pacote_biblioteca as PB
    from src.v4.checkpoint_incremental_e405 import ObjetosPersistentes, TransporteLocal
    case, catalogo = caso_geografia()
    catalogo[0] = {**_item('EstuaryBig', 'Estuary river mouth aerial view', 'aerial estuary river mouth', VERDE), 'grande': True}
    catalogo[0]['url'] = catalogo[0]['url'].replace('.jpg', '.png'); catalogo[0]['pagina'] = catalogo[0]['pagina'].replace('.jpg', '.png')
    cofre = tmp_path / 'cofre'
    cfg = _cfg(tmp_path, case, catalogo, saida=str(stage), cofre_dir=str(cofre))
    r1, c1 = _subprocesso(cfg, tmp_path, 'grande1')
    assert r1.returncode == 0, r1.stderr[-2000:]
    mapa = ObjetosPersistentes(TransporteLocal(cofre), raiz=REPO / stage).mapa
    # the existing package export (E250/P08) segments the original; every vault
    # object stays <= 40 MB and the index records the segments
    assert all(v['bytes'] <= PB.PARTE_MAX for v in mapa.values()) and all(
        all(p['bytes'] <= PB.PARTE_MAX for p in v.get('partes', [])) for v in mapa.values())
    idx_rel = [k for k in mapa if k.startswith('aquisicao-persistente/pacotes/') and k.endswith('/index.json')]
    segmentados = []
    for k in idx_rel:
        tmpi = tmp_path / 'idx.json'; TransporteLocal(cofre).baixar(mapa[k]['objeto'], tmpi)
        segmentados += [e for e in json.loads(tmpi.read_text())['arquivos'] if e.get('partes')]
    assert segmentados and all(e['bytes'] > 40_000_000 for e in segmentados)
    assert all(any(k.endswith('/' + p['arquivo']) for k in mapa) for e in segmentados for p in e['partes'])
    enviados_1 = sorted(n for n in TransporteLocal(cofre).listar() if n.startswith('obj-'))
    shutil.rmtree(REPO / stage)
    r2, c2 = _subprocesso({**cfg, 'tentativa': 'fixture-attempt-2'}, tmp_path, 'grande2')
    assert r2.returncode == 0, r2.stderr[-3000:]
    assert c2['downloads'] == [] and c2['visao'] == [] and c2['buscas'] == []
    rev = json.loads((REPO / stage / 'revisao.json').read_text())
    est = {r['necessidade_id']: r['estado'] for r in rev['cobertura']}
    assert est['n1'] == est['n2'] == 'CANDIDATO_PRIVADO_REVISADO'
    # bytes idênticos não foram reenviados: só manifestos/diário novos
    novos = sorted(n for n in TransporteLocal(cofre).listar() if n.startswith('obj-') and n not in enviados_1)
    grandes = {mapa[k]['objeto'] for k in mapa if any(k.endswith('/' + p['arquivo']) for e in segmentados for p in e['partes'])}
    assert grandes and not grandes & set(novos)


def test_rota_operacional_real_interrompida_na_aquisicao_retoma_pelo_cofre_da_etapa(tmp_path, stage, monkeypatch):
    """A etapa real ``cobertura_midia`` (executar_real, portão real de validação
    privada) lança o E247 com o cofre da etapa; o executor é morto no meio de uma
    revisão; o estágio local é apagado; a etapa é executada de novo pela rota e
    retoma do mesmo cofre (mesmo espaço de chaves da etapa)."""
    import os
    from src.v4 import rota_canonica_e405 as RC
    from src.v4.checkpoint_incremental_e405 import TransporteLocal
    sys.path.insert(0, str(REPO / 'tests'))
    from test_rota_canonica_e405 import _env_validacao_privada_e405
    monkeypatch.chdir(REPO)
    case, catalogo = caso_geografia()
    catalogo[1]['titulo'], catalogo[1]['desc'] = 'Salt marsh tidal channel wide', 'salt marsh tidal channel aerial'
    catalogo[2]['titulo'], catalogo[2]['desc'] = 'Salt marsh close view', 'tidal channel detail'
    spec = tmp_path / 'spec.json'; spec.write_text(json.dumps({'publish': False, 'cases': [case]}))
    env = {**_env_validacao_privada_e405(), 'E405_SPEC': str(spec), 'E405_CASE': case['id']}
    cofre = TransporteLocal(tmp_path / 'cofre')
    execucoes = []

    def sh(cmd, e):
        assert e['CORINGA_E405_OBJETOS_AQUISICAO'] == 'dir:' + str(cofre.raiz)
        n = len(execucoes)
        cfg = {'catalogo': catalogo, 'matar_apos_rejeicao': n == 0, 'tentativa': f'rota-{n}', 'saida_contadores': str(tmp_path / f'rota{n}.json')}
        p = tmp_path / f'rota{n}-cfg.json'; p.write_text(json.dumps(cfg))
        r = subprocess.run([sys.executable, str(REPO / 'tests/harness_e247_e405.py'), '--como-e247', str(p), *cmd[3:]],
                           cwd=REPO, env={**os.environ, **e}, capture_output=True, text=True, timeout=600)
        execucoes.append(r)
        if r.returncode:
            raise subprocess.CalledProcessError(r.returncode, cmd, r.stdout, r.stderr)
    monkeypatch.setattr(RC, '_sh', sh)
    raiz = stage            # relative, exactly like the workflow (stage_documental/e254)
    raiz.mkdir(parents=True)
    (raiz / 'operacao.json').write_text('{}')
    with pytest.raises(subprocess.CalledProcessError):
        RC.executar_real(raiz, 'cobertura_midia', env=env, transporte=cofre)
    assert execucoes[0].returncode == 137
    shutil.rmtree(raiz); raiz.mkdir(parents=True); (raiz / 'operacao.json').write_text('{}')
    o = RC.executar_real(raiz, 'cobertura_midia', env=env, transporte=cofre)
    assert o.execucoes == [('cobertura_midia', 'EXECUTADA')]
    c2 = json.loads((tmp_path / 'rota1.json').read_text())
    assert len(c2['downloads']) == 1 and len(c2['visao']) == 1 and c2['buscas'] == []
    rev = json.loads((raiz / 'revisao.json').read_text())
    assert {r['necessidade_id']: r['estado'] for r in rev['cobertura']} == {
        'n1': 'CANDIDATO_PRIVADO_REVISADO', 'n2': 'CANDIDATO_PRIVADO_REVISADO', 'n3': 'DELEGAR_ATLAS'}
    # etapa seguinte pela mesma rota: o diretor lê o resultado e decide os complementos
    def sem_rede(url):
        raise OSError('sem rede no teste')
    RC.executar_real(raiz, 'inventario_diretor', env=env, transporte=cofre, obter_documento=sem_rede)
    dec = json.loads((raiz / 'decisao-diretor.json').read_text())
    assert dec['complementos_necessarios'] == ['n3']
    # nova perda total: a etapa inteira é reutilizada a partir do cofre, sem relançar o executor
    shutil.rmtree(raiz); raiz.mkdir(parents=True); (raiz / 'operacao.json').write_text('{}')
    o = RC.executar_real(raiz, 'cobertura_midia', env=env, transporte=cofre)
    assert o.execucoes == [('cobertura_midia', 'REUTILIZADA')] and len(execucoes) == 2


def test_sem_cota_fixa_de_buscas_parada_por_falta_de_progresso():
    """Unidade do laço do diretor (interfaces de fronteira falsas): a busca por
    necessidade continua enquanto a agenda de fontes produz candidatos e para por
    agenda esgotada ou 3 lotes consecutivos sem ganho — nunca por número fixo."""
    from src.v4 import aquisicao_dirigida_e405 as AQ
    n = {'id': 'x', 'fatos': ['f'], 'mostrar': 'river delta aerial', 'sujeito': 'river delta', 'necessidade': 'registro',
         'evidencia_visual': 'estatica', 'pesquisa': {'consultas_en': ['river delta aerial']}}
    case = {'chapters': [{'speech': 'Um delta de rio visto do alto.', 'needs': ['x']}]}

    def amb(rodadas_produtivas, rodadas_total):
        k = {'i': 0}
        def buscar(need, somente_video=False):
            k['i'] += 1
            if k['i'] > rodadas_total:
                return [], []
            c = [{'fonte': 'commons', 'source_id': f"c{k['i']}", 'tipo': 'foto', 'titulo': 'river delta aerial', 'descricao': 'river delta aerial'}] if k['i'] <= rodadas_produtivas else []
            return c, [{'fonte': 'commons', 'consulta': 'q', 'estado': 'OK'}]
        a = AQ.Ambiente(local=lambda n: [], inspecionar=lambda c, n: {'estado': 'INSUFICIENTE', 'motivo': 'SEM_PERTINENCIA'},
                        planejar=lambda rev: ({}, {'lacunas': []}), pode_continuar=lambda: True, buscar=buscar)
        return a, k
    a, k = amb(rodadas_produtivas=11, rodadas_total=11)
    d = AQ.DiretorAquisicao(case, [n], a); r = d.executar()
    assert k['i'] == 12 and d.cont['inspecoes'] == 11            # 11 lotes produtivos (> antigo teto de 8) e fim pela agenda
    assert any(x.get('motivo') == 'AGENDA_DE_FONTES_ESGOTADA' for x in r['decisoes'])
    a, k = amb(rodadas_produtivas=2, rodadas_total=50)
    d = AQ.DiretorAquisicao(case, [n], a); r = d.executar()
    assert k['i'] == 5                                          # 2 produtivos + 3 consecutivos sem ganho
    assert any(x.get('motivo') == 'SEM_PROGRESSO_EM_LOTES_CONSECUTIVOS' for x in r['decisoes'])



def test_diretor_reabre_necessidade_escolhida_quando_falta_tempo():
    from src.v4 import aquisicao_dirigida_e405 as AQ
    n = {'id':'n','fatos':['f'],'mostrar':'river delta aerial','sujeito':'river delta',
         'necessidade':'registro','evidencia_visual':'estatica','pesquisa':{'consultas_en':['river delta aerial']}}
    case = {'chapters':[{'speech':'Um delta de rio visto do alto.','needs':['n']}]}
    amb = AQ.Ambiente(local=lambda n: [], inspecionar=lambda c,n: {},
                       planejar=lambda rev: ({},{}), pode_continuar=lambda: True)
    d = AQ.DiretorAquisicao(case,[n],amb)
    target = d.est_cap[0]
    d.chosen = {'n':{'cap':target-1}}
    assert 'n' in d.lacunas()
    d.chosen['n']['cap']=target
    assert 'n' not in d.lacunas()


def test_acervo_longo_nao_impede_rota_externa_e_cache_ausente_nao_reprova():
    from src.v4 import aquisicao_dirigida_e405 as AQ
    n={'id':'n','fatos':['f'],'mostrar':'river delta aerial','sujeito':'river delta','necessidade':'registro',
       'evidencia_visual':'estatica','pesquisa':{'consultas_en':['river delta aerial']}}
    case={'chapters':[{'speech':'Um delta de rio visto do alto.','needs':['n']}]}
    def c(i,source='biblioteca_v3'):
        return {'fonte':source,'source_id':str(i),'tipo':'foto','titulo':'river delta aerial','descricao':'river delta aerial'}
    inspected=[]
    def inspect(item,need):
        inspected.append(item['fonte'])
        if item['fonte']=='biblioteca_v3':return {'estado':'ORCAMENTO','motivo':'ANALISE_COMPATIVEL_NAO_DISPONIVEL'}
        return {'estado':'PERTINENTE_PRIVADO','necessidade_id':'n','revisao_id':'ok','publicar':False,'direitos_aprovados':False}
    amb=AQ.Ambiente(local=lambda n:[c(i) for i in range(40)],inspecionar=inspect,planejar=lambda rev:({},{}),
                    pode_continuar=lambda:True,referencias=lambda n:[c('remote','commons')],buscar=lambda n,**kw:([c('remote','commons')],[]))
    n['referencias_commons']=['https://example.org/reference']
    d=AQ.DiretorAquisicao(case,[n],amb)
    # §737: discovery precedes inspection while the queue has no external lead,
    # so the external reference is found BEFORE the 40 unreviewed local items.
    assert d.passo('n')=='ROTA'          # local
    assert d.passo('n')=='ROTA'          # referencias (external) preempts local inspection
    assert d.cont['rotas_intercaladas']==1 and d.cont['descoberta_antes_de_inspecao']==1
    assert d.passo('n')=='ADIADA'        # fair share, tie -> local (no download); cache miss is pending, never a rejection
    assert d.cont['rejeicoes']==0 and d.cont['adiadas_sem_revisao']==1
    assert d.passo('n')=='APROVADA'      # external gets the next turn, not after 40 local items
    assert inspected==['biblioteca_v3','commons']
    assert d.classes['PENDENTE_ANALISE']==1 and d.classes['REJEICAO_EDITORIAL']==0


def test_necessidade_dinamica_persistida_e_retomada_sem_repetir_revisoes(tmp_path, stage):
    """§737 C3 pela rota real (E247 canônico): uma frase sem necessidade registrada
    ganha necessidade dinâmica; após perda total do diretório local, a retomada
    restaura do cofre a MESMA necessidade (ID estável) e suas revisões concluídas,
    sem nova visão para elas."""
    from src.v4.formatos import asset_first_e405 as AF
    case, catalogo = caso_geografia()
    case['fatos'][1]['descricao'] = 'Fato 2. As marismas recebem a maré.'
    case['editorial_asset_first'] = {
        'schema': AF.VERSION, 'core_units': ['f1:1', 'f2:1'], 'motion_units': [],
        'subject_queries': ['salt marsh tidal channel'],
        'review_units': {'n1': 'f1:1', 'n2': 'f2:1'}, 'complement_units': {'n3': 'f1:1'},
    }
    cofre = tmp_path / 'cofre'
    cfg = _cfg(tmp_path, case, catalogo, saida=str(stage), cofre_dir=str(cofre))
    r1, c1 = _subprocesso(cfg, tmp_path, 'execucao1')
    assert r1.returncode == 0, r1.stderr[-3000:]
    rev1 = json.loads((REPO / stage / 'revisao.json').read_text())
    est1 = {r['necessidade_id']: r['estado'] for r in rev1['cobertura']}
    assert 'dyn-f2-2' in est1
    assert rev1['case']['editorial_asset_first']['review_units']['dyn-f2-2'] == 'f2:2'
    rel1 = json.loads((REPO / stage / 'diretor-aquisicao-e405.json').read_text())
    assert 'dyn-f2-2' in rel1['necessidades_dinamicas']
    assert any(x['acao'] == 'REALIMENTACAO_NARRATIVA' for x in rel1['decisoes'])
    shutil.rmtree(REPO / stage)
    r2, c2 = _subprocesso({**cfg, 'tentativa': 'fixture-attempt-2'}, tmp_path, 'execucao2')
    assert r2.returncode == 0, r2.stderr[-3000:]
    assert 'E405 AQUISICAO RETOMADA' in r2.stdout
    rev2 = json.loads((REPO / stage / 'revisao.json').read_text())
    est2 = {r['necessidade_id']: r['estado'] for r in rev2['cobertura']}
    assert est2 == est1
    assert len(c2["visao"]) == 0, "revisões concluídas não podem gastar visão de novo"
    rel2 = json.loads((REPO / stage / "diretor-aquisicao-e405.json").read_text())
    assert not set(c2['buscas']) & set(c1['buscas'])



def test_parada_preserva_cache_exato_sem_decodificar_fila_pendente():
    from src.v4 import aquisicao_dirigida_e405 as AQ
    n={'id':'n','fatos':['f'],'mostrar':'river delta aerial','sujeito':'river delta',
       'necessidade':'registro','evidencia_visual':'estatica','pesquisa':{'consultas_en':['river delta aerial']}}
    case={'chapters':[{'speech':'Um delta de rio visto do alto.','needs':['n']}]}
    def c(i):
        return {'fonte':'biblioteca_v3','source_id':str(i),'sha_catalogo':str(i),'tipo':'foto','titulo':'river delta aerial','descricao':'river delta aerial'}
    inspected=[]
    def inspect(item,need):
        inspected.append(item['source_id'])
        return {'estado':'INSUFICIENTE','motivo':'SEM_PERTINENCIA'}
    amb=AQ.Ambiente(local=lambda n:[c(i) for i in range(140)],inspecionar=inspect,
                    planejar=lambda rev:({},{}),pode_continuar=lambda:False,
                    cache_disponivel=lambda c,n:c['source_id']=='139')
    director=AQ.DiretorAquisicao(case,[n],amb)
    report=director.executar()
    assert inspected==['139']
    assert report['contadores']['pendentes_sem_decodificar']==139
    assert report['contadores']['rejeicoes']==1
    assert len(report['telemetria']['pendencias_sem_revisao']['n'])==139


def test_descobertas_repetidas_na_fila_nao_contam_como_progresso():
    from src.v4 import aquisicao_dirigida_e405 as AQ
    n={'id':'n','fatos':['f'],'mostrar':'river delta aerial','sujeito':'river delta',
       'necessidade':'registro','evidencia_visual':'estatica','pesquisa':{'consultas_en':['river delta aerial']}}
    case={'chapters':[{'speech':'Um delta de rio visto do alto.','needs':['n']}]}
    c={'fonte':'biblioteca_v3','source_id':'one','sha_catalogo':'sha-one','tipo':'foto','titulo':'river delta aerial','descricao':'river delta aerial'}
    amb=AQ.Ambiente(local=lambda n:[dict(c),dict(c)],inspecionar=lambda c,n:{},
                    planejar=lambda rev:({},{}),pode_continuar=lambda:True)
    director=AQ.DiretorAquisicao(case,[n],amb)
    assert director._rota(director.S['n'],'local')==1
    assert director._rota(director.S['n'],'local')==0
    assert director.cont['duplicatas_fila']==3
    assert len(director.S['n']['fila'])==1


def test_retomada_video_parcial_nao_bloqueia_sha_mas_preserva_negativa_final():
    from src.v4 import aquisicao_dirigida_e405 as AQ
    n={'id':'n','fatos':['f'],'mostrar':'river delta aerial','sujeito':'river delta',
       'necessidade':'registro','evidencia_visual':'movimento','pesquisa':{'consultas_en':['river delta aerial']}}
    case={'chapters':[{'speech':'Um delta de rio visto do alto.','needs':['n']}]}
    amb=AQ.Ambiente(local=lambda n:[],inspecionar=lambda c,n:{},planejar=lambda rev:({},{}),pode_continuar=lambda:True)
    def entry(i,**kw):
        return {'necessidade_id':'n','identidade':['biblioteca_v3',i],'sha256':i,'estado':'INSUFICIENTE',
                'motivo':'SEM_JANELA_PERTINENTE_NAS_AMOSTRAS',**kw}
    prog={'concluidas':{'old':entry('old'),'partial':entry('partial',revisao_adicional_possivel=True),
                       'final':entry('final',revisao_adicional_possivel=False)}}
    d=AQ.DiretorAquisicao(case,[n],amb,progresso=prog)
    assert d.S['n']['shas_rejeitados']=={'final'}
    assert d.S['n']['vistos']=={('biblioteca_v3','final')}
    assert AQ.revisao_reabrivel({'estado':'INSUFICIENTE','motivo':'PROCEDENCIA_PENDENTE_COMPATIBILIDADE_FILME'})
    assert not AQ.revisao_reabrivel({'estado':'INSUFICIENTE','motivo':'SEM_PERTINENCIA'})


def test_promessa_original_precede_contexto_e_conflito_nao_perde_prioridade():
    from src.v4 import aquisicao_dirigida_e405 as AQ
    def n(i):
        return {'id':i,'fatos':['f'],'mostrar':'humpback whale feeding','sujeito':'humpback whale',
                'necessidade':'registro','evidencia_visual':'movimento','pesquisa':{'consultas_en':['humpback whale feeding']}}
    tri=[n(i) for i in ('contexto','rede','subida','alternativa')]
    case={'chapters':[{'speech':'Uma baleia se alimenta no oceano.','needs':[x['id'] for x in tri]}],
          'editorial_asset_first':{'core_units':['f:rede','f:subida'],'review_units':{'contexto':'f:contexto','rede':'f:rede','subida':'f:subida','alternativa':'f:alternativa'},'authorized_angles':[{'core_units':['f:alternativa']}]}}
    chosen={'rede':{'cap':3.8}}
    a=AQ.Ambiente(local=lambda n:[],inspecionar=lambda c,n:{},planejar=lambda rep:(chosen,{}),pode_continuar=lambda:True,narrativa=lambda rep:{'necessidades_prioritarias':['contexto','alternativa']})
    d=AQ.DiretorAquisicao(case,tri,a)
    d.semear_lacunas({'publicar':False,'credito_cobertura':False,'necessidades_prioritarias':['subida']})
    d.S['subida']['aprovados']=[{'fonte':'biblioteca_v3','source_id':'intervalo-em-conflito','aquisicao':{'sha256':'b'*64}}]
    d.S['subida']['acoes']=12
    d.avaliar()
    assert 'subida' in d.prior_narr
    assert d.proximo()=='subida'
    d.S['subida']['esgotada']=True
    assert d.proximo() in ('contexto','alternativa','rede')
    # The same unit already covered via another need need not displace context.
    d.S['subida']['esgotada']=False
    chosen['subida']={'cap':3.8}
    d.avaliar()
    assert 'subida' not in d.prior_narr
    assert d.proximo()!='subida'


def test_alias_remoto_nao_reinspeciona_sha_negativo_da_mesma_necessidade():
    from src.v4 import aquisicao_dirigida_e405 as AQ
    n={'id':'n','fatos':['f'],'mostrar':'whale feeding','sujeito':'whale','necessidade':'registro','evidencia_visual':'movimento','pesquisa':{'consultas_en':['whale feeding']}}
    h='a'*64
    local={'fonte':'biblioteca_v3','source_id':'cm-a','sha_catalogo':h,'tipo':'video'}
    a=AQ.Ambiente(local=lambda n:[],inspecionar=lambda c,n:{},planejar=lambda rep:({},{}),pode_continuar=lambda:True,local_por_sha=lambda h,c:dict(local))
    d=AQ.DiretorAquisicao({'chapters':[]},[n],a)
    d.prog_identidades[('figshare','1:2')]=h
    d.S['n']['shas_rejeitados'].add(h)
    assert not d._admitir(d.S['n'],{'fonte':'figshare','source_id':'1:2','tipo':'video','titulo':'whale feeding'})
    assert not d.S['n']['fila']
    # Negatives remain scoped to the need; they never reject the original globally.
    n2={**n,'id':'outra'}
    d.adicionar(n2)
    assert d._admitir(d.S['outra'],{'fonte':'figshare','source_id':'1:2','tipo':'video','titulo':'whale feeding'})
    assert d.S['outra']['fila'][0]['fonte']=='biblioteca_v3'


def test_conflito_video_reabre_intervalo_sem_apagar_aprovacao():
    from src.v4 import aquisicao_dirigida_e405 as AQ
    n={'id':'acao','fatos':['f'],'mostrar':'whale feeding','sujeito':'whale','necessidade':'registro','evidencia_visual':'movimento','pesquisa':{'consultas_en':['whale feeding']}}
    other={**n,'id':'rede'}
    h='a'*64
    c={'fonte':'biblioteca_v3','source_id':'cm-a','tipo':'video','sha_catalogo':h,'aquisicao':{'sha256':h},'janelas':[{'decisao':{'estado':'PERTINENTE_PRIVADO'}}],'revisao_adicional_possivel':True,'decisao':{'revisao_id':'primeira'},'selecao_janela':{'source_in_seconds':2}}
    a=AQ.Ambiente(local=lambda n:[],inspecionar=lambda c,n:{'estado':'INSUFICIENTE','motivo':'SEM_JANELAS_NOVAS'},planejar=lambda r:({'rede':{'candidate':c,'cap':3.8}},{}),pode_continuar=lambda:True)
    d=AQ.DiretorAquisicao({'chapters':[]},[n,other],a)
    st=d.S['acao'];st['aprovados']=[c];st['inspecionados']=[c];st['vistos'].add(AQ.identidade(c))
    d.avaliar()
    assert len(st['fila'])==1 and st['fila'][0]['explorar_intervalos_distintos']
    assert not d._excluido_uso(st,c)
    assert d._excluido_uso(st,{**c,'tipo':'foto'})
    assert c['selecao_janela']['source_in_seconds']==2
    d.avaliar()
    assert len(st['fila'])==1
    nova=st['fila'].pop()
    nova['revisao_adicional_possivel']=False
    d._inspecionar(st,nova)
    d.avaliar()
    assert not st['fila'] and h not in st['shas_rejeitados']
    assert st['aprovados']==[c] and c['decisao']['revisao_id']=='primeira'


def test_video_usado_em_outra_necessidade_nao_bloqueia_original():
    from src.v4 import aquisicao_dirigida_e405 as AQ
    n={'id':'n','fatos':['f'],'mostrar':'whale feeding','sujeito':'whale','necessidade':'registro','evidencia_visual':'movimento','pesquisa':{'consultas_en':['whale feeding']}}
    h='a'*64
    c={'fonte':'biblioteca_v3','source_id':'cm-a','tipo':'video','sha_catalogo':h,'titulo':'whale feeding'}
    a=AQ.Ambiente(local=lambda n:[],inspecionar=lambda c,n:{},planejar=lambda r:({},{}),pode_continuar=lambda:True)
    d=AQ.DiretorAquisicao({'chapters':[]},[n],a)
    d.S['n']['excluir_uso']={h}
    assert d._admitir(d.S['n'],c)
    assert d.S['n']['fila']==[c]


def test_e406_retomada_do_diario_ignora_objetos_de_etapas_posteriores(tmp_path):
    """hidro 48175163018: the run's object store also holds ATLAS proofs outside
    the acquisition scope; the journal resume must restore its own objects and
    never abort on the others."""
    from src.v4.checkpoint_incremental_e405 import TransporteLocal, ObjetosPersistentes
    from src.v4.aquisicao_dirigida_e405 import PersistenciaAquisicao
    raiz = tmp_path / 'repo'; out = raiz / 'stage_documental' / 'e254'
    t = TransporteLocal(tmp_path / 'cofre')
    escritor = ObjetosPersistentes(t, raiz=raiz, limites=[out, raiz / 'stage_atlas'])
    (out / 'aquisicao-persistente').mkdir(parents=True)
    prog = out / 'aquisicao-persistente' / 'progresso.json'
    prog.write_text('{"schema": "' + PersistenciaAquisicao.SCHEMA + '", "publicar": false, "concluidas": {}}')
    atlas = raiz / 'stage_atlas' / 'e405-integral' / 'caso' / 'n1' / 'comprovante_atlas.json'
    atlas.parent.mkdir(parents=True); atlas.write_text('{"x": 1}')
    escritor.put(prog); escritor.put(atlas); escritor.confirmar()
    import shutil
    shutil.rmtree(raiz)
    p = PersistenciaAquisicao(t, out, raiz=raiz)
    r = p.restaurar()
    assert prog.is_file() and not atlas.exists() and r['progresso']['publicar'] is False


def test_e406_aquisicao_encerra_quando_o_plano_editorial_ja_e_viavel():
    from src.v4 import aquisicao_dirigida_e405 as AQ
    n={'id':'n','necessidade':'registro','fatos':['f'],'sujeito':'x','mostrar':'m','evidencia_visual':'estatica'}
    case={'chapters':[{'speech':'x','needs':['n']}]}
    amb=AQ.Ambiente(local=lambda n:pytest.fail('busca apos plano viavel'),inspecionar=lambda c,n:pytest.fail('visao apos plano viavel'),
                   planejar=lambda s:({},{}),pode_continuar=lambda:True,narrativa=lambda snap:{'aplicado':True,'capacidade_viavel_s':61.8})
    d=AQ.DiretorAquisicao(case,[n],amb)
    r=d.executar()
    assert r['parada']=='PLANO_EDITORIAL_VIAVEL' and d.cont['inspecoes']==0
