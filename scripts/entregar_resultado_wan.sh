#!/usr/bin/env bash
# Entrega cifrada num ramo órfão próprio (mesmo padrão de formatos-resultado).
# uso: entregar_resultado_wan.sh <pasta> <rotulo>
set -euo pipefail
src=$(realpath "$1"); label=$2; root=$(git rev-parse --show-toplevel)
branch="claude-e412-wan-resultado-$label"; tmp=$(mktemp -d); export GNUPGHOME=$tmp/gpg; mkdir -m700 "$GNUPGHOME"
# chave de quem vai ler: a sessão que opera define CHAVE_ENTREGA (padrão: a da sessão Claude E412)
key="$root/${CHAVE_ENTREGA:-.github/piloto/chave_publica_wan.asc}"
# E415: filme integral passa do limite do ramo. Entrega uma cópia 1080x1920 mais leve e declara isso;
# os portões já mediram o master, que não é substituído nem regravado.
if (( $(du -sb "$src" | cut -f1) > 40000000 )); then
  while IFS= read -r -d '' v; do
    (( $(stat -c%s "$v") > 20000000 )) || continue
    ffmpeg -v error -y -i "$v" -c:v libx264 -preset medium -crf 23 -maxrate 3800k -bufsize 7600k -pix_fmt yuv420p -c:a copy -movflags +faststart "$tmp/copia.mp4"
    echo "$(basename "$v") master sha256 $(sha256sum "$v" | cut -d' ' -f1) bytes $(stat -c%s "$v"); entregue copia de revisao crf23" >> "$src/COPIA_DE_REVISAO.txt"
    mv "$tmp/copia.mp4" "$v"
  done < <(find "$src" -name '*.mp4' -print0)
fi
mkdir "$tmp/o"
tar -C "$src" -czf - . | gpg --batch --quiet --trust-model always --recipient-file "$key" -o "$tmp/o/resultado.tar.gz.gpg" -e
size=$(stat -c%s "$tmp/o/resultado.tar.gz.gpg"); (( size < 45000000 )) || { echo "resultado grande demais: $size"; exit 1; }
echo "run ${GITHUB_RUN_ID:-local}" > "$tmp/o/LEIA.txt"
cd "$tmp/o"; git init -q -b "$branch"; git add .
git -c user.name=coringa-bot -c user.email=209106763+Heitor2404@users.noreply.github.com commit -qm "resultado cifrado $label"
git -c "http.https://github.com/.extraheader=AUTHORIZATION: basic $(printf 'x-access-token:%s' "$GH_TOKEN" | base64 -w0)" \
  push -q -f "https://github.com/$GITHUB_REPOSITORY" "HEAD:refs/heads/$branch"
