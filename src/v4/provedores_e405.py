"""Central classification of provider failures (P09, P15, P18).

Before: each route decided on its own. The E247 reviewer stopped the whole
provider on any message containing "429" (a per-minute limit included), the
asset-first planner turned a transient failure into a permanent lacuna for
the session, and the authorized narration made a single attempt on the main
key. This module only *classifies* and gives retry advice; it never creates
quotas, never enables paid providers and never swallows accounting.
"""
from __future__ import annotations
import re

LIMITE_DIARIO = 'LIMITE_DIARIO'
LIMITE_TEMPORARIO = 'LIMITE_TEMPORARIO'
SOBRECARGA = 'SOBRECARGA'
REDE = 'REDE'
FORMATO = 'FORMATO'
MODELO_INDISPONIVEL = 'MODELO_INDISPONIVEL'
CREDENCIAL = 'CREDENCIAL'
BLOQUEIO_POLITICA = 'BLOQUEIO_POLITICA'
INTERNA = 'INTERNA'

TRANSITORIAS = frozenset({LIMITE_TEMPORARIO, SOBRECARGA, REDE})
# Categories after which retrying the same key is pointless for the run.
ESGOTA_CHAVE = frozenset({LIMITE_DIARIO, CREDENCIAL})
# Categories that must stop the provider route for the whole run.
INTERROMPE_ROTA = frozenset({BLOQUEIO_POLITICA})

_REDE_TIPOS = ('ConnectionError', 'ConnectTimeout', 'ReadTimeout', 'Timeout', 'TimeoutError', 'ChunkedEncodingError',
               'RemoteDisconnected', 'ConnectionResetError', 'SSLError', 'ProtocolError', 'IncompleteRead')


def _texto(x) -> tuple[str, str]:
    if isinstance(x, BaseException):
        return type(x).__name__, str(x)
    if isinstance(x, dict):
        return str(x.get('tipo') or ''), str(x.get('motivo') or x.get('erro') or '')
    return '', str(x)


def _cota_do_dia(m: str) -> bool:
    # Same rule as src/gemini._cota_do_dia (quotaId PerMinute vs PerDay).
    if 'perminute' in m or 'per minute' in m:
        return False
    return 'limit: 0' in m or 'perday' in m or 'per day' in m


def classificar(falha) -> str:
    tipo, msg = _texto(falha)
    m = msg.lower()
    if tipo in ('OperacaoNegada', 'SaldoEsgotado') or any(k in m for k in ('provedor-nao-gratuito', 'faturamento', 'operacaonegada', 'orcamento-visao', 'e247-orcamento')):
        return BLOQUEIO_POLITICA
    if re.search(r'\b(401|403)\b', m) or any(k in m for k in ('api key not valid', 'permission_denied', 'unauthenticated', 'api_key_invalid', 'sem gemini_api_key')):
        return CREDENCIAL
    if re.search(r'\b429\b', m) or 'resource_exhausted' in m or 'quota' in m or 'rate limit' in m:
        return LIMITE_DIARIO if _cota_do_dia(m) else LIMITE_TEMPORARIO
    if re.search(r'\b(500|502|503)\b', m) or 'unavailable' in m or 'overloaded' in m or 'sobrecarg' in m:
        return SOBRECARGA
    if tipo in _REDE_TIPOS or re.search(r'\b504\b', m) or any(k in m for k in ('deadline', 'timed out', 'timeout', 'connection reset', 'connection aborted', 'temporary failure in name resolution', 'max retries exceeded')):
        return REDE
    if re.search(r'\b404\b', m) or ('model' in m and ('not found' in m or 'not supported' in m)) or 'modelo indispon' in m:
        return MODELO_INDISPONIVEL
    if tipo in ('JSONDecodeError',) or any(k in m for k in ('json', 'formato', 'schema', 'invalid', 'pcm-invalido', 'e405-af-')) or re.search(r'\b400\b', m):
        return FORMATO
    return INTERNA


def transitoria(falha) -> bool:
    return (falha if isinstance(falha, str) and falha in TRANSITORIAS else classificar(falha)) in TRANSITORIAS


def espera_s(tentativa: int, categoria: str, sugerida: float | None = None) -> float:
    """Bounded exponential backoff. Provider-suggested delay wins when present."""
    if categoria not in TRANSITORIAS:
        return 0.0
    if sugerida is not None and sugerida >= 0:
        return min(60.0, float(sugerida) + 1)
    base = {LIMITE_TEMPORARIO: 20.0, SOBRECARGA: 8.0, REDE: 4.0}[categoria]
    return min(60.0, base * (2 ** max(0, tentativa)))


def espera_sugerida(falha) -> float | None:
    _, msg = _texto(falha)
    m = re.search(r'retry in ([0-9.]+)s|retrydelay["\': ]+([0-9.]+)s', msg, re.I)
    return float(next(g for g in m.groups() if g)) if m else None


class Rota:
    """Per-run availability of one provider route, decided by category.

    Replaces "any 429 stops everything": only policy blocks stop immediately;
    exhausted keys are tracked separately; consecutive *non-progress* failures
    keep the historical loop guard (default 3) so nothing can spin forever.
    """

    def __init__(self, max_consecutivas: int = 3):
        self.max_consecutivas = max_consecutivas
        self.consecutivas = 0
        self.parada: str | None = None
        self.eventos: list[dict] = []

    def falhou(self, falha, **extra) -> str:
        cat = classificar(falha)
        self.consecutivas += 1
        self.eventos.append({'categoria': cat, 'tipo': _texto(falha)[0], **extra})
        if cat in INTERROMPE_ROTA or cat == LIMITE_DIARIO or cat == CREDENCIAL:
            self.parada = cat
        elif self.consecutivas >= self.max_consecutivas:
            self.parada = 'FALHAS_CONSECUTIVAS:' + cat
        return cat

    def sucesso(self) -> None:
        self.consecutivas = 0

    @property
    def ativa(self) -> bool:
        return self.parada is None

    def resumo(self) -> dict:
        por = {}
        for e in self.eventos:
            por[e['categoria']] = por.get(e['categoria'], 0) + 1
        return {'parada': self.parada, 'falhas_por_categoria': por, 'eventos': self.eventos[-50:]}
