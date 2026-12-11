"""Run the existing editorial reviewer on actual pre-render stills.
The final decoded-film review is independent and remains mandatory.
"""
import json,sys,math
from pathlib import Path
from scripts.qa_pixels_finais_e405 import sample_times,assess,accounted_ask,sha

def schedule(props,fps=30):
    if fps!=30:raise ValueError('E408-FPS')
    rows=[]
    for s in props['shots']:
        first=round(s['start']*fps);last=round(s['end']*fps)-1
        if first>last:raise ValueError('E408-EMPTY-SCENE')
        for t in sample_times(s):
            rows.append({'shot':s['id'],'at':t,'frame':max(first,min(last,round(t*fps)))})
    return rows

def review(root,ask=accounted_ask):
    root=Path(root);props=root/'props.json';plan=root/'plano.json'
    p=json.loads(props.read_text());spec=json.loads(plan.read_text())
    if p.get('private_review_only') is not True or p.get('preview') is not True:raise ValueError('E408-SCOPE')
    expected=schedule(p);stored=json.loads((root/'e408-semantic-schedule.json').read_text())
    if expected!=stored:raise ValueError('E408-SCHEDULE-DIVERGENCE')
    index=json.loads((root/'e408-preview-index.json').read_text())
    by={(x['shot'],x['frame']):x['file'] for x in index}
    times={x['at']:(x['shot'],x['frame']) for x in expected}
    if len(times)!=len(expected):raise ValueError('E408-SAMPLE-DUPLICATE')
    def frame(_,t):
        k=times[t];name=by[k]
        if name!=f'e408-frames/{k[1]}.jpg':raise ValueError('E408-PATH')
        return (root/name).read_bytes()
    return {**assess(p,spec,None,ask,frame=frame),'schema':'coringa.preflight.editorial.e408.v1',
            'review_method':'ASSISTED_PRE_RENDER_STILLS','props_sha256':sha(props),'plan_sha256':sha(plan)}

def main():
    root=Path(sys.argv[1])
    if len(sys.argv)>2 and sys.argv[2]=='schedule':
        p=json.loads((root/'props.json').read_text())
        (root/'e408-semantic-schedule.json').write_text(json.dumps(schedule(p),indent=2))
        return
    try:r=review(root)
    except Exception as exc:r={'schema':'coringa.preflight.editorial.e408.v1','publish':False,'status':'FAIL','reason':type(exc).__name__,'scenes':[]}
    (root/'e408-preflight-editorial.json').write_text(json.dumps(r,ensure_ascii=False,indent=2))
    if r['status']!='PASS':
        gate=root/'integral.json';g=json.loads(gate.read_text());g.update(motivo='E408-PREFLIGHT-EDITORIAL-REPROVADO',pronto_para_render_privado=False)
        gate.write_text(json.dumps(g,ensure_ascii=False,indent=2))
        raise SystemExit(2)
if __name__=='__main__':main()
