"""Incremental, atomic private checkpoints of reviewed originals (P16).

Before: checkpoints were built only in the final ``finally`` of E247 and the
archive step depended on ``revisao.json``, which is written *after* that
block. An exception (or a killed runner) left ZIPs without the report the
workflow needed, so verified work was lost.

Now every completed inspection refreshes the package of that original when
its private analyses changed, and an atomic index plus manifest are kept on
disk at all times. Nothing here approves rights or publication.
"""
from __future__ import annotations
import hashlib
import json
import os
import shutil
from pathlib import Path

from src.v3 import pacote_biblioteca as PB

INDICE = 'indice-checkpoints.json'
SCHEMA = 'coringa.checkpoints.incremental.v1'


def escrever_atomico(path: Path, data) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + '.tmp')
    raw = data if isinstance(data, (bytes, str)) else json.dumps(data, ensure_ascii=False, indent=2)
    with tmp.open('wb') as f:
        f.write(raw.encode('utf8') if isinstance(raw, str) else raw)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, path)


class Checkpoints:
    def __init__(self, lib, out: Path):
        self.lib = lib
        self.out = Path(out)
        self.dir = self.out / 'checkpoints'
        self.rows: dict[str, dict] = {}
        self._sig: dict[str, str] = {}

    def _assinatura(self, rec: dict) -> str:
        rows = sorted((r[0], r[1]) for r in self.lib.con.execute(
            'SELECT tipo, conteudo FROM analises WHERE sha256=?', (rec['sha256'],)))
        return hashlib.sha256(json.dumps([rec['sha256'], rows], ensure_ascii=False).encode()).hexdigest()

    def atualizar(self, mid: str) -> dict:
        rec = self.lib.obter(mid)
        if not rec:
            row = {'id': mid, 'estado': 'FALHA_CHECKPOINT', 'motivo': 'REGISTRO_AUSENTE'}
        elif rec['tamanho'] > PB.MAX_TOTAL:
            row = {'id': mid, 'estado': 'LIMITE_PACOTE_ORIGINAL'}
        else:
            sig = self._assinatura(rec)
            if self._sig.get(mid) == sig and self.rows.get(mid, {}).get('estado') == 'PRIVADO_LOCAL':
                return self.rows[mid]
            stage = self.dir / ('.' + mid + '.stage')
            shutil.rmtree(stage, ignore_errors=True)
            try:
                PB.exportar(self.lib, [mid], stage, incluir_analises_privadas=True)
                tmpzip = shutil.make_archive(str(self.dir / ('.' + mid + '.tmp')), 'zip', root_dir=stage)
                final = self.dir / (mid + '.zip')
                os.replace(tmpzip, final)
                row = {'id': mid, 'arquivo': final.name, 'sha256': PB.sha(final), 'estado': 'PRIVADO_LOCAL', 'assinatura_analises': sig}
                self._sig[mid] = sig
            except Exception as e:  # recorded, never fatal for the review itself
                row = {'id': mid, 'estado': 'FALHA_CHECKPOINT', 'motivo': type(e).__name__ + ':' + str(e)[:160]}
            finally:
                shutil.rmtree(stage, ignore_errors=True)
        self.rows[mid] = row
        self._persistir()
        return row

    def _persistir(self) -> None:
        # The archive validator requires the global manifest next to the ZIPs.
        man = self.out / 'manifesto-revisoes.jsonl'
        tmp = self.out / 'manifesto-revisoes.jsonl.tmp'
        self.lib.exportar_manifesto(tmp)
        os.replace(tmp, man)
        escrever_atomico(self.dir / INDICE, {'schema': SCHEMA, 'publicar': False, 'direitos_aprovados': False,
                                            'manifesto_sha256': PB.sha(man), 'checkpoints': [self.rows[k] for k in sorted(self.rows)]})

    def linhas(self) -> list[dict]:
        return [{k: v for k, v in self.rows[k].items() if k != 'assinatura_analises'} for k in sorted(self.rows)]


def recuperar_indice(out: Path) -> dict | None:
    """Read a checkpoint index left by an interrupted run, validating each ZIP digest."""
    p = Path(out) / 'checkpoints' / INDICE
    if not p.is_file():
        return None
    data = json.loads(p.read_text(encoding='utf8'))
    if data.get('schema') != SCHEMA or data.get('publicar') is not False:
        raise ValueError('E405-CHECKPOINT-INDICE')
    validos = []
    for r in data.get('checkpoints', []):
        z = p.parent / str(r.get('arquivo') or '')
        if r.get('estado') == 'PRIVADO_LOCAL' and z.is_file() and PB.sha(z) == r.get('sha256'):
            validos.append(r)
    return {**data, 'validos': validos}
