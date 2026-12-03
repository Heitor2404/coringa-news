"""Persistent, incremental index of the private vault (P17).

Before: every recovery listed up to 1,200 releases, downloaded manifests
(<= 8 MB each) and recomputed relevance from scratch. Now the rows needed by
relevance are projected once into small immutable *delta* files stored in a
single private release of the existing vault (``review-indice-acervo``).
A later run loads the deltas, skips every release already indexed with the
same package digests and only downloads manifests of new or changed
releases. Deltas are append-only (never overwritten), SHA-verified on
download by the existing archive tooling. No new service.
"""
from __future__ import annotations
import json
import re

SCHEMA = 'coringa.vault.index.delta.v1'
TAG = 'review-indice-acervo'
DELTA_RE = r'indice-delta-[0-9]+-[0-9]+\.json'

_REV_KEYS = ('sha256_origem', 'publicar', 'revisao_id', 'pixels_sha256', 'necessidade_id', 'mostrar')
_DEC_KEYS = ('estado', 'direitos_aprovados', 'publicar', 'revisao_id')


def _proj_analise(rec):
    if not isinstance(rec, dict):
        return None
    out = {k: rec[k] for k in ('publicar', 'direitos_aprovados', 'escopo_pesquisa', 'pista_aquisicao_pendente') if k in rec}
    if isinstance(rec.get('revisao'), dict):
        out['revisao'] = {k: rec['revisao'][k] for k in _REV_KEYS if k in rec['revisao']}
    if isinstance(rec.get('decisao'), dict):
        out['decisao'] = {k: rec['decisao'][k] for k in _DEC_KEYS if k in rec['decisao']}
    return out


def projetar_linha(row: dict) -> dict:
    """Only the fields read by relevance (lexical + historical + memory)."""
    out = {k: row.get(k) for k in ('id', 'sha256', 'tipo', 'titulo', 'descricao', 'mostra', 'url_pagina') if row.get(k) is not None}
    an = {k: _proj_analise(v) for k, v in (row.get('analises') or {}).items() if str(k).startswith('documental:')}
    if an:
        out['analises'] = {k: v for k, v in an.items() if v}
    return out


def _pacotes(rel):
    return {a['name']: {'digest': a.get('digest'), 'size': a.get('size')} for a in rel.get('assets', [])
            if re.fullmatch(r'cm-[0-9a-f]{12}\.zip', a.get('name', ''))}


def carregar(deltas: list[dict]) -> dict:
    idx = {}
    for d in deltas:
        if d.get('schema') != SCHEMA or d.get('publicar') is not False:
            raise ValueError('E405-INDICE-ESQUEMA')
        for tag, e in (d.get('releases') or {}).items():
            idx[tag] = e
    return idx


def indexado(idx: dict, rel: dict) -> bool:
    e = idx.get(rel.get('tag_name'))
    return bool(e) and e.get('pacotes') == _pacotes(rel)


def entrada(rel: dict, manifest_rows: list[dict]) -> dict:
    pac = _pacotes(rel)
    rows = [projetar_linha(r) for r in manifest_rows if re.fullmatch(r'cm-[0-9a-f]{12}', str(r.get('id', ''))) and r['id'] + '.zip' in pac]
    man = next((a for a in rel.get('assets', []) if a.get('name') == 'manifesto-revisoes.jsonl'), {})
    return {'manifest_digest': man.get('digest'), 'pacotes': pac, 'linhas': rows}


def novo_delta(entradas: dict, run_id: str) -> tuple[str, dict]:
    if not re.fullmatch(r'[0-9]+-[0-9]+', run_id):
        raise ValueError('E405-INDICE-RUN')
    return f'indice-delta-{run_id}.json', {'schema': SCHEMA, 'publicar': False, 'direitos_aprovados': False, 'releases': entradas}


def baixar_deltas(releases: list[dict], download) -> list[dict]:
    """download(tag, asset) -> Path, already SHA-verified by the caller."""
    rel = next((r for r in releases if r.get('tag_name') == TAG), None)
    if not rel:
        return []
    out = []
    for a in sorted(rel.get('assets', []), key=lambda a: a['name']):
        if re.fullmatch(DELTA_RE, a.get('name', '')) and 0 < (a.get('size') or 0) <= 8_000_000:
            out.append(json.loads(download(TAG, a).read_text(encoding='utf8')))
    return out
