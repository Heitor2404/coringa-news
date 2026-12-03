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
from pathlib import Path

SCHEMA = 'coringa.delivery.state.v1'
ESTADOS = ('NAO_INICIADA', 'INTENCAO_REGISTRADA', 'ENVIO_INICIADO', 'CONFIRMADA', 'AMBIGUA', 'FALHA_COMPROVADA', 'RECONCILIADA')
FINAIS_ENTREGUES = ('CONFIRMADA', 'RECONCILIADA')
PODE_ENVIAR = ('NAO_INICIADA', 'INTENCAO_REGISTRADA', 'FALHA_COMPROVADA')


class EntregaBloqueada(RuntimeError):
    pass


def chave(video_sha: str, props_sha: str, canal: str = 'telegram-privado') -> str:
    return hashlib.sha256(f'{canal}|{video_sha}|{props_sha}'.encode()).hexdigest()[:32]


def armazem(root: Path, key: str):
    from src.v4 import orcamento_visao as O
    token = os.getenv('CORINGA_ORCAMENTO_TOKEN')
    if token:
        return O.ArmazemCofre(f'entregas/{key}.json', token)
    if os.getenv('GITHUB_ACTIONS') == 'true':
        raise EntregaBloqueada('E405-ENTREGA-LIVRO-SEM-TOKEN')
    return O.ArmazemLocal(Path(root) / 'entregas' / f'{key}.json')


class Livro:
    def __init__(self, store, key: str, video_sha: str, props_sha: str, *, relogio=time.time):
        self.store, self.key, self.video_sha, self.props_sha, self.relogio = store, key, video_sha, props_sha, relogio

    def _novo(self):
        return {'schema': SCHEMA, 'autorizacao': 'entrega-' + self.key, 'chave': self.key, 'estado': 'NAO_INICIADA',
                'video_sha256': self.video_sha, 'props_sha256': self.props_sha, 'publish': False, 'historico': []}

    def _transicao(self, de: tuple, para: str, **extra):
        def fn(lv):
            lv = lv or self._novo()
            if lv.get('schema') != SCHEMA or lv.get('video_sha256') != self.video_sha or lv.get('props_sha256') != self.props_sha:
                raise EntregaBloqueada('E405-ENTREGA-LIVRO-DIVERGENTE')
            if lv['estado'] not in de:
                return None, dict(lv)
            lv.update(estado=para, **extra)
            lv['historico'].append({'estado': para, 't': round(self.relogio(), 3), **{k: v for k, v in extra.items() if k != 'recibo'}})
            return lv, dict(lv)
        return self.store.aplicar(fn)

    def estado(self) -> dict:
        return self.store.aplicar(lambda lv: (None, dict(lv) if lv else self._novo()))

    def registrar_intencao(self) -> dict:
        lv = self._transicao(('NAO_INICIADA', 'FALHA_COMPROVADA'), 'INTENCAO_REGISTRADA')
        if lv['estado'] in FINAIS_ENTREGUES:
            return lv  # already delivered: caller must not resend
        if lv['estado'] in ('ENVIO_INICIADO', 'AMBIGUA'):
            # A previous run started the call and never confirmed it.
            self._transicao(('ENVIO_INICIADO',), 'AMBIGUA')
            raise EntregaBloqueada('E405-ENTREGA-AMBIGUA: reconciliar com o Telegram antes de reenviar')
        if lv['estado'] != 'INTENCAO_REGISTRADA':
            raise EntregaBloqueada('E405-ENTREGA-ESTADO-' + lv['estado'])
        return lv

    def iniciar_envio(self) -> dict:
        lv = self._transicao(('INTENCAO_REGISTRADA',), 'ENVIO_INICIADO')
        if lv['estado'] != 'ENVIO_INICIADO':
            raise EntregaBloqueada('E405-ENTREGA-ESTADO-' + lv['estado'])
        return lv

    def confirmar(self, message_id: int, recibo: dict) -> dict:
        return self._transicao(('ENVIO_INICIADO', 'AMBIGUA'), 'CONFIRMADA', message_id=message_id, recibo=recibo)

    def ambigua(self, motivo: str) -> dict:
        return self._transicao(('ENVIO_INICIADO',), 'AMBIGUA', motivo=motivo[:200])

    def falha_antes_do_envio(self, motivo: str) -> dict:
        return self._transicao(('INTENCAO_REGISTRADA',), 'FALHA_COMPROVADA', motivo=motivo[:200])

    def reconciliar(self, *, message_id: int | None, evidencia: str) -> dict:
        """Owner/operator resolution of an ambiguous send. Never automatic."""
        if not evidencia or len(evidencia) < 10:
            raise ValueError('E405-RECONCILIACAO-SEM-EVIDENCIA')
        if message_id is not None:
            return self._transicao(('AMBIGUA', 'ENVIO_INICIADO'), 'RECONCILIADA', message_id=int(message_id), evidencia=evidencia[:300])
        return self._transicao(('AMBIGUA', 'ENVIO_INICIADO'), 'FALHA_COMPROVADA', motivo='RECONCILIADA_NAO_RECEBIDA', evidencia=evidencia[:300])
