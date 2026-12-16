#!/usr/bin/env bash
# E412: official pinned CPU runtime and publisher GGUF files. No API key.
set -euo pipefail
dir="${1:?model directory}"
mkdir -p "$dir"
cd "$dir"
fetch() {
  local url="$1" file="$2" digest="$3" max="$4"
  if [[ ! -f "$file" ]] || ! printf '%s  %s\n' "$digest" "$file" | sha256sum -c --status; then
    rm -f "$file" "$file.part"
    curl --fail --silent --show-error --location --proto '=https' --proto-redir '=https' --connect-timeout 20 --max-time 360 --max-filesize "$max" --retry 1 -o "$file.part" "$url"
    printf '%s  %s\n' "$digest" "$file.part" | sha256sum -c -
    mv "$file.part" "$file"
  fi
}
fetch https://github.com/ggml-org/llama.cpp/releases/download/b12015/llama-b12015-bin-ubuntu-x64.tar.gz llama.tar.gz 25458e07a9eca87791b2c856bf7d1c457dcfda038d6bf2fa2bbb07f11c988ee6 60000000
profile="${CORINGA_E412_LOCAL_PROFILE:-2B}"
case "$profile" in
  2B)
    base=https://huggingface.co/Qwen/Qwen3-VL-2B-Instruct-GGUF/resolve/d38d39f
    fetch "$base/Qwen3VL-2B-Instruct-Q4_K_M.gguf" model.gguf 089d75c52f4b7ffc56ba998ffc50aae89fcafc755f9e7208aacca281dca6c2ae 1300000000
    fetch "$base/mmproj-Qwen3VL-2B-Instruct-Q8_0.gguf" mmproj.gguf f9a68fabba69c3b81e153367b2c7521030b0fa8bb0de400c9599c8e6725f9c82 600000000
    ;;
  4B)
    base=https://huggingface.co/Qwen/Qwen3-VL-4B-Instruct-GGUF/resolve/1cd86afb9a95c410a6038ab3b40d8b578c892266
    fetch "$base/Qwen3VL-4B-Instruct-Q4_K_M.gguf" model.gguf 66358cb18bb6b3b1b6675aa412c7a88ef01d228f481184d13668e5201c730a0a 2600000000
    fetch "$base/mmproj-Qwen3VL-4B-Instruct-Q8_0.gguf" mmproj.gguf 30ba2c7dd3127a4561b6cba9d13d0f711c91bdb38742e2f56d73c8cb596bd06d 600000000
    ;;
  *) exit 2;;
esac
tar -xzf llama.tar.gz
test -x llama-b12015/llama-server
printf 'E412 LOCAL MODEL VERIFIED Qwen3-VL-%s Q4_K_M / vision Q8_0 / llama.cpp b12015\n' "$profile"
