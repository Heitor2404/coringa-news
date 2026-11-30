"""Scientific complement selection for private review. Never promote CI to visual approval."""
import json,re
from pathlib import Path
REGISTRY=Path(__file__).resolve().parents[3]/'benchmarks/e401/reviewed_capabilities.json'
FAMILIES={'anatomy','organic','molecular','physics','mathematics','animal','astronomy'}
def load_registry():
    r=json.loads(REGISTRY.read_text())
    if r.get('schema')!='coringa.scientific.review.v1' or r.get('publish') is not False:raise ValueError('SCIENCE_REGISTRY')
    if len({e['id'] for e in r['entries']})!=len(r['entries']):raise ValueError('SCIENCE_DUPLICATE')
    return r['entries']
def route(need,review,proofs):
    # The caller E217 has already validated need, fact scope and the real-media review.
    # Reviewed scope is structured by curator, never inferred from an LLM's terms or asset name.
    s=review.get('escopo_cientifico')
    base={'publish':False,'pronto_para_render':False,'aprovacao_visual':'PENDENTE','rejeitados':[]}
    if not isinstance(s,dict) or s.get('family') not in FAMILIES or s.get('origin')!='CURADORIA_HUMANA' or not all(isinstance(s.get(k),str) and re.fullmatch('[a-z0-9_]+',s[k]) for k in ('subject','capability','representation')):
        return {**base,'decisao':'REVISAR_ESCOPO_CIENTIFICO'}
    if s.get('acao')!=need['mostrar'] or s.get('fatos')!=need['fatos']:return {**base,'decisao':'REVISAR_ESCOPO_CIENTIFICO'}
    matched=[]
    for e in load_registry():
        if e['family']!=s['family']:continue
        if s['subject'] not in e['subjects'] or s['capability'] not in e['capabilities'] or s['representation']!=e['representation']:
            base['rejeitados'].append({'id':e['id'],'reason':'SCOPE_OR_REPRESENTATION'});continue
        if e['status']=='REJECTED_VISUAL':
            base['rejeitados'].append({'id':e['id'],'reason':'REJECTED_VISUAL','detail':e['reason']});continue
        # A receipt cannot be fabricated by a director: caller must supply trusted, archived QA.
        p=proofs.get(e['id'],{});q=p.get('qa',{});d=p.get('delivery',{});items=d.get('items',[])
        ok=(p.get('run')==e['run'] and q.get('publish') is False and q.get('technical_gate') is True and q.get('errors')==[] and q.get('sha256')==e['sha'] and q.get('frames')==240 and d.get('publish') is False and d.get('complete') is True and len(items)==1 and items[0].get('original_sha256')==e['sha'] and items[0].get('telegram_type')=='video')
        if not ok:
            base['rejeitados'].append({'id':e['id'],'reason':'PROOF_MISSING_OR_INVALID'});continue
        if e['status']!='REVIEW_REQUIRED':
            base['rejeitados'].append({'id':e['id'],'reason':'UNSUPPORTED_REVIEW_STATUS'});continue
        matched.append({'id':e['id'],'run':e['run'],'sha256':e['sha'],'reason':e['reason'],'representation':e['representation']})
    if matched:return {**base,'decisao':'REVISAR_CANDIDATO_CIENTIFICO_PRIVADO','candidatos':matched}
    return {**base,'decisao':'REPLANEJAR_MIDIA_REAL_OU_DECLARAR_LACUNA','pesquisa_alternativa':{'family':s['family'],'subject':s['subject'],'capability':s['capability'],'representation':s['representation'],'evitar_ativos_reprovados':True}}
