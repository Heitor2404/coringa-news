"""E407 — medidor de palavras fixado e guardado no cofre (reuso permanente).

O modelo Whisper usado para medir palavras (faster-whisper, ``base``,
Systran/faster-whisper-base) é baixado UMA vez da origem oficial por um job do
GitHub, com a revisão resolvida e o SHA-256 de cada arquivo, e guardado como
release do cofre privado. Depois, CI e ensaio local carregam exatamente esses
bytes (sem Hugging Face, sem rede de modelo): a mesma narração medida no CI e
aqui dá as mesmas palavras, e o cache de palavras inclui a identidade do modelo.

    python -m scripts.modelo_whisper_e407 semear  <pasta>   # CI, com rede HF
    python -m scripts.modelo_whisper_e407 publicar <pasta>  # CI, GH_TOKEN do cofre
    python -m scripts.modelo_whisper_e407 garantir          # CI/local: baixa do cofre e confere
"""
from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

REPO_HF = 'Systran/faster-whisper-base'
ARQUIVOS = ('model.bin', 'config.json', 'tokenizer.json', 'vocabulary.txt')
COFRE = 'Heitor2404/coringa-cofre'
TAG = 'insumos-e407-whisper-base'
MANIFESTO = 'manifesto-whisper.json'
LOCAL = Path(os.getenv('CORINGA_MODELOS_DIR', Path.home() / '.cache' / 'coringa' / 'modelos')) / 'whisper-base'


def sha(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, 'rb') as f:
        for b in iter(lambda: f.read(1 << 20), b''):
            h.update(b)
    return h.hexdigest()


def semear(pasta: Path) -> dict:
    from huggingface_hub import HfApi, hf_hub_download
    pasta.mkdir(parents=True, exist_ok=True)
    rev = HfApi().model_info(REPO_HF).sha
    for n in ARQUIVOS:
        hf_hub_download(REPO_HF, n, revision=rev, local_dir=str(pasta))
    m = {'schema': 'coringa.e407.modelo_whisper.v1', 'repo': REPO_HF, 'revisao': rev, 'licenca': 'MIT',
         'arquivos': {n: sha(pasta / n) for n in ARQUIVOS}}
    (pasta / MANIFESTO).write_text(json.dumps(m, indent=1))
    return m


def publicar(pasta: Path):
    m = json.loads((pasta / MANIFESTO).read_text())
    nota = f"Modelo de medição de palavras (faster-whisper base, MIT), revisão {m['revisao']}. Insumo interno; não publicar."
    r = subprocess.run(['gh', 'release', 'view', TAG, '-R', COFRE], capture_output=True)
    if r.returncode:
        subprocess.run(['gh', 'release', 'create', TAG, '-R', COFRE, '--title', TAG, '--notes', nota], check=True)
    subprocess.run(['gh', 'release', 'upload', TAG, '-R', COFRE, '--clobber', str(pasta / MANIFESTO),
                    *[str(pasta / n) for n in ARQUIVOS]], check=True)


def conferir(pasta: Path) -> dict | None:
    p = pasta / MANIFESTO
    if not p.is_file():
        return None
    m = json.loads(p.read_text())
    if any(not (pasta / n).is_file() or sha(pasta / n) != h for n, h in m['arquivos'].items()):
        return None
    return m


def garantir(pasta: Path = LOCAL) -> tuple[Path, dict]:
    """Pasta local com o modelo fixado (baixado do cofre só se faltar ou não conferir)."""
    m = conferir(pasta)
    if m:
        return pasta, m
    pasta.mkdir(parents=True, exist_ok=True)
    subprocess.run(['gh', 'release', 'download', TAG, '-R', COFRE, '--clobber', '-D', str(pasta)], check=True)
    m = conferir(pasta)
    if not m:
        raise ValueError('E407-MODELO-WHISPER-SHA-DIVERGENTE')
    return pasta, m


if __name__ == '__main__':
    acao = sys.argv[1]
    if acao == 'semear':
        print(json.dumps(semear(Path(sys.argv[2]))))
    elif acao == 'publicar':
        publicar(Path(sys.argv[2]))
    elif acao == 'garantir':
        p, m = garantir()
        print(p, m['revisao'])
