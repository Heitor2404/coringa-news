#!/usr/bin/env bash
# E426: pesos oficiais do publicador, conferidos pelo sha256 fixado. Sem chave.
set -euo pipefail
d="$1"; m="$2"; mkdir -p "$d"; cd "$d"
pega(){ [[ -f "$2" ]] && echo "$3  $2" | sha256sum -c --status && return; curl -fsSL --proto '=https' --retry 2 --max-time 900 -o "$2" "$1"; echo "$3  $2" | sha256sum -c -; }
pega https://github.com/ggml-org/llama.cpp/releases/download/b12015/llama-b12015-bin-ubuntu-x64.tar.gz llama.tar.gz 25458e07a9eca87791b2c856bf7d1c457dcfda038d6bf2fa2bbb07f11c988ee6
repo="Qwen/Qwen3-VL-$m-Instruct-GGUF"
fix="$GITHUB_WORKSPACE/benchmarks/e426/pesos.json"
for par in "Qwen3VL-$m-Instruct-Q4_K_M.gguf model.gguf" "mmproj-Qwen3VL-$m-Instruct-Q8_0.gguf mmproj.gguf"; do
  set -- $par
  sha=$(jq -r --arg k "$1" '.[$k] // empty' "$fix")
  # primeira vez: o sha publicado pelo dono do repositorio; depois fica fixado no arquivo
  [[ -n "$sha" ]] || { sha=$(curl -fsSL "https://huggingface.co/api/models/$repo?blobs=true" | jq -r --arg k "$1" '.siblings[]|select(.rfilename==$k)|.lfs.sha256'); echo "E426_PESO_PUBLICADO $1 $sha"; }
  [[ "$sha" =~ ^[0-9a-f]{64}$ ]]
  pega "https://huggingface.co/$repo/resolve/main/$1" "$2" "$sha"
done
tar -xzf llama.tar.gz; test -x llama-b12015/llama-server
