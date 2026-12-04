"""§737 A2/A3 — aquisição adversarial determinística (relógio controlado, sem rede).

Prova que: uma fila local longa não impede a exploração externa dentro do prazo;
uma fonte vazia/indisponível não bloqueia as outras; cache incompatível e
pendências de análise nunca viram rejeição; um adiamento externo não encerra a
sessão; uma interrupção não repete revisões concluídas; a telemetria separa
capacidade bruta de capacidade selecionável.
"""
from src.v4 import aquisicao_dirigida_e405 as AQ


class Relogio:
    def __init__(self):
        self.t = 0.0

    def __call__(self):
        return self.t


def _need(i='n', **kw):
    n = {'id': i, 'fatos': ['f'], 'mostrar': 'river delta aerial', 'sujeito': 'river delta', 'necessidade': 'registro',
         'evidencia_visual': 'estatica', 'pesquisa': {'consultas_en': ['river delta aerial']}}
    n.update(kw)
    return n


def _case(*ids):
    return {'chapters': [{'speech': ' '.join(['palavra'] * 160), 'needs': list(ids)}]}


def _c(i, fonte='biblioteca_v3', tipo='foto'):
    return {'fonte': fonte, 'source_id': str(i), 'tipo': tipo, 'titulo': 'river delta aerial', 'descricao': 'river delta aerial'}


def _ok(nid):
    return {'estado': 'PERTINENTE_PRIVADO', 'necessidade_id': nid, 'revisao_id': 'r', 'publicar': False, 'direitos_aprovados': False}


def _ambiente(relogio, prazo, *, local, buscar=None, referencias=None, assunto=None, inspect=None, custo_local=30.0, custo_ext=40.0):
    """Session with a hard deadline: every inspection advances the clock."""
    vistos = []
    medidor = {'http': 0, 'bytes': 0, 'visao': 0}

    def inspecionar(c, n):
        if relogio.t >= prazo and c['fonte'] == 'biblioteca_v3':
            # same as the real E247 after the deadline: cache-only, no new vision
            return {'estado': 'ORCAMENTO', 'motivo': 'ANALISE_COMPATIVEL_NAO_DISPONIVEL'}
        vistos.append((n['id'], c['fonte'], c['source_id']))
        relogio.t += custo_local if c['fonte'] == 'biblioteca_v3' else custo_ext
        medidor['visao'] += 1
        if c['fonte'] != 'biblioteca_v3':
            medidor['http'] += 1; medidor['bytes'] += 1000
        return inspect(c, n) if inspect else {'estado': 'INSUFICIENTE', 'motivo': 'SEM_PERTINENCIA'}

    def busca(fn):
        if fn is None:
            return None
        def w(*a, **k):
            relogio.t += 2.0
            return fn(*a, **k)
        return w
    a = AQ.Ambiente(local=local, inspecionar=inspecionar, planejar=lambda rev: ({}, {'lacunas': [], 'capacidade_s': 0}),
                    pode_continuar=lambda: relogio.t < prazo, buscar=busca(buscar), referencias=busca(referencias),
                    assunto=busca(assunto), relogio=relogio, medidor=lambda: dict(medidor))
    return a, vistos


def test_fila_local_longa_nao_monopoliza_e_externo_e_explorado_no_prazo():
    """Antes (§736): 1200 s gastos em acervo local não revisado, 0 HTTP externo."""
    r = Relogio()
    local = lambda n: [_c(i) for i in range(200)]
    def buscar(n, somente_video=False):
        return [_c('ext-' + n['id'] + str(k), 'commons') for k in range(3)], [{'fonte': 'commons', 'consulta': 'q', 'estado': 'OK'}]
    def inspect(c, n):
        return _ok(n['id']) if c['source_id'] == 'ext-a1' else {'estado': 'INSUFICIENTE', 'motivo': 'SEM_PERTINENCIA'}
    a, vistos = _ambiente(r, 1200.0, local=local, buscar=buscar, inspect=inspect)
    d = AQ.DiretorAquisicao(_case('a', 'b'), [_need('a'), _need('b')], a)
    rel = d.executar()
    externos = [v for v in vistos if v[1] == 'commons']
    assert externos, 'nenhuma fonte externa inspecionada dentro do prazo'
    assert ('a', 'commons', 'ext-a1') in vistos
    # the first external inspection happens before the session is half spent
    primeiro = vistos.index(externos[0])
    assert primeiro <= 4
    tel = rel['telemetria']
    assert tel['fases_s']['inspecao_externa_s'] > 0 and tel['fases_s']['descoberta_s'] > 0
    commons = [x for x in tel['por_fonte_necessidade'] if x['fonte'] == 'commons']
    assert sum(x['http'] for x in commons) > 0 and sum(x['consultas'] for x in commons) > 0
    assert rel['parada'] == 'PROVEDOR_OU_TEMPO'
    # balanced share: local never exceeds external by more than one per need
    for nid in ('a', 'b'):
        loc = sum(1 for v in vistos if v[0] == nid and v[1] == 'biblioteca_v3')
        ext = sum(1 for v in vistos if v[0] == nid and v[1] == 'commons')
        assert loc <= ext + 1 or ext == 3


