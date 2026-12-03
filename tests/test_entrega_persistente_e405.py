"""P21 — entrega com posse exclusiva da tentativa, estado persistido fora do runner."""
import json
import shutil
import threading
import time

import pytest

from scripts import documentario_telegram as D
from src.v4 import entrega_estado_e405 as EE
from src.v4 import orcamento_visao as O
from tests.test_documentario_telegram import fixture


def _bot(monkeypatch, api, chat='123'):
    monkeypatch.setattr(D, 'verificar_video', lambda *a: None)
    monkeypatch.setattr(D.T, 'chat_autorizado', lambda: (chat, {'tipo': 'private'}))
    monkeypatch.setattr(D.T, '_caber', lambda p: p)
    monkeypatch.setattr(D.T, '_api', api)


def _livro(pasta, cofre, chat='123'):
    v = D.sha(pasta / 'filme.mp4'); d = EE.destino_sha(chat); k = EE.chave(v, d)
    return EE.Livro(O.ArmazemLocal(cofre / f'{k}.json'), k, v, d)


def _copia(src, dst):
    dst.mkdir()
    for f in ('filme.mp4', 'props.json', 'qa.json'):
        shutil.copy(src / f, dst / f)
    return dst


def test_dois_processos_concorrentes_fazem_exatamente_uma_chamada(tmp_path, monkeypatch):
    fixture(tmp_path); cofre = tmp_path / 'cofre'
    a, b = _copia(tmp_path, tmp_path / 'a'), _copia(tmp_path, tmp_path / 'b')
    calls, gate = [], threading.Barrier(2)

    def api(*x, **k):
        calls.append(1); time.sleep(.2); return {'message_id': 77, 'video': {'file_id': 'x'}}
    _bot(monkeypatch, api)
    res = {}

    def worker(p):
        gate.wait()
        try:
            res[p.name] = D.entregar(p, 't', livro=_livro(p, cofre))
        except Exception as e:
            res[p.name] = e
    ts = [threading.Thread(target=worker, args=(p,)) for p in (a, b)]
    [t.start() for t in ts]; [t.join() for t in ts]
    assert len(calls) == 1
    ok = [v for v in res.values() if isinstance(v, dict)]
    assert len(ok) == 1 and ok[0]['message_id'] == 77
    assert any(isinstance(v, EE.EntregaBloqueada) for v in res.values())


def test_resposta_perdida_apos_aceite_nao_reenvia(tmp_path, monkeypatch):
    fixture(tmp_path); cofre = tmp_path / 'cofre'; calls = []

    def aceita_e_some(*a, **k):
        calls.append(1); raise KeyboardInterrupt  # runner morre após o Telegram aceitar
    _bot(monkeypatch, aceita_e_some)
    with pytest.raises(KeyboardInterrupt):
        D.entregar(tmp_path, 't', livro=_livro(tmp_path, cofre))
    novo = _copia(tmp_path, tmp_path / 'novo')
    _bot(monkeypatch, lambda *a, **k: pytest.fail('reenvio'))
    with pytest.raises(EE.EntregaBloqueada, match='AMBIGUA'):
        D.entregar(novo, 't', livro=_livro(novo, cofre))
    assert len(calls) == 1 and _livro(novo, cofre).estado()['estado'] == 'ENVIO_INICIADO'


def test_interrupcao_antes_da_chamada_recupera_com_seguranca(tmp_path, monkeypatch):
    fixture(tmp_path); cofre = tmp_path / 'cofre'
    _bot(monkeypatch, None)
    monkeypatch.setattr(D.T, '_caber', lambda p: (_ for _ in ()).throw(OSError('disco')))
    with pytest.raises(RuntimeError, match='E223'):
        D.entregar(tmp_path, 't', livro=_livro(tmp_path, cofre))
    assert _livro(tmp_path, cofre).estado()['estado'] == 'FALHA_COMPROVADA'
    _bot(monkeypatch, lambda *a, **k: {'message_id': 9, 'video': {'file_id': 'x'}})
    assert D.entregar(tmp_path, 't', livro=_livro(tmp_path, cofre))['message_id'] == 9


