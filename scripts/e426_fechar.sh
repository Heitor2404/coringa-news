#!/usr/bin/env bash
# E426: junta as partes paralelas de UMA pauta, acrescenta animação revisada (se houver) e mede no planejador canônico.
# uso: e426_fechar.sh <pauta> <run_partes> <n_partes> <base|-> [tag_animacao]
set -euo pipefail
p=$1; run=$2; n=$3; base=$4; anim=${5:-}
mkdir -p partes stage_documental out
for i in $(seq 0 $((n-1))); do
  t="review-e426-r5-$p-$i-$run-1"; a=
  [ -s /tmp/rel.json ] || { for pg in 1 2 3; do gh api "repos/Heitor2404/coringa-cofre/releases?per_page=100&page=$pg" > /tmp/rel-$pg.json; jq -e 'length==100' /tmp/rel-$pg.json >/dev/null || break; done; jq -s add /tmp/rel-*.json > /tmp/rel.json; }
  a=$(jq -r --arg t "$t" '.[]|select(.tag_name==$t)|.assets[]|select(.name=="estagio.zip")|.id' /tmp/rel.json | head -1)
  [ -n "$a" ] || { echo "E426-PARTE-AUSENTE $t"; continue; }
  gh api -H 'Accept: application/octet-stream' "repos/Heitor2404/coringa-cofre/releases/assets/$a" > /tmp/p.zip; mkdir -p "partes/$i"; unzip -q -o /tmp/p.zip -d "partes/$i"; rm /tmp/p.zip
done
python -m scripts.e426_recuperar juntar "$p" "$base" "stage_documental/e426-$p-final" partes
if [ -n "$anim" ] && [ -d "$anim" ]; then cp -r "$anim"/complementos-autonomos "$anim"/complementos-e426.json "$anim"/animation-policy.json "stage_documental/e426-$p-final/" 2>/dev/null || true; fi
python -m scripts.e413_consolidar "stage_documental/e426-$p-final" "stage_documental/e426-$p-previa" --rede 2>&1 | tail -c 60000 > out/consolidar.txt || true
s=stage_documental/e426-$p-previa; for f in candidate.mp4 contact.jpg consolidado.json strict-gate.json editorial.json inspecao-tela.json props.json; do [ -f $s/$f ] && cp $s/$f out/; done
cp "stage_documental/e426-$p-final"/juncao-e426.json "stage_documental/e426-$p-final"/revisao.json out/ 2>/dev/null || true
