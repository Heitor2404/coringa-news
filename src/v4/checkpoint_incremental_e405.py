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


# ───────────────────────── P16 (2ª rodada): persistência remota incremental ─────────────────────────
class TransporteLocal:
    """Directory transport (offline tests / local runs). Same contract as the vault."""
    def __init__(self, raiz):
        self.raiz = Path(raiz); self.raiz.mkdir(parents=True, exist_ok=True)

    def existe(self, nome):
        return (self.raiz / nome).is_file()

    def enviar(self, path, nome):
        dst = self.raiz / nome
        if dst.exists():
            return
        tmp = dst.with_name(dst.name + '.tmp'); shutil.copyfile(path, tmp); os.replace(tmp, dst)

    def baixar(self, nome, destino):
        shutil.copyfile(self.raiz / nome, destino); return Path(destino)

    def listar(self):
        return sorted(p.name for p in self.raiz.iterdir() if not p.name.endswith('.tmp'))


class TransporteCofre:
    """Private vault release, append-only (objects never overwritten)."""
    def __init__(self, tag, run=None, pause=None):
        import scripts.cofre_release_resiliente as C
        self.C, self.tag = C, tag
        self.run, self.pause = run or C.invoke, pause or __import__('time').sleep
        self._cache = None

    def _rel(self):
        self._cache = self.C.exact_release(self.tag, self.run, self.pause)
        return self._cache

    def listar(self):
        r = self._rel()
        return sorted(a['name'] for a in (r or {}).get('assets', []))

    def existe(self, nome):
        return nome in (self.listar() if self._cache is None else [a['name'] for a in self._cache.get('assets', [])])

    def enviar(self, path, nome):
        import tempfile
        d = Path(tempfile.mkdtemp()); p = d / nome; shutil.copyfile(path, p)
        self.C.archive(self.tag, [p], run=self.run, pause=self.pause); self._cache = None

    def baixar(self, nome, destino):
        r = self.run(['release', 'download', self.tag, '--repo', self.C.REPO, '--pattern', nome, '--dir', str(Path(destino).parent), '--clobber'])
        if r.returncode != 0:
            raise RuntimeError('COFRE_DOWNLOAD ' + nome)
        if Path(destino).name != nome:
            os.replace(Path(destino).parent / nome, destino)
        return Path(destino)


class ObjetosPersistentes:
    """Content-addressed objects (obj-<sha256>) + versioned manifests.

    A 45 MB original is uploaded once; adding an observation only uploads the
    small changed artifact and a new manifest. Manifests are append-only
    (manifesto-<seq>.json), each mapping logical names to object SHAs, so a
    run can be restored after total loss of the local directory.
    """
    def __init__(self, transporte, *, prefixo='orq'):
        self.t, self.prefixo, self.mapa, self.enviados = transporte, prefixo, {}, []

    def put(self, path):
        path = Path(path); h = PB.sha(path); nome = 'obj-' + h
        if not self.t.existe(nome):
            self.t.enviar(path, nome); self.enviados.append(nome)
        self.mapa[path.name] = h
        self._manifesto()
        return h

    def _manifesto(self):
        import tempfile
        seqs = [int(n.split('-')[1].split('.')[0]) for n in self.t.listar() if n.startswith('manifesto-')]
        seq = max(seqs, default=0) + 1
        d = Path(tempfile.mkdtemp()); p = d / f'manifesto-{seq:06d}.json'
        p.write_text(json.dumps({'schema': 'coringa.objects.manifest.v1', 'publicar': False, 'seq': seq, 'arquivos': dict(sorted(self.mapa.items()))}, ensure_ascii=False))
        self.t.enviar(p, p.name)

    def restaurar(self, destino):
        """Rebuild the working directory from the latest manifest; every object SHA verified."""
        destino = Path(destino); destino.mkdir(parents=True, exist_ok=True)
        mans = sorted(n for n in self.t.listar() if n.startswith('manifesto-'))
        if not mans:
            return {}
        tmp = destino / '.manifesto.tmp'; self.t.baixar(mans[-1], tmp)
        m = json.loads(tmp.read_text()); tmp.unlink()
        for nome, h in m['arquivos'].items():
            out = destino / nome
            self.t.baixar('obj-' + h, out)
            if PB.sha(out) != h:
                out.unlink(); raise ValueError('E405-OBJETO-SHA ' + nome)
        self.mapa = dict(m['arquivos'])
        return m['arquivos']
