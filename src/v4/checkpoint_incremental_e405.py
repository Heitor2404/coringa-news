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
import copy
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
    def __init__(self, lib, out: Path, remoto=None):
        self.lib = lib
        self.out = Path(out)
        # 4ª rodada (Tarefa B): optional remote persistence DURING acquisition
        # (aquisicao_dirigida_e405.PersistenciaAquisicao). Receives the same
        # exported package; a remote failure never loses the local checkpoint.
        self.remoto = remoto
        self.falhas_remotas = []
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
                if self.remoto is not None:
                    try:
                        self.remoto.pacote(mid, stage)
                    except Exception as e:  # recorded; the local checkpoint still follows
                        self.falhas_remotas.append({'id': mid, 'erro': type(e).__name__ + ':' + str(e)[:160]})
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
        # Refresh the full inventory by authenticated release ID. Other
        # writers' manifests must remain visible; no repeated tag lookup.
        if self._cache is None:
            self._cache = self.C.exact_release(self.tag, self.run, self.pause)
        else:
            self._cache = self.C.inventory(self._cache,self.run,self.pause)
        return self._cache

    def listar(self):
        r = self._rel()
        return sorted(a['name'] for a in (r or {}).get('assets', []))

    def existe(self, nome):
        return nome in (self.listar() if self._cache is None else [a['name'] for a in self._cache.get('assets', [])])

    def enviar(self, path, nome):
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / nome
            shutil.copyfile(path, p)
            self._cache = self.C.archive(self.tag, [p], run=self.run, pause=self.pause, known_release=self._cache)

    def digest_verificado(self,nome,h):
        """Use the authenticated API SHA receipt; restore still hashes actual bytes."""
        if self._cache is None:self._rel()
        assets=[a for a in (self._cache or {}).get('assets',[]) if a.get('name')==nome]
        if len(assets)!=1:return False
        return assets[0].get('digest')=='sha256:'+h and type(assets[0].get('size')) is int and assets[0]['size']>0

    def baixar(self, nome, destino):
        r = self.run(['release', 'download', self.tag, '--repo', self.C.REPO, '--pattern', nome, '--dir', str(Path(destino).parent), '--clobber'])
        if r.returncode != 0:
            raise RuntimeError('COFRE_DOWNLOAD ' + nome)
        if Path(destino).name != nome:
            os.replace(Path(destino).parent / nome, destino)
        return Path(destino)


