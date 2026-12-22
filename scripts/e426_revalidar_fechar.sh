#!/usr/bin/env bash
# E426: estágio final já juntado (cofre) → toda prova herdada julgada de novo pelo revisor local → prévia canônica.
# uso: e426_revalidar_fechar.sh <pauta> <pasta_restaurada>
set -euo pipefail
p=$1; e=stage_documental/e426-$p-final
mkdir -p stage_documental out; rm -rf "$e"; mv "$2" "$e"
python -m scripts.e426_recuperar revalidar "$p" "$e"
python -m scripts.e413_consolidar "$e" "stage_documental/e426-$p-previa" --rede 2>&1 | tail -c 60000 > out/consolidar.txt || true
s=stage_documental/e426-$p-previa; for f in candidate.mp4 contact.jpg consolidado.json strict-gate.json editorial.json inspecao-tela.json props.json; do [ -f $s/$f ] && cp $s/$f out/; done
cp "$e"/revisao.json out/ 2>/dev/null || true
