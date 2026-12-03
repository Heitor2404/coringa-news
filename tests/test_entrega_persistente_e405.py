"""P21 — estado de entrega persistido fora do runner antes da operação externa."""
import json
import shutil

import pytest

from scripts import documentario_telegram as D
from src.v4 import entrega_estado_e405 as EE
from src.v4 import orcamento_visao as O
from tests.test_documentario_telegram import fixture


def _bot(monkeypatch, api):
    monkeypatch.setattr(D, 'verificar_video', lambda *a: None)
    monkeypatch.setattr(D.T, 'chat_autorizado', lambda: ('123', {'tipo': 'private'}))
    monkeypatch.setattr(D.T, '_caber', lambda p: p)
    monkeypatch.setattr(D.T, '_api', api)


def _livro(tmp_path, cofre):
    v = D.sha(tmp_path / 'filme.mp4')
    p = json.loads((tmp_path / 'qa.json').read_text())['props_sha256']
    k = EE.chave(v, p)
    return EE.Livro(O.ArmazemLocal(cofre / f'{k}.json'), k, v, p)


def test_runner_perdido_depois_do_aceite_nao_reenvia(tmp_path, monkeypatch):
    """Reproduz o incidente: Telegram aceitou, o runner morreu antes do recibo local."""
    fixture(tmp_path)
    cofre = tmp_path / 'cofre'  # sobrevive ao runner
    calls = []

    def api_aceita_e_runner_morre(*a, **k):
        calls.append(1)
        raise KeyboardInterrupt  # processo encerrado depois de o Telegram aceitar
    _bot(monkeypatch, api_aceita_e_runner_morre)
    with pytest.raises(KeyboardInterrupt):
        D.entregar(tmp_path, 'teste', livro=_livro(tmp_path, cofre))
    # Novo runner: pasta local perdida, só o cofre persiste.
    novo = tmp_path / 'novo'
    novo.mkdir()
    for f in ('filme.mp4', 'props.json', 'qa.json'):
        shutil.copy(tmp_path / f, novo / f)
    _bot(monkeypatch, lambda *a, **k: pytest.fail('reenvio automático de entrega possivelmente aceita'))
    with pytest.raises(EE.EntregaBloqueada, match='AMBIGUA'):
        D.entregar(novo, 'teste', livro=_livro(novo, cofre))
    assert _livro(novo, cofre).estado()['estado'] == 'AMBIGUA' and len(calls) == 1


def test_confirmada_reaproveita_recibo_do_cofre_sem_reenviar(tmp_path, monkeypatch):
    fixture(tmp_path)
    cofre = tmp_path / 'cofre'
    _bot(monkeypatch, lambda *a, **k: {'message_id': 853, 'video': {'file_id': 'x'}})
    r = D.entregar(tmp_path, 'teste', livro=_livro(tmp_path, cofre))
    assert r['message_id'] == 853 and _livro(tmp_path, cofre).estado()['estado'] == 'CONFIRMADA'
    (tmp_path / 'delivery.json').unlink()
    (tmp_path / 'delivery-intent.json').unlink()
    _bot(monkeypatch, lambda *a, **k: pytest.fail('reenvio'))
    assert D.entregar(tmp_path, 'teste', livro=_livro(tmp_path, cofre))['message_id'] == 853


def test_falha_antes_da_chamada_permite_nova_tentativa(tmp_path, monkeypatch):
    fixture(tmp_path)
    cofre = tmp_path / 'cofre'
    _bot(monkeypatch, None)
    monkeypatch.setattr(D.T, '_caber', lambda p: (_ for _ in ()).throw(OSError('disco')))
    with pytest.raises(RuntimeError, match='E223-TELEGRAM'):
        D.entregar(tmp_path, 'teste', livro=_livro(tmp_path, cofre))
    assert _livro(tmp_path, cofre).estado()['estado'] == 'FALHA_COMPROVADA'
    _bot(monkeypatch, lambda *a, **k: {'message_id': 9, 'video': {'file_id': 'x'}})
    assert D.entregar(tmp_path, 'teste', livro=_livro(tmp_path, cofre))['message_id'] == 9


def test_reconciliacao_exige_evidencia_e_nunca_e_automatica(tmp_path):
    fixture(tmp_path)
    lv = _livro(tmp_path, tmp_path / 'cofre')
    lv.registrar_intencao(); lv.iniciar_envio(); lv.ambigua('Timeout')
    with pytest.raises(ValueError):
        lv.reconciliar(message_id=853, evidencia='')
    assert lv.reconciliar(message_id=853, evidencia='mensagem 853 conferida no chat privado')['estado'] == 'RECONCILIADA'


def test_livro_de_outro_filme_e_recusado(tmp_path):
    fixture(tmp_path)
    lv = _livro(tmp_path, tmp_path / 'cofre')
    lv.registrar_intencao()
    outro = EE.Livro(lv.store, lv.key, 'f' * 64, lv.props_sha)
    with pytest.raises(EE.EntregaBloqueada, match='DIVERGENTE'):
        outro.registrar_intencao()


def test_workflow_entrega_recebe_token_do_cofre_sem_mudar_destino():
    import yaml
    wf = yaml.safe_load(open('.github/workflows/qa-documentario-integral-e254.yml'))
    st = next(s for s in wf['jobs']['documentary']['steps'] if s.get('name') == 'Entregar filme ou relatorio privado')
    assert st['env']['CORINGA_ORCAMENTO_TOKEN'] == '${{ secrets.COFRE_TOKEN }}'
    assert st['env']['TELEGRAM_CHAT_ID'] == '${{ secrets.TELEGRAM_CHAT_ID }}'
