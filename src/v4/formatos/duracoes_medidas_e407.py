"""E407 — duração MEDIDA de cada frase já narrada alimenta o planejamento.

Antes da voz, o seletor estima o tempo de fala de uma frase por um intervalo
genérico (1,85–3,0 palavras/s). Quando a narração preservada desta pauta já
foi medida (palavras com tempo, mesmo áudio), o tempo REAL de cada frase de
texto idêntico é conhecido: o planejamento, a aquisição dirigida e o ensaio
passam a exigir a capacidade de imagem que a frase realmente ocupa (± os
dois cortes J/L que a cercam, condição necessária), e não a do intervalo genérico.

Chave = texto normalizado da frase: frase alterada volta ao intervalo genérico
(nunca usa tempo obsoleto). Só medições reais (``PALAVRAS_MEDIDAS``) entram.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import unicodedata
from pathlib import Path

SCHEMA = 'coringa.e407.duracoes_medidas.v1'
ARQUIVO = 'duracoes-medidas-e407.json'
ENV = 'CORINGA_E407_DURACOES_MEDIDAS'
# Necessary condition only: a claim's picture may move at BOTH of its
# boundaries, by up to a chapter J/L cut (36 frames) each. The post-voice joint
# solver remains the authority; a tighter band here wrongly discarded
# sentences in run 48622138653 (±0,5 s excluded 6 feasible units).
TOLERANCIA_S = 2 * 36 / 30
_CACHE: dict = {}


def chave(texto: str) -> str:
    t = unicodedata.normalize('NFKD', texto or '').encode('ascii', 'ignore').decode().lower()
    t = ' '.join(re.findall(r'[a-z0-9]+', t))
    return hashlib.sha256(t.encode()).hexdigest()[:24]


def gravar(destino: Path, case, fala_ends, words, *, audio_sha256: str, medicao: str):
    from . import replanejamento_temporal_e405 as RT
    if medicao != 'PALAVRAS_MEDIDAS':
        return None
    d = RT.duracoes_faladas(case, fala_ends, words)
    por = {}
    for (k, j), s in d.items():
        cl = case['chapters'][k]['claims'][j]
        por[chave(cl['text'])] = round(s, 3)
    art = {'schema': SCHEMA, 'publicar': False, 'audio_sha256': audio_sha256, 'medicao': medicao, 'por_texto': por}
    Path(destino).write_text(json.dumps(art, indent=1))
    return art


def carregar(caminho=None) -> dict:
    caminho = caminho or os.getenv(ENV)
    if not caminho:
        return {}
    p = Path(caminho)
    if not p.is_file():
        return {}
    k = (str(p.resolve()), p.stat().st_mtime_ns)
    if k not in _CACHE:
        d = json.loads(p.read_text())
        _CACHE.clear()
        _CACHE[k] = d.get('por_texto') or {} if d.get('schema') == SCHEMA and d.get('medicao') == 'PALAVRAS_MEDIDAS' else {}
    return _CACHE[k]


def segundos(textos) -> float | None:
    """Measured seconds of these sentences spoken together, or None."""
    m = carregar()
    if not m or not textos:
        return None
    junto = m.get(chave(' '.join(textos)))
    if junto is not None:
        return junto
    partes = [m.get(chave(t)) for t in textos]
    return sum(partes) if all(x is not None for x in partes) else None