class ObjetosPersistentes:
    """Content-addressed objects + append-only, mergeable manifests (P16, 3ª rodada).

    * keys are paths RELATIVE to the stage root (same name in two folders never
      collides; relative layout restored);
    * a JSON output is persisted with every local file it references inside the
      root (a report never travels without its bytes);
    * manifests are named manifesto-<seq>-<writer>-<digest>.json: two writers
      that pick the same seq never overwrite each other; a new instance first
      MERGES every valid manifest, so an update never loses earlier references;
      partially written / corrupted manifests are ignored and reported;
    * an existing remote object is verified (SHA) before being trusted; a
      corrupted one is re-uploaded under a new object name (append-only vaults);
    * originals larger than PARTE_MAX are stored as hashed segments
      (same P08 contract) and reassembled with full-file SHA verification;
    * unchanged originals are never uploaded twice.
    """
    def __init__(self, transporte, *, prefixo='orq', raiz=None, escritor=None, verificar=True, limites=None, bases_referencias=()):
        import uuid
        self.t, self.prefixo = transporte, prefixo
        self.raiz = Path(raiz).resolve() if raiz else None
        self.limites = tuple(Path(p).resolve() for p in limites) if limites is not None else None
        self.bases_referencias = tuple(Path(p).resolve() for p in bases_referencias)
        self.escritor = escritor or f'{os.getpid()}x{uuid.uuid4().hex[:8]}'
        self.verificar = verificar
        self.mapa, self.enviados, self.invalidos, self._ok = {}, [], [], set()
        self._carregar()

    # ── naming ──
    def _permitido(self, path):
        return self.limites is None or any(Path(path).resolve().is_relative_to(p) for p in self.limites)

    def _rel(self, path):
        path = Path(path)
        if not self._permitido(path):
            raise ValueError('E405-OBJETO-FORA-DO-ESCOPO')
        if self.raiz is not None:
            try:
                return path.resolve().relative_to(self.raiz).as_posix()
            except ValueError:
                if self.limites is not None:
                    raise ValueError('E405-OBJETO-FORA-DA-RAIZ')
        return path.name

    # ── object integrity ──
    def _objeto_integro(self, nome, h):
        if nome in self._ok:
            return True
        if not self.t.existe(nome):
            return False
        if not self.verificar:
            return True
        # The vault archive validates SHA and size for every successful upload.
        # Avoid downloading every just-uploaded immutable object a second time.
        if hasattr(self.t,'digest_verificado') and self.t.digest_verificado(nome,h):
            self._ok.add(nome)
            return True
        import tempfile
        d = Path(tempfile.mkdtemp()); x = d / 'v'
        try:
            self.t.baixar(nome, x)
            ok = PB.sha(x) == h
        finally:
            shutil.rmtree(d, ignore_errors=True)
        if ok:
            self._ok.add(nome)
        return ok

    def _enviar_bytes(self, path, h):
        base = 'obj-' + h
        for k in range(8):
            nome = base if k == 0 else f'{base}.r{k}'
            if self._objeto_integro(nome, h):
                return nome
            if not self.t.existe(nome):
                self.t.enviar(path, nome); self.enviados.append(nome)
                if self._objeto_integro(nome, h):
                    return nome
        raise ValueError('E405-OBJETO-REMOTO-CORROMPIDO ' + h)

    def _enviar(self, path, h, tamanho):
        if tamanho <= PB.PARTE_MAX:
            return {'objeto': self._enviar_bytes(path, h)}
        import tempfile
        partes = []
        d = Path(tempfile.mkdtemp())
        try:
            with open(path, 'rb') as f:
                i = 0
                while True:
                    b = f.read(PB.PARTE_MAX)
                    if not b:
                        break
                    ph = hashlib.sha256(b).hexdigest(); pp = d / f'p{i:03d}'; pp.write_bytes(b)
                    partes.append({'objeto': self._enviar_bytes(pp, ph), 'sha256': ph, 'bytes': len(b)}); pp.unlink(); i += 1
        finally:
            shutil.rmtree(d, ignore_errors=True)
        return {'partes': partes}

    # ── public API ──
    def put(self, path, *, dependencias=True, manifestar=True):
        """Persist one file. ``manifestar=False`` batches several puts into ONE
        manifest written by :meth:`confirmar` (fewer vault operations); the
        objects are already uploaded, only their manifest entry waits."""
        path = Path(path); h = PB.sha(path); rel = self._rel(path); tam = path.stat().st_size
        atual = self.mapa.get(rel)
        if not (atual and atual['sha256'] == h):
            self.mapa[rel] = {'sha256': h, 'bytes': tam, **self._enviar(path, h, tam)}
            self._pendente = True
        if dependencias and path.suffix == '.json' and self.raiz is not None:
            for dep in self._referencias(path):
                self.put(dep, dependencias=False, manifestar=False)
        # Commit the report and its dependencies in a single manifest, only
        # after all objects are verified. Never expose a partial report.
        if manifestar:
            self.confirmar()
        return h

    def confirmar(self):
        """Write one manifest for every entry changed since the last one."""
        if getattr(self, '_pendente', False):
            self._manifesto()
            self._pendente = False
            return True
        return False

    def _referencias(self, path):
        """Local files inside the root referenced by a JSON artifact."""
        try:
            doc = json.loads(path.read_text(encoding='utf8'))
        except (OSError, ValueError):
            return []
        out, pilha = set(), [doc]
        while pilha:
            x = pilha.pop()
            if isinstance(x, dict):
                pilha.extend(x.values())
            elif isinstance(x, list):
                pilha.extend(x)
            elif isinstance(x, str) and 0 < len(x) < 400 and '://' not in x and '\n' not in x:
                for base in (self.raiz, Path.cwd(), path.parent, *self.bases_referencias):
                    q = (base / x)
                    try:
                        if q.is_file() and q.resolve().is_relative_to(self.raiz) and self._permitido(q) and q.resolve() != path.resolve():
                            out.add(q.resolve()); break
                    except (OSError, ValueError):
                        continue
        return sorted(out)

    def _manifesto(self):
        import tempfile
        seqs = [m[0] for m in self._listar_manifestos()]
        seq = max(seqs, default=0) + 1
        # 4ª rodada: a manifest carries only the entries THIS writer changed
        # (delta). Merging is unchanged (seq order, later wins, union), but a
        # writer that loaded the map earlier can no longer re-publish a STALE
        # value of a key another writer updated meanwhile (e.g. the acquisition
        # journal written by E247 while the stage orchestrator is alive).
        delta = {k: v for k, v in self.mapa.items() if getattr(self, '_base', {}).get(k) != v}
        if not delta:
            return
        corpo = {'schema': 'coringa.objects.manifest.v2', 'publicar': False, 'seq': seq, 'escritor': self.escritor,
                 'arquivos': dict(sorted(delta.items()))}
        digest = hashlib.sha256(json.dumps(corpo, sort_keys=True).encode()).hexdigest()
        corpo['digest'] = digest
        d = Path(tempfile.mkdtemp()); p = d / f'manifesto-{seq:06d}-{self.escritor}-{digest[:12]}.json'
        p.write_text(json.dumps(corpo, ensure_ascii=False))
        self.t.enviar(p, p.name)
        shutil.rmtree(d, ignore_errors=True)
        self._base = {**getattr(self, '_base', {}), **delta}

    def _listar_manifestos(self):
        out = []
        for n in self.t.listar():
            if not n.startswith('manifesto-') or not n.endswith('.json'):
                continue
            partes = n[len('manifesto-'):-5].split('-')
            try:
                out.append((int(partes[0]), '-'.join(partes[1:]), n))
            except ValueError:
                continue
        return sorted(out)

    def _ler_manifesto(self, nome):
        cache = self.__dict__.setdefault('_lidos', {})
        if nome not in cache:
            cache[nome] = self._ler_manifesto_remoto(nome)
        return copy.deepcopy(cache[nome])

    def _ler_manifesto_remoto(self, nome):
        import tempfile
        d = Path(tempfile.mkdtemp()); x = d / 'm.json'
        try:
            # E407: one transient refusal of the release API must not turn a
            # manifest into 'invalid' (restore aborted, run lost); retried.
            for espera in (0, 2, 5, 12):
                if espera:
                    import time
                    time.sleep(espera)
                try:
                    self.t.baixar(nome, x)
                    m = json.loads(x.read_text(encoding='utf8'))
                    break
                except (OSError, ValueError, RuntimeError):
                    m = None
            if m is None:
                return None
        finally:
            shutil.rmtree(d, ignore_errors=True)
        if not isinstance(m, dict) or not isinstance(m.get('arquivos'), dict):
            return None
        if m.get('schema') == 'coringa.objects.manifest.v2':
            dig = m.pop('digest', None)
            if dig != hashlib.sha256(json.dumps(m, sort_keys=True).encode()).hexdigest():
                return None
        arquivos = {}
        for rel, v in m['arquivos'].items():  # v1 manifests: {name: sha}
            arquivos[rel] = v if isinstance(v, dict) else {'sha256': v, 'objeto': 'obj-' + v}
        return arquivos

    def _carregar(self):
        mapa = {}
        for seq, esc, nome in self._listar_manifestos():
            a = self._ler_manifesto(nome)
            if a is None:
                self.invalidos.append(nome); continue
            mapa.update(a)  # deterministic order (seq, writer): later wins, nothing earlier is lost
        self.mapa = mapa
        self._base = dict(mapa)
        return mapa

    def restaurar(self, destino, *, somente_faltantes=True, preservar_existentes=False):
        """Rebuild the working directory (relative layout) from the merged manifests;
        every object and every reassembled original is SHA-verified."""
        destino = Path(destino); destino.mkdir(parents=True, exist_ok=True)
        self._carregar()
        restaurados = {}
        for rel in self.mapa:
            p = Path(rel)
            out = destino / p
            if p.is_absolute() or '..' in p.parts or not out.resolve().is_relative_to(destino.resolve()) or not self._permitido(out):
                raise ValueError('E405-OBJETO-CAMINHO-INVALIDO ' + str(rel))
        for rel, e in self.mapa.items():
            out = destino / rel
            if preservar_existentes and out.is_file():
                continue
            if somente_faltantes and out.is_file() and PB.sha(out) == e['sha256']:
                continue
            out.parent.mkdir(parents=True, exist_ok=True)
            tmp = out.with_name(out.name + '.restaurando')
            if 'partes' in e:
                with open(tmp, 'wb') as f:
                    for pt in e['partes']:
                        pp = out.with_name(out.name + '.parte')
                        self.t.baixar(pt['objeto'], pp)
                        if PB.sha(pp) != pt['sha256']:
                            pp.unlink(); tmp.unlink(missing_ok=True); raise ValueError('E405-SEGMENTO-SHA ' + rel)
                        f.write(pp.read_bytes()); pp.unlink()
            else:
                self.t.baixar(e['objeto'], tmp)
            if PB.sha(tmp) != e['sha256']:
                tmp.unlink(); raise ValueError('E405-OBJETO-SHA ' + rel)
            os.replace(tmp, out)
            restaurados[rel] = e['sha256']
        self.ultimos_restaurados = restaurados
        return {rel: e['sha256'] for rel, e in self.mapa.items()}
