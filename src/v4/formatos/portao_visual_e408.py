"""Private E408 preview gate. Negative evidence only: no semantic/rights approval."""
from __future__ import annotations
import json,math,sys
from pathlib import Path

MIN_MEDIA=.45
def area_fraction(rect):
    if not isinstance(rect,(list,tuple)) or len(rect)!=4 or any(type(v) not in (int,float) or not math.isfinite(v) for v in rect):
        return None
    x,y,r,b=rect
    if not (0<=x<r<=1080.001 and 0<=y<b<=1920.001):return None
    return (r-x)*(b-y)/(1080*1920)

def avaliar(props, identity, probes, samples, *, require_frame_binding=False):
    routes={r['id']:r for r in identity.get('routes',[])}
    rows=[]
    for shot in props.get('shots',[]):
        sid=shot['id'];route=routes.get(sid,{});q=[p for p in probes if p.get('shot')==sid]
        frames=[p for p in samples if p.get('shot')==sid]
        failures=[]
        if not frames or not q:failures.append('PREVIA_OU_MEDICAO_AUSENTE')
        if require_frame_binding:
            for sample in frames:
                frame=sample.get('frame')
                bound=[p for p in q if p.get('frame')==frame] if type(frame) is int else []
                if not bound:
                    failures.append('QUADRO_SEM_MEDICAO_VINCULADA');continue
                at=frame/30
                active=[c for c in props.get('documentary_captions',[]) if c['start']<=at<c['end']]
                subs=[p for p in bound if p.get('role')=='subtitle']
                if active and not subs:
                    failures.append('QUADRO_SEM_LEGENDA_MEDIDA')
                if len(active)>1 or any(p.get('subtitleNodes',1)!=1 for p in subs):
                    failures.append('LEGENDA_DUPLICADA')
                # Browser re-renders can repeat the exact same receipt; distinct
                # geometry/text in one frame is not a harmless repeat.
                unique={json.dumps([p.get('rect'),p.get('text')],sort_keys=True) for p in subs}
                if len(unique)>1:
                    failures.append('LEGENDA_DUPLICADA')
                if subs and not active:
                    failures.append('LEGENDA_FORA_DA_FALA')
        if route.get('type')!=shot.get('type') or not route.get('route'):
            failures.append('VINCULO_IDENTIDADE_AUSENTE')
        has_caption=any(c.get('start',0)<shot.get('end',0) and c.get('end',0)>shot.get('start',0) for c in props.get('documentary_captions',[]))
        if has_caption and not any(p.get('role')=='subtitle' for p in q):
            failures.append('LEGENDA_SEM_MEDICAO')
        if any(p.get('fits') is not True or p.get('evidenceCollision') is True or p.get('taiwanTrialBlocked') for p in q):
            failures.append('TEXTO_ROI_OU_IDENTIDADE')
        if route.get('route')=='TAIWAN_MEDIA':
            areas=[area_fraction(p.get('media')) for p in q]
            if not areas or any(a is None or a<MIN_MEDIA for a in areas):
                failures.append('AREA_DE_EVIDENCIA_INSUFICIENTE')
            if any(p.get('unknownEvidenceOverlay') is True for p in q):
                failures.append('ROI_DESCONHECIDA_SOB_TEXTO')
        else:areas=[]
        if any(p.get('near_black_fraction',0)>=.995 for p in frames):
            failures.append('QUADRO_PRETO')
        rows.append({'id':sid,'route':route.get('route'),'min_area':min((a for a in areas if a is not None),default=None),'failures':list(dict.fromkeys(failures))})
    # E409: failures become a bounded replan request, not a permission to stretch,
    # blur, duplicate, or crop an unobserved region. A dark scene with full
    # evidence is not an underfilled frame.
    repairs=[]
    by_id={s['id']:s for s in props.get('shots',[])}
    for row in rows:
        reasons=row['failures']
        if 'AREA_DE_EVIDENCIA_INSUFICIENTE' in reasons:
            shot=by_id[row['id']]
            repairs.append({'shot':row['id'],'type':shot.get('type'),'asset':shot.get('asset'),
                            'reason':'AREA_DE_EVIDENCIA_INSUFICIENTE','area':row['min_area'],
                            'alternatives':['RECORTE_COM_ROI_VERIFICADA','SUBSTITUIR_POR_MIDIA_PERTINENTE','EXPLICACAO_VINCULADA_A_FATO_VERIFICADO'],
                            'reuse_first':True,'no_unverified_crop':True,'publish':False})
        elif any(x in reasons for x in ('TEXTO_ROI_OU_IDENTIDADE','ROI_DESCONHECIDA_SOB_TEXTO')):
            repairs.append({'shot':row['id'],'reason':'TEXTO_OU_GEOMETRIA','alternatives':['REPOSICIONAR_TEXTO_SEM_COBRIR_EVIDENCIA','SUBSTITUIR_MIDIA_SE_NAO_COUBER'],'reuse_first':True,'publish':False})
    return {'schema':'coringa.visual_preflight.e408.v1','publish':False,'ok':bool(rows) and all(not r['failures'] for r in rows),
            'repair_requests':repairs,
            'scenes':rows,'semantic_approval':False,'visual_approval':'PENDING','min_media_fraction':MIN_MEDIA}

def main():
    from PIL import Image
    import numpy as np
    root=Path(sys.argv[1])
    load=lambda n:json.loads((root/n).read_text())
    samples=load('e408-preview-index.json')
    for sample in samples:
        p=root/sample['file']
        with Image.open(p) as im:
            a=np.asarray(im.convert('RGB'))
        sample['near_black_fraction']=float((a.max(axis=2)<=18).mean())
    report=avaliar(load('props.json'),load('identidade-documental.json'),load('text-probe.json'),samples,require_frame_binding=True)
    (root/'e408-preflight-visual.json').write_text(json.dumps(report,indent=2,ensure_ascii=False))
    (root/'e409-visual-repair.json').write_text(json.dumps({'publish':False,'requests':report['repair_requests']},indent=2,ensure_ascii=False))
    if not report['ok']:
        gate=load('integral.json')
        gate.update(motivo='E408-PREFLIGHT-VISUAL-REPROVADO',pronto_para_render_privado=False)
        (root/'integral.json').write_text(json.dumps(gate,indent=2,ensure_ascii=False))
        raise SystemExit(2)
if __name__=='__main__':main()