def test_fonte_vazia_ou_indisponivel_nao_bloqueia_as_outras():
    r = Relogio()
    def referencias(n):
        raise OSError('fonte indisponivel')
    def assunto(n):
        return [], [{'fonte': 'nasa', 'consulta': 'q', 'estado': 'OK'}]          # vazia
    def buscar(n, somente_video=False):
        return [_c('x', 'archive_video')], [{'fonte': 'archive_video', 'consulta': 'q', 'estado': 'OK'}]
    a, vistos = _ambiente(r, 10_000.0, local=lambda n: [], referencias=referencias, assunto=assunto, buscar=buscar,
                          inspect=lambda c, n: _ok(n['id']))
    n = _need(referencias_commons=['https://example.org/ref'])
    d = AQ.DiretorAquisicao(_case('n'), [n], a)
    rel = d.executar()
    assert ('n', 'archive_video', 'x') in vistos
    assert any(x['acao'] == 'ROTA_FALHOU' and x['rota'] == 'referencias' for x in rel['decisoes'])
    assert rel['contadores']['aprovacoes'] == 1


def test_cache_incompativel_e_adiamento_externo_nao_sao_rejeicao_nem_parada():
    r = Relogio()
    def inspect(c, n):
        if c['fonte'] == 'biblioteca_v3':
            return {'estado': 'ORCAMENTO', 'motivo': 'ANALISE_COMPATIVEL_NAO_DISPONIVEL'}
        if c['source_id'] == 'adiado':
            return {'estado': 'ORCAMENTO', 'motivo': 'ADIADO_ANGULO_COM_NEGATIVAS_REVISADAS'}
        if c['source_id'] == 'meta':
            return {'estado': 'INSUFICIENTE', 'motivo': 'PROCEDENCIA_OU_VARIANTE_PENDENTE'}
        return _ok(n['id'])
    def buscar(n, somente_video=False):
        return [_c('adiado', 'commons'), _c('meta', 'flickr'), _c('bom', 'nasa')], [{'fonte': 'commons', 'consulta': 'q', 'estado': 'OK'}]
    a, vistos = _ambiente(r, 10_000.0, local=lambda n: [_c(1), _c(2)], buscar=buscar, inspect=inspect)
    d = AQ.DiretorAquisicao(_case('n'), [_need()], a)
    rel = d.executar()
    assert rel['parada'] is None, 'adiamento externo encerrou a sessão'
    assert ('n', 'nasa', 'bom') in vistos
    assert d.classes['REJEICAO_EDITORIAL'] == 0 and rel['contadores']['rejeicoes'] == 0
    assert d.classes['PENDENTE_ANALISE'] == 3 and d.classes['METADADO_INSUFICIENTE'] == 1
    assert not d.S['n']['shas_rejeitados']
    assert {p['motivo'] for p in rel['telemetria']['pendencias_sem_revisao']['n']} == {'ANALISE_COMPATIVEL_NAO_DISPONIVEL', 'ADIADO_ANGULO_COM_NEGATIVAS_REVISADAS'}


def test_parada_real_por_tempo_ou_cota_continua_encerrando():
    r = Relogio()
    def buscar(n, somente_video=False):
        return [_c('a', 'commons'), _c('b', 'commons')], [{'fonte': 'commons', 'consulta': 'q', 'estado': 'OK'}]
    a, vistos = _ambiente(r, 10_000.0, local=lambda n: [], buscar=buscar,
                          inspect=lambda c, n: {'estado': 'ORCAMENTO', 'motivo': 'VISAO_ESGOTADA'})
    d = AQ.DiretorAquisicao(_case('n'), [_need()], a)
    rel = d.executar()
    assert rel['parada'] == 'ORCAMENTO_OU_PROVEDOR:VISAO_ESGOTADA'
    assert d.classes['ENCERRAMENTO_TEMPO_PROVEDOR'] == 1 and len(vistos) == 1


def test_retomada_nao_repete_revisoes_concluidas():
    r = Relogio()
    progresso = {'concluidas': {
        'k1': {'necessidade_id': 'n', 'identidade': ['commons', 'feito'], 'sha256': 'a' * 64, 'estado': 'INSUFICIENTE'},
    }}
    def buscar(n, somente_video=False):
        return [_c('feito', 'commons'), _c('novo', 'commons')], [{'fonte': 'commons', 'consulta': 'q', 'estado': 'OK'}]
    a, vistos = _ambiente(r, 10_000.0, local=lambda n: [], buscar=buscar, inspect=lambda c, n: _ok(n['id']))
    d = AQ.DiretorAquisicao(_case('n'), [_need()], a, progresso=progresso)
    d.executar()
    assert ('n', 'commons', 'feito') not in vistos and ('n', 'commons', 'novo') in vistos


def test_classificacao_explicita():
    C = AQ.classificar
    assert C(_ok('n'), 'n') == 'APROVADA'
    assert C({'estado': 'INSUFICIENTE', 'motivo': 'SEM_PERTINENCIA'}) == 'REJEICAO_EDITORIAL'
    assert C({'estado': 'ORCAMENTO', 'motivo': 'ANALISE_COMPATIVEL_NAO_DISPONIVEL'}) == 'PENDENTE_ANALISE'
    assert C({'estado': 'ORCAMENTO', 'motivo': 'CACHE_ONLY_SEM_REDE'}) == 'ENCERRAMENTO_TEMPO_PROVEDOR'
    assert C({'estado': 'INSUFICIENTE', 'motivo': 'FONTE_JA_SELECIONADA_NO_FILME'}) == 'CONFLITO_DE_USO'
    assert C({'estado': 'FALHA', 'motivo': 'Timeout', 'falha_tecnica': True, 'categoria_falha': 'TIMEOUT'}) in ('FALHA_TRANSITORIA', 'FALHA_TECNICA')
    assert C({'estado': 'FALHA_AQUISICAO', 'motivo': 'HTTP_404'}) in ('FALHA_AQUISICAO', 'FALHA_TRANSITORIA')
