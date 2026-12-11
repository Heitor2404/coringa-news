#!/usr/bin/env bash
# Render condicional + fiscalizações existentes do E254, extraído VERBATIM do workflow
# (3ª rodada E405) para ser executado como etapa da rota canônica pelo Orquestrador.
# Comportamento visual inalterado: mesmo compositor, mesmos fiscais, mesma autocorreção.
set -euo pipefail
root=stage_documental/e254
ready=$(jq -r 'if .publicar == false then (.pronto_para_render_privado == true) else error("relatorio privado invalido") end' "$root/integral.json")
if [[ "$ready" != true ]]; then echo "E254 sem filme: consultar integral.json"; exit 0; fi
jq -e '.ok == true' "$root/sincronia-medida.json" >/dev/null
jq -e '.documentary_contract_version == "coringa.aderencia.e405.v1"' "$root/props.json" >/dev/null
(cd motor4 && CORINGA_E408_PREFLIGHT=1 node scripts/qa_clean_compositor_e4022.mjs ../"$root" filme.mp4 0.5)
python - <<'PY'
import json
from pathlib import Path
from src.v4.formatos.aderencia_motor_e405 import fiscalizar_cenas
from src.v4.formatos.autocorrecao import restaurar_motion_documental
root=Path('stage_documental/e254')
names=('props.json','identidade-documental.json','text-probe.json','detail-probe.json','chart-probe.json','chart-context-probe.json')
read=lambda n:json.loads((root/n).read_text())
write=lambda n,x:(root/n).write_text(json.dumps(x,ensure_ascii=False,indent=2))
current=[read(n) for n in names]
fiscal=fiscalizar_cenas(*current)
write('aderencia-primeira-tentativa.json',fiscal)
if fiscal['status']=='FAIL' and (root/'motion-original-props.json').is_file() and (root/'motion-original-identity.json').is_file():
    candidate,identity,receipt=restaurar_motion_documental(*current[:2],read('motion-original-props.json'),read('motion-original-identity.json'),fiscal)
    write('autocorrecao-documental.json',receipt)
    if candidate is not None:
        write('props-tentativa-reprovada.json',current[0])
        write('identidade-tentativa-reprovada.json',current[1])
        write('props.json',candidate)
        write('identidade-documental.json',identity)
PY
if [[ -f "$root/autocorrecao-documental.json" ]] && jq -e '.attempts == 1' "$root/autocorrecao-documental.json" >/dev/null; then
  rm -f "$root/filme.mp4"
  (cd motor4 && CORINGA_E408_PREFLIGHT=1 node scripts/qa_clean_compositor_e4022.mjs ../"$root" filme.mp4 0.5)
fi
python -m scripts.audio_integral_e405 "$root/filme.mp4" "$root/audio-final.json"
ffprobe -v error -show_streams -show_format -of json "$root/filme.mp4" > "$root/probe.json"
python - <<'PY'
import json,hashlib
from pathlib import Path
root=Path('stage_documental/e254')
p=json.loads((root/'props.json').read_text());q=json.loads((root/'probe.json').read_text())
assert p['private_review_only'] and p['preview'] and p['duracao']>=60
assert any(s['codec_type']=='audio' for s in q['streams'])
v=next(s for s in q['streams'] if s['codec_type']=='video')
assert (v['width'],v['height'])==(540,960) and abs(float(q['format']['duration'])-p['duracao'])<.15
(root/'qa.json').write_text(json.dumps({'duration':p['duracao'],'shots':len(p['shots']),'types':sorted(set(s['type'] for s in p['shots'])),'sha256':hashlib.sha256((root/'filme.mp4').read_bytes()).hexdigest(),'video_sha256':hashlib.sha256((root/'filme.mp4').read_bytes()).hexdigest(),'props_sha256':hashlib.sha256((root/'props.json').read_bytes()).hexdigest(),'publish':False,'visual_approval':'PENDING','voice_approval':'PENDING'},indent=2))
PY
python - <<'PY'
import json
from pathlib import Path
from src.v4.formatos.aderencia_motor_e405 import fiscalizar_cenas
root=Path('stage_documental/e254')
q=fiscalizar_cenas(*[json.loads((root/n).read_text()) for n in ('props.json','identidade-documental.json','text-probe.json','detail-probe.json','chart-probe.json','chart-context-probe.json')])
(root/'aderencia-cenas.json').write_text(json.dumps(q,ensure_ascii=False,indent=2))
import hashlib
qa=json.loads((root/'qa.json').read_text())
audio=json.loads((root/'audio-final.json').read_text())
qa.update(audio_status='MEASURED_PASS' if audio['ok'] else 'FAIL',audio_report_sha256=hashlib.sha256((root/'audio-final.json').read_bytes()).hexdigest())
qa.update(adherence_status=q['status'],adherence_sha256=hashlib.sha256((root/'aderencia-cenas.json').read_bytes()).hexdigest())
(root/'qa.json').write_text(json.dumps(qa,indent=2))
print('E405 layout status:',q['status'],'private only, no editorial approval')
if q['status']=='FAIL' or not audio['ok']:
    gate=json.loads((root/'integral.json').read_text())
    gate.update(motivo='E405-FISCAL-OU-AUDIO-REPROVADO',pronto_para_render_privado=False)
    (root/'integral.json').write_text(json.dumps(gate,indent=2))
    raise SystemExit('E405: filme reprovado, entrega bloqueada')
PY
ffmpeg -v error -y -i "$root/filme.mp4" -vf "fps=1/4,scale=216:384,tile=5x5" -frames:v 1 "$root/contato.jpg"
# P19: every decoded frame checked locally (black, frozen, duration, cuts) before AI sampling.
python -m scripts.qa_deterministico_e405 "$root"
python -m scripts.qa_pixels_finais_e405 "$root"
## The canonical CLI emits verificado=true only after successful persistence.
