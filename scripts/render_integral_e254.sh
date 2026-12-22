#!/usr/bin/env bash
# Render condicional + fiscalizações existentes do E254, extraído VERBATIM do workflow
# (3ª rodada E405) para ser executado como etapa da rota canônica pelo Orquestrador.
# Comportamento visual inalterado: mesmo compositor, mesmos fiscais, mesma autocorreção.
set -euo pipefail
root=stage_documental/e254
# Preserve the legacy review scale; E414 explicitly requests the full HD master.
case "${CORINGA_INTEGRAL_FULL_HD:-0}" in
  0) scale=0.5; export CORINGA_RENDER_EXPECTED_WIDTH=540 CORINGA_RENDER_EXPECTED_HEIGHT=960 ;;
  1) scale=1; export CORINGA_RENDER_EXPECTED_WIDTH=1080 CORINGA_RENDER_EXPECTED_HEIGHT=1920 ;;
  *) echo 'E414 invalid render scale' >&2; exit 1 ;;
esac
ready=$(jq -r 'if .publicar == false then (.pronto_para_render_privado == true) else error("relatorio privado invalido") end' "$root/integral.json")
if [[ "$ready" != true ]]; then echo "E254 sem filme: consultar integral.json"; exit 0; fi
jq -e '.ok == true' "$root/sincronia-medida.json" >/dev/null
jq -e '.documentary_contract_version == "coringa.aderencia.e405.v1"' "$root/props.json" >/dev/null
if [[ "${CORINGA_E414_DEFER_PIXEL_REVIEW:-0}" == 1 ]]; then
  jq -e '.private_review_only == true and .preview == true' "$root/props.json" >/dev/null
  export CORINGA_E415_PRIVATE_DIAGNOSTIC=1
fi
(cd motor4 && CORINGA_E408_PREFLIGHT=1 node scripts/qa_clean_compositor_e4022.mjs ../"$root" filme.mp4 "$scale")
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
  (cd motor4 && CORINGA_E408_PREFLIGHT=1 node scripts/qa_clean_compositor_e4022.mjs ../"$root" filme.mp4 "$scale")
fi
# E444: synchronize locally synthesized SFX to validated visual events after the
# final compositor attempt. This remuxes audio only, retaining the exact video.
# The original measured narration remains unchanged for E428 comparison.
python -m scripts.sound_design_e444 "$root"
# E418: reject missing/duplicated frames, invalid SAR and discontinuous PTS
# before audio or semantic processing. Both render sizes use the same contract.
python -m scripts.media_contract_e418 verify "$root/filme.mp4" "$root/props.json" "$root/media-contract.json" --width "$CORINGA_RENDER_EXPECTED_WIDTH" --height "$CORINGA_RENDER_EXPECTED_HEIGHT" --audio require --allow-unspecified-sar
python -m scripts.audio_integral_e405 "$root/filme.mp4" "$root/audio-final.json"
ffprobe -v error -show_streams -show_format -of json "$root/filme.mp4" > "$root/probe.json"
python - <<'PY'
import json,hashlib,os
from pathlib import Path
root=Path('stage_documental/e254')
p=json.loads((root/'props.json').read_text());q=json.loads((root/'probe.json').read_text())
assert p['private_review_only'] and p['preview'] and p['duracao']>=60
assert any(s['codec_type']=='audio' for s in q['streams'])
v=next(s for s in q['streams'] if s['codec_type']=='video')
expected=(int(os.environ['CORINGA_RENDER_EXPECTED_WIDTH']),int(os.environ['CORINGA_RENDER_EXPECTED_HEIGHT']))
assert (v['width'],v['height'])==expected and abs(float(q['format']['duration'])-p['duracao'])<.15
assert v.get('avg_frame_rate') in ('30/1','30') if expected==(1080,1920) else True
(root/'qa.json').write_text(json.dumps({'duration':p['duracao'],'width':v['width'],'height':v['height'],'shots':len(p['shots']),'types':sorted(set(s['type'] for s in p['shots'])),'sha256':hashlib.sha256((root/'filme.mp4').read_bytes()).hexdigest(),'video_sha256':hashlib.sha256((root/'filme.mp4').read_bytes()).hexdigest(),'props_sha256':hashlib.sha256((root/'props.json').read_bytes()).hexdigest(),'publish':False,'visual_approval':'PENDING','voice_approval':'PENDING'},indent=2))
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
sound=json.loads((root/'sound-design-e444.json').read_text())
if sound['video_sha256']!=qa['video_sha256'] or sound['props_sha256']!=qa['props_sha256']:
    raise ValueError('E444_SOUND_FINAL_RECEIPT_BINDING')