def test_confirmada_recupera_recibo_integral_sem_reenviar(tmp_path, monkeypatch):
    fixture(tmp_path); cofre = tmp_path / 'cofre'
    _bot(monkeypatch, lambda *a, **k: {'message_id': 853, 'video': {'file_id': 'x'}})
    r = D.entregar(tmp_path, 't', livro=_livro(tmp_path, cofre))
    novo = _copia(tmp_path, tmp_path / 'novo')
    _bot(monkeypatch, lambda *a, **k: pytest.fail('reenvio'))
    assert D.entregar(novo, 't', livro=_livro(novo, cofre)) == r
    assert {'enviado', 'telegram_type', 'audio_sent_status', 'sent_sha256', 'video_sha256', 'props_sha256', 'duracao'} <= set(r)


def test_props_nao_materiais_nao_geram_reenvio(tmp_path, monkeypatch):
    fixture(tmp_path); cofre = tmp_path / 'cofre'
    _bot(monkeypatch, lambda *a, **k: {'message_id': 5, 'video': {'file_id': 'x'}})
    D.entregar(tmp_path, 't', livro=_livro(tmp_path, cofre))
    novo = _copia(tmp_path, tmp_path / 'novo')
    p = json.loads((novo / 'props.json').read_text()); p['nota_interna'] = 'metadado alterado'
    (novo / 'props.json').write_text(json.dumps(p))
    q = json.loads((novo / 'qa.json').read_text()); q['props_sha256'] = D.sha(novo / 'props.json'); (novo / 'qa.json').write_text(json.dumps(q))
    _bot(monkeypatch, lambda *a, **k: pytest.fail('reenvio do mesmo vídeo'))
    assert D.entregar(novo, 't', livro=_livro(novo, cofre))['message_id'] == 5


def test_reconciliada_produz_recibo_compativel_e_nao_reenvia(tmp_path, monkeypatch):
    fixture(tmp_path); cofre = tmp_path / 'cofre'

    def timeout(*a, **k):
        raise TimeoutError('read timed out')
    _bot(monkeypatch, timeout)
    with pytest.raises(RuntimeError):
        D.entregar(tmp_path, 't', livro=_livro(tmp_path, cofre))
    lv = _livro(tmp_path, cofre)
    assert lv.estado()['estado'] == 'AMBIGUA'
    with pytest.raises(ValueError):
        lv.reconciliar(message_id=853, evidencia='')
    r = lv.reconciliar(message_id=853, evidencia='mensagem 853 conferida no chat privado pelo proprietário')['recibo']
    assert r['reconciliado'] is True and r['telegram_type'] == 'video' and r['video_sha256'] == D.sha(tmp_path / 'filme.mp4')
    (tmp_path / 'delivery-intent.json').unlink()
    _bot(monkeypatch, lambda *a, **k: pytest.fail('reenvio'))
    assert D.entregar(tmp_path, 't', livro=_livro(tmp_path, cofre))['message_id'] == 853


def test_confirmacao_por_processo_nao_proprietario_e_rejeitada(tmp_path):
    fixture(tmp_path)
    lv = _livro(tmp_path, tmp_path / 'cofre')
    lv.registrar_intencao()
    tid = lv.iniciar_envio({'video_sha256': lv.video_sha})
    with pytest.raises(EE.EntregaBloqueada, match='NAO-PROPRIETARIA'):
        lv.iniciar_envio({'video_sha256': lv.video_sha})
    with pytest.raises(EE.EntregaBloqueada, match='CONFIRMACAO-NAO-PROPRIETARIA'):
        lv.confirmar('intruso', 1, {})
    assert lv.confirmar(tid, 2, {'message_id': 2})['estado'] == 'CONFIRMADA'


def test_arquivo_ou_destinatario_divergente_rejeitado(tmp_path, monkeypatch):
    fixture(tmp_path); cofre = tmp_path / 'cofre'
    _bot(monkeypatch, lambda *a, **k: pytest.fail('chamada'), chat='999')
    with pytest.raises(ValueError, match='DIVERGENTE'):
        D.entregar(tmp_path, 't', livro=_livro(tmp_path, cofre, chat='123'))
    lv = _livro(tmp_path, cofre)
    lv.registrar_intencao()
    outro = EE.Livro(lv.store, lv.key, 'f' * 64, lv.destino)
    with pytest.raises(EE.EntregaBloqueada, match='LIVRO-DIVERGENTE'):
        outro.registrar_intencao()
