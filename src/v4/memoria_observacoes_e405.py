"""Persistent memory of pixel observations (P05).

The asset-first observer asked the vision model again for the same file and
the same windows on every run. Observations are now stored in the existing
V3 library (and therefore in checkpoint packages) under a key built only
from stable elements: file SHA-256, exact window starts and span, sampled
fractions, contract version, model list and the registered factual scope
(the observation prompt, which is built from the source brief). The AI's
own descriptions are never part of the identity. A stored observation is a
*hint*: it never approves a file nor grants coverage; the E247 review and
the bridge gates remain mandatory.
"""
from __future__ import annotations
import hashlib
import json
import math

CONTRATO = 'E405.observacao_pixels.v1'


def _r(x):
    return round(float(x), 6)


def chave(sha256: str, starts, span, fractions, prompt: str, modelos) -> str:
    ident = {'contrato': CONTRATO, 'sha256': sha256, 'starts_s': [_r(a) for a in starts], 'span_s': _r(span),
             'fracoes': [_r(f) for f in fractions], 'escopo_sha256': hashlib.sha256(prompt.encode()).hexdigest(), 'modelos': list(modelos)}
    # Same key format accepted by the checkpoint contract: documental:<64 hex>.
    return 'documental:' + hashlib.sha256(json.dumps(ident, sort_keys=True).encode()).hexdigest()


def registro(sha256, starts, span, dur, prompt, modelos, response) -> dict:
    return {'tipo_registro': 'OBSERVACAO_PIXELS', 'contrato': CONTRATO, 'publicar': False, 'direitos_aprovados': False,
            'aprovacao': False, 'credito_cobertura': False, 'sha256': sha256, 'starts_s': [_r(a) for a in starts], 'span_s': _r(span),
            'duration_s': dur, 'escopo_sha256': hashlib.sha256(prompt.encode()).hexdigest(), 'modelos': list(modelos), 'response': response}


def reutilizavel(rec, sha256, starts, dur) -> bool:
    return (isinstance(rec, dict) and rec.get('tipo_registro') == 'OBSERVACAO_PIXELS' and rec.get('contrato') == CONTRATO
            and rec.get('publicar') is False and rec.get('aprovacao') is False and rec.get('sha256') == sha256
            and rec.get('starts_s') == [_r(a) for a in starts] and isinstance(dur, (int, float)) and math.isfinite(dur)
            and rec.get('duration_s') == dur and isinstance(rec.get('response'), dict))
