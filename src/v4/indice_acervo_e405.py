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


BASE_SCHEMA = 'coringa.vault.index.base.v1'
NOME_RE = re.compile(r'indice-(delta|base)-([0-9]+)-([0-9]+)\.json')
# Readers load at most one base plus COMPACTAR_APOS deltas; a writer that sees
# more emits a new consolidated base (append-only, older files preserved).
COMPACTAR_APOS = 20


def ordem(nome: str):
    m = NOME_RE.fullmatch(nome)
    if not m:
        raise ValueError('E405-INDICE-NOME')
    return (int(m[2]), int(m[3]), m[1] == 'base')


def _aplicar(idx: dict, doc: dict) -> None:
    if doc.get('schema') not in (SCHEMA, BASE_SCHEMA) or doc.get('publicar') is not False:
        raise ValueError('E405-INDICE-ESQUEMA')
    for tag, e in (doc.get('releases') or {}).items():
        idx[tag] = e


def carregar(docs) -> dict:
    """docs: list of dicts (legacy) or (name, dict). Latest base + newer deltas, numeric order."""
    pares = [(None, d) if isinstance(d, dict) else d for d in docs]
    nomeados = [(n, d) for n, d in pares if n]
    idx: dict = {}
    for _, d in [(n, d) for n, d in pares if not n]:
        _aplicar(idx, d)
    bases = sorted((x for x in nomeados if ordem(x[0])[2]), key=lambda x: ordem(x[0]))
    incluidos = set()
    if bases:
        nome, base = bases[-1]
        if base.get('schema') != BASE_SCHEMA:
            raise ValueError('E405-INDICE-ESQUEMA')
        _aplicar(idx, base)
        incluidos = set(base.get('inclui') or [])
    for nome, d in sorted((x for x in nomeados if not ordem(x[0])[2]), key=lambda x: ordem(x[0])):
        if nome not in incluidos:
            _aplicar(idx, d)
    return idx


def indexado(idx: dict, rel: dict) -> bool:
    e = idx.get(rel.get('tag_name'))
    man = next((a for a in rel.get('assets', []) if a.get('name') == 'manifesto-revisoes.jsonl'), {})
    # Packages AND manifest digest must match; a re-written manifest is re-read.
    return bool(e) and e.get('pacotes') == _pacotes(rel) and e.get('manifest_digest') == man.get('digest')


def entrada(rel: dict, manifest_rows: list[dict]) -> dict:
    pac = _pacotes(rel)
    rows = [projetar_linha(r) for r in manifest_rows if re.fullmatch(r'cm-[0-9a-f]{12}', str(r.get('id', ''))) and r['id'] + '.zip' in pac]
    man = next((a for a in rel.get('assets', []) if a.get('name') == 'manifesto-revisoes.jsonl'), {})
    return {'manifest_digest': man.get('digest'), 'pacotes': pac, 'linhas': rows}


def novo_delta(entradas: dict, run_id: str) -> tuple[str, dict]:
    if not re.fullmatch(r'[0-9]+-[0-9]+', run_id):
        raise ValueError('E405-INDICE-RUN')
    return f'indice-delta-{run_id}.json', {'schema': SCHEMA, 'publicar': False, 'direitos_aprovados': False, 'releases': entradas}


def nova_base(idx: dict, incluidos: list[str], run_id: str) -> tuple[str, dict]:
    if not re.fullmatch(r'[0-9]+-[0-9]+', run_id):
        raise ValueError('E405-INDICE-RUN')
    return f'indice-base-{run_id}.json', {'schema': BASE_SCHEMA, 'publicar': False, 'direitos_aprovados': False,
                                          'inclui': sorted(incluidos, key=ordem), 'releases': idx}


def baixar_deltas(releases: list[dict], download, localizar=None) -> list:
    """Returns [(name, doc)]: latest base + deltas it does not include (bounded read).
    localizar() finds the index release directly (independent of recent listing)."""
    rel = None
    if localizar is not None:
        try:
            rel = localizar()
        except Exception:
            rel = None
    rel = rel or next((r for r in releases if r.get('tag_name') == TAG), None)
    if not rel:
        return []
    assets = [a for a in rel.get('assets', []) if NOME_RE.fullmatch(a.get('name', '')) and 0 < (a.get('size') or 0) <= 50_000_000]
    bases = sorted((a for a in assets if ordem(a['name'])[2]), key=lambda a: ordem(a['name']))
    out, incluidos = [], set()
    if bases:
        b = json.loads(download(TAG, bases[-1]).read_text(encoding='utf8'))
        out.append((bases[-1]['name'], b))
        incluidos = set(b.get('inclui') or [])
    for a in sorted((a for a in assets if not ordem(a['name'])[2] and a['name'] not in incluidos), key=lambda a: ordem(a['name'])):
        out.append((a['name'], json.loads(download(TAG, a).read_text(encoding='utf8'))))
    return out