qa.update(sound_design_status=sound['status'],sound_design_sha256=hashlib.sha256((root/'sound-design-e444.json').read_bytes()).hexdigest())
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

# E414: inspect the actual full-size rendered MP4, not the pre-render manifest.
# An aesthetic diagnostic cannot replace the factual/technical gates above.
if [[ "${CORINGA_INTEGRAL_FULL_HD:-0}" == 1 ]]; then
  python -m scripts.e414_inspetor_tela "$root/filme.mp4" "$root/props.json" "$root/qa-tela-e414.json"
  python - <<'PY'
import hashlib,json
from pathlib import Path
root=Path('stage_documental/e254');path=root/'qa-tela-e414.json';qpath=root/'qa.json'
s=json.loads(path.read_text());q=json.loads(qpath.read_text())
s.update(video_sha256=q['video_sha256'],props_sha256=q['props_sha256'])
path.write_text(json.dumps(s,ensure_ascii=False,indent=2))
q.update(screen_status='PASS' if s['aprovada'] else 'FAIL',screen_sha256=hashlib.sha256(path.read_bytes()).hexdigest())
from scripts.sincronia_final_e428 import inspect
try:
    if not s['aprovada']:
        raise ValueError('E428_SCREEN_FAILED')
    receipt=inspect(root)
    if receipt['video_sha256']!=q['video_sha256']:
        raise ValueError('E428_CHANGED_VIDEO')
except Exception as exc:
    gate=json.loads((root/'integral.json').read_text())
    gate.update(pronto_para_render_privado=False,motivo=str(exc)[:180] if isinstance(exc,ValueError) else 'E428_SYNC_ERROR')
    (root/'integral.json').write_text(json.dumps(gate,indent=2))
    q.update(final_sync_status='BLOCKED')
    raise
else:
    proof=root/'sincronia-final-e428.json'
    proof.write_text(json.dumps(receipt,indent=2))
    q.update(final_sync_status='PASS',final_sync_sha256=hashlib.sha256(proof.read_bytes()).hexdigest())
finally:
    qpath.write_text(json.dumps(q,indent=2))
PY
fi

# Never mark a render approved when semantic review is unavailable. This mode
# is only for a private technical candidate, with no new vision consumption.
if [[ "${CORINGA_E414_DEFER_PIXEL_REVIEW:-0}" == 1 && -z "${CORINGA_E426_LOCAL_DIR:-}" ]]; then
  python - <<'PY'
import hashlib,json
from pathlib import Path
root=Path('stage_documental/e254')
p=json.loads((root/'props.json').read_text());q=json.loads((root/'qa.json').read_text())
assert p.get('private_review_only') is True and p.get('preview') is True and q.get('publish') is False
report={'status':'PENDING_AUTHORIZED_SEMANTIC_REVIEW','publish':False,'video_sha256':q['video_sha256'],'props_sha256':q['props_sha256'],'human_approval':'PENDING'}
path=root/'qa-pixels-finais.json';path.write_text(json.dumps(report,indent=2))
q.update(pixel_review_status='PENDING',pixel_review_sha256=hashlib.sha256(path.read_bytes()).hexdigest())
(root/'qa.json').write_text(json.dumps(q,indent=2))
PY
else
  python -m scripts.qa_pixels_finais_e405 "$root"
fi
