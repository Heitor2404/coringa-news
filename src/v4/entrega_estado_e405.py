"""Durable private-delivery state machine (P21).

Before: the send intent and the receipt lived only on the runner; a runner
lost after Telegram accepted the file allowed a later run to send again.
Now the state is written to the existing private vault (same CAS store as
the resource books) *before* the external call. Destination, bot and
credentials are untouched; this only records state.

States
  NAO_INICIADA        no record
  INTENCAO_REGISTRADA intent persisted, no API call made yet (safe to proceed)
  ENVIO_INICIADO      persisted immediately before the API call
  CONFIRMADA          API receipt with message_id
  AMBIGUA             call started, no receipt: Telegram may have accepted it
  FALHA_COMPROVADA    proven not delivered (pre-call failure or owner reconciliation)
  RECONCILIADA        ambiguity resolved with the real message_id
"""
from __future__ import annotations
import hashlib
import os
import time
import uuid
from pathlib import Path

SCHEMA = 'coringa.delivery.state.v1'
ESTADOS = ('NAO_INICIADA', 'INTENCAO_REGISTRADA', 'ENVIO_INICIADO', 'CONFIRMADA', 'AMBIGUA', 'FALHA_COMPROVADA', 'RECONCILIADA')
FINAIS_ENTREGUES = ('CONFIRMADA', 'RECONCILIADA')
PODE_ENVIAR = ('NAO_INICIADA', 'INTENCAO_REGISTRADA', 'FALHA_COMPROVADA')


class EntregaBloqueada(RuntimeError):
    pass


def chave(video_sha: str, destino_sha: str, canal: str = 'telegram-privado') -> str:
    """Delivery identity = channel + exact video bytes + destination fingerprint.
    Non-material props/metadata changes do not create a new delivery."""
    return hashlib.sha256(f'{canal}|{video_sha}|{destino_sha}'.encode()).hexdigest()[:32]


def destino_sha(chat_id) -> str:
    return hashlib.sha256(('telegram:' + str(chat_id)).encode()).hexdigest()


def armazem(root: Path, key: str):
    from src.v4 import orcamento_visao as O
    token = os.getenv('CORINGA_ORCAMENTO_TOKEN')
    if token:
        return O.ArmazemCofre(f'entregas/{key}.json', token)
    if os.getenv('GITHUB_ACTIONS') == 'true' and os.getenv('CORINGA_CI_OFFLINE') != '1':
        raise EntregaBloqueada('E405-ENTREGA-LIVRO-SEM-TOKEN')
    return O.ArmazemLocal(Path(root) / 'entregas' / f'{key}.json')


class Livro:
    def __init__(self, store, key: str, video_sha: str, destino: str, *, relogio=time.time):
        self.store, self.key, self.video_sha, self.destino, self.relogio = store, key, video_sha, destino, relogio

    def _novo(self):
        return {'schema': SCHEMA, 'autorizacao': 'entrega-' + self.key, 'chave': self.key, 'estado': 'NAO_INICIADA',
                'video_sha256': self.video_sha, 'destino_sha256': self.destino, 'publish': False, 'historico': []}

    def _transicao(self, de: tuple, para: str, *, dono=None, **extra):
        def fn(lv):
            lv = lv or self._novo()
            if lv.get('schema') != SCHEMA or lv.get('video_sha256') != self.video_sha or lv.get('destino_sha256') != self.destino:
                raise EntregaBloqueada('E405-ENTREGA-LIVRO-DIVERGENTE')
            if lv['estado'] not in de or (dono is not None and lv.get('tentativa_id') != dono):
                return None, dict(lv)
            lv.update(estado=para, **extra)
            lv['historico'].append({'estado': para, 't': round(self.relogio(), 3), **{k: v for k, v in extra.items() if k not in ('recibo', 'pre_recibo')}})
            return lv, dict(lv)
        return self.store.aplicar(fn)

    def estado(self) -> dict:
        return self.store.aplicar(lambda lv: (None, dict(lv) if lv else self._novo()))

    def registrar_intencao(self) -> dict:
        lv = self._transicao(('NAO_INICIADA', 'FALHA_COMPROVADA'), 'INTENCAO_REGISTRADA')
        if lv['estado'] in FINAIS_ENTREGUES or lv['estado'] == 'INTENCAO_REGISTRADA':
            return lv
        # Someone started a call and never confirmed it (or is sending now):
        # finding this state never authorizes a send.
        raise EntregaBloqueada('E405-ENTREGA-AMBIGUA-OU-EM-CURSO: reconciliar com o Telegram antes de reenviar')

    def iniciar_envio(self, pre_recibo: dict) -> str:
        """Atomically win the exclusive right to call the external API."""
        tid = uuid.uuid4().hex
        lv = self._transicao(('INTENCAO_REGISTRADA',), 'ENVIO_INICIADO', tentativa_id=tid, pre_recibo=pre_recibo)
        if lv['estado'] != 'ENVIO_INICIADO' or lv.get('tentativa_id') != tid:
            raise EntregaBloqueada('E405-ENTREGA-NAO-PROPRIETARIA')
        return tid

    def confirmar(self, tentativa_id: str, message_id: int, recibo: dict) -> dict:
        lv = self._transicao(('ENVIO_INICIADO', 'AMBIGUA'), 'CONFIRMADA', dono=tentativa_id, message_id=message_id, recibo=recibo)
        if lv['estado'] != 'CONFIRMADA' or lv.get('tentativa_id') != tentativa_id:
            raise EntregaBloqueada('E405-ENTREGA-CONFIRMACAO-NAO-PROPRIETARIA')
        return lv

    def ambigua(self, tentativa_id: str, motivo: str) -> dict:
        return self._transicao(('ENVIO_INICIADO',), 'AMBIGUA', dono=tentativa_id, motivo=motivo[:200])

    def falha_antes_do_envio(self, motivo: str) -> dict:
        return self._transicao(('INTENCAO_REGISTRADA',), 'FALHA_COMPROVADA', motivo=motivo[:200])

    def reconciliar(self, *, message_id: int | None, evidencia: str) -> dict:
        """Operator resolution of an ambiguous send. Never automatic. The receipt
        contains only facts recorded BEFORE the call (pre_recibo) plus the
        message_id evidenced by the operator; nothing else is invented."""
        if not evidencia or len(evidencia) < 10:
            raise ValueError('E405-RECONCILIACAO-SEM-EVIDENCIA')
        if message_id is None:
            return self._transicao(('AMBIGUA', 'ENVIO_INICIADO'), 'FALHA_COMPROVADA', motivo='RECONCILIADA_NAO_RECEBIDA', evidencia=evidencia[:300])
        lv = self.estado()
        pre = lv.get('pre_recibo') or {}
        if pre.get('video_sha256') != self.video_sha:
            raise EntregaBloqueada('E405-RECONCILIACAO-SEM-PRE-RECIBO')
        recibo = {**pre, 'enviado': True, 'publicado': False, 'message_id': int(message_id), 'reconciliado': True, 'evidencia_reconciliacao': evidencia[:300]}
        return self._transicao(('AMBIGUA', 'ENVIO_INICIADO'), 'RECONCILIADA', message_id=int(message_id), evidencia=evidencia[:300], recibo=recibo)
