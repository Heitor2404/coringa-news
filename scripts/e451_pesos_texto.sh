#!/usr/bin/env bash
# E451: redator local. Peso do publicador, conferido pelo sha256 publicado e depois fixado em benchmarks/e451/pesos.json. Sem chave.
set -euo pipefail
d="$1"; mkdir -p "$d"; cd "$d"
repo=unsloth/Qwen3.6-35B-A3B-GGUF; arq=Qwen3.6-35B-A3B-UD-Q2_K_XL.gguf; fix="$GITHUB_WORKSPACE/benchmarks/e451/pesos.json"
sha=$(jq -r --arg k "$arq" '.[$k] // empty' "$fix" 2>/dev/null || true)
[[ -n "$sha" ]] || { curl -fsSL "https://huggingface.co/api/models/$repo?blobs=true" > /tmp/hf.json; jq -r '.siblings[]|select(.rfilename|test("gguf$"))|"\(.rfilename) \(.size)"' /tmp/hf.json | head -40; sha=$(jq -r --arg k "$arq" '.siblings[]|select(.rfilename==$k)|.lfs.sha256' /tmp/hf.json); echo "E451_PESO_PUBLICADO $arq $sha"; }
[[ "$sha" =~ ^[0-9a-f]{64}$ ]]
[[ -f texto.gguf ]] && echo "$sha  texto.gguf" | sha256sum -c --status && exit 0
curl -fsSL --proto '=https' --retry 3 --max-time 1500 -o texto.gguf "https://huggingface.co/$repo/resolve/main/$arq"
echo "$sha  texto.gguf" | sha256sum -c -
df -h . | tail -1; free -g | head -2
