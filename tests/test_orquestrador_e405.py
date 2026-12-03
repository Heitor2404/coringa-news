"""P22 (2ª rodada) — orquestrador executável: retomada, invalidação seletiva, autorizações."""
import json

import pytest

from src.v4 import operacao_e405 as OP
from src.v4.checkpoint_incremental_e405 import ObjetosPersistentes, TransporteLocal


def _pipeline(root, log, *, persistir=None, falhar_em=None, aut=None):
    o = OP.Orquestrador(root, autorizacao=aut, persistir=persistir)
    def w(n, txt):
        def f():
            if falhar_em == n:
                raise RuntimeError('runner interrompido em ' + n)
            log.append(n); (root / txt[0]).write_text(txt[1]())
        return f
    rd = lambda n: (root / n).read_text()
    o.etapa('brief', w('brief', ('roteiro.txt', lambda: json.dumps(OP.validar_brief(json.loads(rd('pedido.json')))['capitulos'][0]['afirmacoes'][0]['texto']))), insumos=('pedido.json',), saidas=('roteiro.txt',))
    o.etapa('acervo', w('acervo', ('acervo.txt', lambda: 'midia:' + rd('midia.bin'))), insumos=('midia.bin',), saidas=('acervo.txt',))
    o.etapa('narracao', w('narracao', ('audio.wav', lambda: 'voz(' + rd('roteiro.txt') + ')')), insumos=('roteiro.txt',), saidas=('audio.wav',))
    o.etapa('plano', w('plano', ('plano.json', lambda: rd('audio.wav') + '|' + rd('acervo.txt'))), insumos=('audio.wav', 'acervo.txt'), saidas=('plano.json',))
    o.etapa('render', w('render', ('filme.mp4', lambda: 'render:' + rd('plano.json'))), insumos=('plano.json',), saidas=('filme.mp4',))
    return o


def _brief(texto='O canal liga dois oceanos.'):
    return {'tema': 'Um assunto que não existe nos benchmarks', 'modo': 'tema_solicitado', 'publish': False,
            'capitulos': [{'titulo': 'A', 'afirmacoes': [{'texto': texto, 'fonte': 'https://example.org/fonte', 'evidencias': ['m1']}]}]}


def _setup(root, texto='O canal liga dois oceanos.'):
    root.mkdir(exist_ok=True)
    (root / 'pedido.json').write_text(json.dumps(_brief(texto))); (root / 'midia.bin').write_text('bytes-v1')


def test_brief_inedito_valido_e_brief_invalido_recusado():
    OP.validar_brief(_brief())
    for bad in ({**_brief(), 'publish': True}, {**_brief(), 'modo': 'x'},
                {**_brief(), 'capitulos': [{'titulo': 'A', 'afirmacoes': [{'texto': 't', 'fonte': 'http://x', 'evidencias': ['m']}]}]}):
        with pytest.raises(ValueError):
            OP.validar_brief(bad)


def test_interrupcao_e_retomada_sem_repetir_etapas_validas(tmp_path):
    r = tmp_path / 's'; _setup(r); log = []
    with pytest.raises(RuntimeError):
        _pipeline(r, log, falhar_em='plano')
    assert log == ['brief', 'acervo', 'narracao']
    log2 = []
    o = _pipeline(r, log2)
    assert log2 == ['plano', 'render'] and [e for e in o.execucoes if e[1] == 'REUTILIZADA'] == [('brief', 'REUTILIZADA'), ('acervo', 'REUTILIZADA'), ('narracao', 'REUTILIZADA')]


def test_alterar_roteiro_invalida_audio_e_dependentes_mas_nao_o_acervo(tmp_path):
    r = tmp_path / 's'; _setup(r); _pipeline(r, [])
    (r / 'pedido.json').write_text(json.dumps(_brief('O canal liga o Atlântico ao Pacífico.')))
    log = []; _pipeline(r, log)
    assert log == ['brief', 'narracao', 'plano', 'render']  # acervo reutilizado


def test_alterar_recurso_visual_invalida_so_o_afetado(tmp_path):
    r = tmp_path / 's'; _setup(r); _pipeline(r, [])
    (r / 'midia.bin').write_text('bytes-v2')
    log = []; _pipeline(r, log)
    assert log == ['acervo', 'plano', 'render']  # roteiro e áudio preservados


def test_saida_adulterada_e_refeita(tmp_path):
    r = tmp_path / 's'; _setup(r); _pipeline(r, [])
    (r / 'filme.mp4').write_text('corrompido')
    log = []; _pipeline(r, log)
    assert log == ['render']


def test_operacao_externa_sem_autorizacao_e_bloqueada(tmp_path):
    o = OP.Orquestrador(tmp_path)
    with pytest.raises(OP.OperacaoBloqueada, match='EXTERNA'):
        o.etapa('aquisicao_rede', lambda: pytest.fail('executou'), externa=True)
    with pytest.raises(OP.OperacaoBloqueada, match='PRODUCAO'):
        o.etapa('producao', lambda: pytest.fail('executou'), producao=True)


def test_publicacao_bloqueada_mesmo_com_outras_autorizacoes(tmp_path):
    o = OP.Orquestrador(tmp_path, autorizacao={'operacoes_externas': True, 'producao': True})
    with pytest.raises(OP.OperacaoBloqueada, match='PUBLICACAO'):
        o.etapa('publicar', lambda: pytest.fail('publicou'), publicacao=True)


def test_perda_total_do_diretorio_recupera_dos_objetos_persistidos(tmp_path):
    """P16: depois de qualquer etapa, perder o disco não perde o trabalho válido."""
    import shutil
    cofre = tmp_path / 'cofre'
    for parar in ('acervo', 'narracao', 'plano', 'render'):
        r = tmp_path / ('s-' + parar); _setup(r)
        obj = ObjetosPersistentes(TransporteLocal(cofre / parar))
        for f in ('pedido.json', 'midia.bin'):
            obj.put(r / f)
        try:
            _pipeline(r, [], persistir=obj.put, falhar_em={'acervo': 'narracao', 'narracao': 'plano', 'plano': 'render', 'render': None}[parar])
        except RuntimeError:
            pass
        shutil.rmtree(r)                                   # perda completa do runner
        novo = ObjetosPersistentes(TransporteLocal(cofre / parar))
        novo.restaurar(r)                                  # só objetos persistidos
        log = []; _pipeline(r, log, persistir=novo.put)
        esperado = {'acervo': ['narracao', 'plano', 'render'], 'narracao': ['plano', 'render'], 'plano': ['render'], 'render': []}[parar]
        assert log == esperado, (parar, log)


def test_objetos_deduplicados_por_conteudo(tmp_path):
    t = TransporteLocal(tmp_path / 'cofre'); obj = ObjetosPersistentes(t)
    big = tmp_path / 'original.mp4'; big.write_bytes(b'x' * 200_000)
    obs = tmp_path / 'observacao.json'
    obj.put(big); obs.write_text('{"a":1}'); obj.put(obs); obs.write_text('{"a":2}'); obj.put(obs)
    objs = [n for n in t.listar() if n.startswith('obj-')]
    assert len(objs) == 3 and obj.enviados.count('obj-' + __import__('hashlib').sha256(big.read_bytes()).hexdigest()) == 1
