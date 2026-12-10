"""E407 — medidor de palavras FIXADO: modelo Whisper com procedência, revisão e integridade verificadas.

Origem oficial: Hugging Face ``Systran/faster-whisper-base`` (MIT), formato
CTranslate2 usado pelo ``faster-whisper``. Uma revisão (commit) da origem é
baixada UMA vez por uma etapa isolada do GitHub, SEM segredo e com permissão
somente de leitura (``.github/workflows/e407-modelo-whisper.yml``); o job
publica um artefato com o manifesto. Depois, a cópia é conferida e guardada:

  * localmente em ``~/.cache/coringa/modelos/whisper-base/<revisao>/``;
  * no cofre privado numa release IMUTÁVEL por revisão
    (``insumo-whisper-base-<revisao12>``; nunca ``--clobber``; se já existir,
    só é aceita se o manifesto remoto for idêntico).

Regras do manifesto (auditoria §834-ART): schema e repositório exatos; revisão
de 40 hex; conjunto de arquivos EXATO (nem faltando nem sobrando); SHA-256 e
tamanho de cada arquivo; versões do medidor. Cópia corrompida é REJEITADA
explicitamente (nunca cai silenciosamente para o hub quando o modo fixado foi
pedido). A identidade de uma medição inclui o hash do manifesto, não só o nome
do modelo.

    python -m scripts.modelo_whisper_e407 semear <pasta> [revisao]   # job isolado (rede HF, sem segredo)
    python -m scripts.modelo_whisper_e407 importar <pasta_artefato>  # local: confere e instala no cache
    python -m scripts.modelo_whisper_e407 guardar                    # local: release imutável no cofre
    python -m scripts.modelo_whisper_e407 garantir                   # local/CI: instala do cofre se faltar
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

SCHEMA = 'coringa.e407.modelo_whisper.v2'
REPO_HF = 'Systran/faster-whisper-base'
LICENCA = 'MIT'
ARQUIVOS = ('config.json', 'model.bin', 'tokenizer.json', 'vocabulary.txt')
COFRE = 'Heitor2404/coringa-cofre'
MANIFESTO = 'manifesto-whisper.json'
# Revisão e manifesto APROVADOS (semeadura isolada run 48610611552, conferida no
# CI; autorização do Heitor 10/12/2026). Outra revisão exige nova aprovação.
REVISAO_APROVADA = os.getenv('CORINGA_WHISPER_REVISAO') or 'ebe41f70d5b6dfa9166e2c581c45c9c0cfc57b66'
MANIFESTO_APROVADO = '087ffa979791052ebdf64b310f329dcf3986801b8124791fcddee0a2693ec185'
SEMEADURA_RUN = 48610611552
ARTEFATO = 'whisper-base-fixado'
BASE = Path(os.getenv('CORINGA_MODELOS_DIR', Path.home() / '.cache' / 'coringa' / 'modelos')) / 'whisper-base'


class ModeloInvalido(ValueError):
    pass


def sha(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, 'rb') as f:
        for b in iter(lambda: f.read(1 << 20), b''):
            h.update(b)
    return h.hexdigest()


def hash_manifesto(m: dict) -> str:
    return hashlib.sha256(json.dumps(m, sort_keys=True, separators=(',', ':')).encode()).hexdigest()


def tag(revisao: str) -> str:
    return f'insumo-whisper-base-{revisao[:12]}'


def semear(pasta: Path, revisao: str | None = None) -> dict:
    """Etapa isolada: baixa a revisão (resolvida se não informada) da origem oficial."""
    from huggingface_hub import HfApi, hf_hub_download
    import huggingface_hub
    pasta.mkdir(parents=True, exist_ok=True)
    info = HfApi().model_info(REPO_HF, revision=revisao)
    rev = info.sha
    remotos = sorted(s.rfilename for s in info.siblings)
    for n in ARQUIVOS:
        hf_hub_download(REPO_HF, n, revision=rev, local_dir=str(pasta))
    m = {'schema': SCHEMA, 'repo': REPO_HF, 'origem': f'https://huggingface.co/{REPO_HF}', 'revisao': rev, 'licenca': LICENCA,
         'arquivos': {n: {'sha256': sha(pasta / n), 'bytes': (pasta / n).stat().st_size} for n in ARQUIVOS},
         'arquivos_na_origem': remotos, 'baixado_por': {'huggingface_hub': huggingface_hub.__version__},
         'formato': 'ctranslate2', 'uso': 'medicao de palavras (faster-whisper), insumo interno'}
    (pasta / MANIFESTO).write_text(json.dumps(m, indent=1, sort_keys=True))
    return m


def validar_manifesto(m: dict, revisao: str | None = REVISAO_APROVADA) -> dict:
    if not isinstance(m, dict) or m.get('schema') != SCHEMA or m.get('repo') != REPO_HF or m.get('licenca') != LICENCA:
        raise ModeloInvalido('E407-WHISPER-MANIFESTO-PROCEDENCIA')
    if not isinstance(m.get('revisao'), str) or not re.fullmatch(r'[0-9a-f]{40}', m['revisao']):
        raise ModeloInvalido('E407-WHISPER-REVISAO-INVALIDA')
    if revisao and m['revisao'] != revisao:
        raise ModeloInvalido('E407-WHISPER-REVISAO-NAO-APROVADA')
    arq = m.get('arquivos')
    if not isinstance(arq, dict) or set(arq) != set(ARQUIVOS):
        raise ModeloInvalido('E407-WHISPER-CONJUNTO-DE-ARQUIVOS')
    for n, d in arq.items():
        if not isinstance(d, dict) or not re.fullmatch(r'[0-9a-f]{64}', str(d.get('sha256'))) or not isinstance(d.get('bytes'), int) or d['bytes'] <= 0:
            raise ModeloInvalido('E407-WHISPER-ARQUIVO-SEM-HASH:' + n)
    return m


def conferir(pasta: Path, revisao: str | None = REVISAO_APROVADA) -> dict | None:
    """None = não há cópia; ModeloInvalido = cópia presente porém corrompida/divergente."""
    p = Path(pasta) / MANIFESTO
    if not p.is_file():
        return None
    try:
        m = json.loads(p.read_text())
    except ValueError:
        raise ModeloInvalido('E407-WHISPER-MANIFESTO-ILEGIVEL')
    validar_manifesto(m, revisao)
    extras = {x.name for x in Path(pasta).iterdir() if x.is_file()} - set(ARQUIVOS) - {MANIFESTO}
    if extras:
        raise ModeloInvalido('E407-WHISPER-ARQUIVOS-EXTRAS:' + ','.join(sorted(extras)))
    for n, d in m['arquivos'].items():
        f = Path(pasta) / n
        if not f.is_file() or f.stat().st_size != d['bytes'] or sha(f) != d['sha256']:
            raise ModeloInvalido('E407-WHISPER-ARQUIVO-CORROMPIDO:' + n)
    return m


def instalar(origem: Path, revisao: str | None = REVISAO_APROVADA) -> tuple[Path, dict]:
    """Confere uma pasta (artefato do job ou download do cofre) e instala em BASE/<revisao>."""
    m = conferir(origem, revisao)
    if m is None:
        raise ModeloInvalido('E407-WHISPER-SEM-MANIFESTO')
    if revisao == REVISAO_APROVADA and hash_manifesto(m) != MANIFESTO_APROVADO:
        raise ModeloInvalido('E407-WHISPER-MANIFESTO-NAO-APROVADO')
    destino = BASE / m['revisao']
    if destino.exists():
        if conferir(destino, m['revisao']) != m:
            raise ModeloInvalido('E407-WHISPER-INSTALADO-DIVERGENTE')
        return destino, m
    tmp = Path(tempfile.mkdtemp(dir=BASE.parent if BASE.parent.exists() else None))
    for n in (*ARQUIVOS, MANIFESTO):
        shutil.copyfile(Path(origem) / n, tmp / n)
    conferir(tmp, m['revisao'])
    destino.parent.mkdir(parents=True, exist_ok=True)
    tmp.rename(destino)
    (BASE / 'ATUAL').write_text(m['revisao'])
    return destino, m


def local(revisao: str | None = REVISAO_APROVADA) -> tuple[Path, dict] | None:
    rev = revisao or ((BASE / 'ATUAL').read_text().strip() if (BASE / 'ATUAL').is_file() else None)
    if not rev:
        return None
    m = conferir(BASE / rev, rev)
    return (BASE / rev, m) if m else None


def guardar(revisao: str | None = None) -> str:
    """Release IMUTÁVEL no cofre (uma por revisão). Existente: só aceita manifesto idêntico."""
    pasta, m = local(revisao) or (None, None)
    if not m:
        raise ModeloInvalido('E407-WHISPER-NADA-A-GUARDAR')
    t = tag(m['revisao'])
    r = subprocess.run(['gh', 'release', 'view', t, '-R', COFRE, '--json', 'assets', '-q', '[.assets[].name]'], capture_output=True, text=True)
    if r.returncode == 0:
        d = Path(tempfile.mkdtemp())
        subprocess.run(['gh', 'release', 'download', t, '-R', COFRE, '-p', MANIFESTO, '-D', str(d)], check=True)
        if json.loads((d / MANIFESTO).read_text()) != m:
            raise ModeloInvalido('E407-WHISPER-RELEASE-EXISTENTE-DIVERGENTE')
        if set(json.loads(r.stdout)) != set(ARQUIVOS) | {MANIFESTO}:
            raise ModeloInvalido('E407-WHISPER-RELEASE-INCOMPLETA')
        return t
    nota = (f"Insumo interno (não publicar): faster-whisper base, origem {m['origem']}, revisão {m['revisao']}, "
            f"licença {LICENCA}. Manifesto {hash_manifesto(m)[:16]}. Imutável: nova revisão = nova release.")
    subprocess.run(['gh', 'release', 'create', t, '-R', COFRE, '--title', t, '--notes', nota,
                    *[str(pasta / n) for n in (*ARQUIVOS, MANIFESTO)]], check=True)
    return t


def garantir(revisao: str | None = REVISAO_APROVADA) -> tuple[Path, dict]:
    """Cópia local conferida; se faltar, baixa a release imutável do cofre e confere."""
    x = local(revisao)
    if x:
        return x
    if not revisao:
        raise ModeloInvalido('E407-WHISPER-REVISAO-NAO-DEFINIDA')
    d = Path(tempfile.mkdtemp())
    subprocess.run(['gh', 'release', 'download', tag(revisao), '-R', COFRE, '-D', str(d)], check=True)
    return instalar(d, revisao)


if __name__ == '__main__':
    a = sys.argv[1:]
    if a[0] == 'semear':
        print(json.dumps(semear(Path(a[1]), a[2] if len(a) > 2 else None), indent=1))
    elif a[0] == 'importar':
        p, m = instalar(Path(a[1]), REVISAO_APROVADA)
        print(p, m['revisao'], hash_manifesto(m))
    elif a[0] == 'guardar':
        print(guardar(a[1] if len(a) > 1 else None))
    elif a[0] == 'garantir':
        p, m = garantir(a[1] if len(a) > 1 else REVISAO_APROVADA)
        print(p, m['revisao'])
