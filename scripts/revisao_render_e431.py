"""Independent, advisory review of the exact rendered shot. Never grants approval."""
import hashlib
import json
from pathlib import Path


def screen(props,plan,samples,reviewer):
    from scripts.qa_pixels_finais_e405 import editorial_context,sample_times
    needs={n['id']:n for n in plan.get('necessidades_direcao',[])}
    rows=[]
    for shot in props['shots']:
        need=needs.get(shot['id']) or {}
        scene=editorial_context(props,plan,shot)['scene']
        speech=scene['measured_caption_text']
        row={'id':shot['id'],'class':'unverified'}
        rows.append(row)
        if not speech or not need.get('mostrar'):
            row['reason']='MISSING_SPEECH_OR_NEED'
            continue
        times=sample_times(shot)
        images=[samples[t] for t in times]
        row.update(times=times,sample_hashes=[hashlib.sha256(i).hexdigest() for i in images])
        source={'titulo':shot.get('source_title'),'descricao':shot.get('source_display')}
        verdict=reviewer.julgar(images,{**need,'render_sample_times':times},speech,source)
        row.update({'class':verdict['classe'],'reason':verdict['motivo']})
    return {'schema':'coringa.local.render.v1','publish':False,'coverage_credit':False,
            'status':'PENDING_INDEPENDENT_ART_REVIEW','scenes':rows,
            'flagged':[r['id'] for r in rows if r['class']!='direta']}


def local_review(root,folder,props,plan,samples):
    from scripts.e426_modelo_local import Local
    from scripts.media_contract_e418 import digest
    from src.v4.revisor_local_e426 import Revisor
    folder=Path(folder)
    manifest=json.loads(Path('benchmarks/e426/pesos.json').read_text())
    weights=[digest(folder/n) for n in ('model.gguf','mmproj.gguf')]
    if weights!=[manifest[n] for n in ('Qwen3VL-4B-Instruct-Q4_K_M.gguf','mmproj-Qwen3VL-4B-Instruct-Q8_0.gguf')]:
        raise ValueError('E431_UNVERIFIED_MODEL')
    key='/'.join(weights)
    cache=root/'revisao-local-cache.json'
    state=json.loads(cache.read_text()) if cache.exists() else {}
    with Local(folder,root/'local-e431.log') as model:
        reviewer=Revisor(model,modelo=key,cache=state)
        try:
            report=screen(props,plan,samples,reviewer)
        finally:
            tmp=cache.with_suffix('.partial')
            tmp.write_text(json.dumps(state,ensure_ascii=False))
            tmp.replace(cache)
    report.update(model=key,video_sha256=digest(root/'filme.mp4'),props_sha256=digest(root/'props.json'),
                  calls=reviewer.chamadas,cache_hits=reviewer.reusos)
    (root/'revisao-local-e431.json').write_text(json.dumps(report,ensure_ascii=False,indent=2))
    return report
