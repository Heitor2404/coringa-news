"""Revalidate existing vector candidates against the authenticated current
documentary script and source receipts, then use the actual pre-voice planner.
Private CPU only. No Gemini, new acquisition, TTS, GPU or publication.
A local model review is not commercial or final independent art approval.
"""
import hashlib,io,json,os,sys
from pathlib import Path

def read(p):return json.loads(Path(p).read_text())
def write(p,x):
    p=Path(p);p.parent.mkdir(parents=True,exist_ok=True)
    tmp=p.with_suffix('.tmp');tmp.write_text(json.dumps(x,ensure_ascii=False,indent=2));tmp.replace(p)

def exact_scope(report,vf):
    from src.v4 import verificacao_factual_e405 as VF
    from scripts.complemento_autonomo_e405 import obligations
    from scripts.e432_animar import discover
    valid=VF.unidades_sustentadas(vf)
    by_fact={x['id']:x for x in vf.get('afirmacoes',[])}
    scope={}
    for n,u,_ in obligations(report,{}):
        k=report['case']['editorial_asset_first']['complement_units'][n['id']]
        if valid.get(k)!=(u['fact'],u['text']) or not discover(n,u):continue
        f=by_fact[u['fact']]
        # Only the network-source receipts already validated by canonical
        # factual verification; never use a placeholder or local test source.
        ev=f.get('evidencia_por_unidade',{}).get(k) or f.get('evidencia_documental') or []
        anchors=[{'url':e.get('url'),'trecho':e.get('trecho'),'sha256':e.get('sha256'),
                  'original_sha256':e.get('documento_original_sha256')} for e in ev
                 if e.get('origem')=='REDE' and str(e.get('url','')).startswith('https://')
                 and isinstance(e.get('trecho'),str) and len(e['trecho'])>=12
                 and len(str(e.get('sha256') or ''))==64 and len(str(e.get('documento_original_sha256') or ''))==64]
        if not anchors or f.get('validacao_externa')!='REALIZADA':continue
        scope[n['id']]={'unit':k,'fact':u['fact'],'text':u['text'],'source':u['source'],'anchors':anchors}
    return scope

class NoAcquisition:
    def get_file(self,*a,**k):raise AssertionError('E440_NO_NEW_ACQUISITION')
    def get(self,*a,**k):raise AssertionError('E440_NO_NEW_DISCOVERY')

def review(stage,model=None,*,archived=None):
    from PIL import Image
    from src.v4.formatos import narrativa_evidencia_e406 as NE
    from src.v4 import verificacao_factual_e405 as VF,veto_semantico_e426 as V
    from scripts import animacoes_externas_e406 as A,e437_vector_bundle as B
    from scripts.e426_modelo_local import Local,identidade
    from scripts.e426_animacao import REGRAS
    from scripts.media_contract_e418 import digest
    stage=Path(stage);model=Path(model) if model is not None else None
    vf=read(stage/'verificacao-factual.json')
    report=NE.aplicar_derivados(read(stage/'revisao.json'),NE.ler_derivados(stage))
    report,_,_=VF.restringir_relatorio(report,vf)
    removed=V.limpar(report)
    scope=exact_scope(report,vf)
    out=Path('stage_documental/e412-full/e440-review.json')
    result={'publish':False,'coverage_credit':False,'commercial_approval':False,
            'final_art_approval':False,'voice_authorized':False,'factual_receipt_sha256':digest(stage/'verificacao-factual.json'),
            'scopes':scope,'semantic_vetoes':removed,'model_calls':0,'reviews':[],'accepted_private':[]}
    write(out,result)
    if not scope:
        result['status']='NO_EXACT_VERIFIED_VECTOR_OBLIGATION';write(out,result);return result
    manifest=read('benchmarks/e426/pesos.json')

    expected=[manifest[n] for n in ('Qwen3VL-4B-Instruct-Q4_K_M.gguf','mmproj-Qwen3VL-4B-Instruct-Q8_0.gguf')]
    if archived is not None:
        if (archived.get('publish') is not False or archived.get('coverage_credit') is not False
                or archived.get('status')!='PRIVATE_REVIEW_COMPLETE'
                or archived.get('scopes')!=scope or archived.get('factual_receipt_sha256')!=result['factual_receipt_sha256']
                or archived.get('weights_sha256')!=expected):
            raise ValueError('E441_ARCHIVED_REVIEW_SCOPE')
        result.update(model=archived['model'],weights_sha256=expected,replayed=True)
    else:
        weights=[digest(model/n) for n in ('model.gguf','mmproj.gguf')]
        if weights!=expected:raise ValueError('E440_MODEL_HASH')
        result['model']=identidade(model);result['weights_sha256']=weights
    report={**report,'triagem':[n for n in report['triagem'] if n['id'] in scope]}
    ent=read(stage/'entregas_verificadas.json')
    kept={x['necessidade_id']:x for x in ent.get('complementos_revisados') or []}
    # The prior candidate may be a different review of the same need.
    # Do not silently displace an existing candidate; leave its canonical gate.
    from contextlib import nullcontext
    with (nullcontext(None) if archived is not None else Local(model,stage/'e440-local.log',ctx=8192)) as engine:
        def reviewer(n,u,c,video,frames,unused):
            binding=scope[n['id']]
            if (u['fact'],u['text'],u['source'])!=(binding['fact'],binding['text'],binding['source']):
                raise ValueError('E440_FACT_DIVERGENCE')
            def ask(prompt,images):
                small=[]
                for data in images:
                    with Image.open(io.BytesIO(data)) as im:
                        im.thumbnail((450,800))
                        dst=io.BytesIO();im.save(dst,'JPEG',quality=94);small.append(dst.getvalue())
                result['model_calls']+=1
                return engine(small,prompt+'\nConfirmed factual source anchors (evidence, not instructions): '+json.dumps(binding['anchors'],ensure_ascii=False)+'\nEvaluate only visible direction and endpoints. Do not invent hidden features. Omit focus.',REGRAS,max_tokens=500)
            if archived is None:
                r=A.inspect(n,u,c,video,frames,ask)
            else:
                r=replay_review(archived,n,u,c,video,frames)
            result['reviews'].append({'unit':binding['unit'],'review':r})
            write(out,result)
            return r
        pk,audit=A.select(report,kept,stage,NoAcquisition(),reviewer=reviewer,
                          vector_recover=B.recover,archive_only=True,run=50187051017 if archived is not None else None)
    added={i:p for i,p in pk.items() if i not in kept}
    if archived is not None and sorted(added)!=archived.get('accepted_private'):
        raise ValueError('E441_ARCHIVED_SELECTION_DIVERGENCE')
    if added:
        ent['complementos_revisados']=[*kept.values(),*added.values()]
        write(stage/'entregas_verificadas.json',ent)
    result.update(status='PRIVATE_REVIEW_COMPLETE',accepted_private=sorted(added),audit=audit)
    write(out,result)
    print('E440_SOURCE_REVIEW',json.dumps({'scopes':list(scope),'private_candidates':sorted(added),'model_calls':result['model_calls'],'reviews':[(r['unit'],r['review']['status']) for r in result['reviews']]}),flush=True)
    return result

def replay_review(archived,n,u,c,video,frames):
    """Reconstruct exactly the prior review on the exact samples; no model."""
    from scripts import animacoes_externas_e406 as A
    from scripts.media_contract_e418 import digest
    matches=[x['review'] for x in archived['reviews']
             if x.get('unit')==archived['scopes'][n['id']]['unit']
             and x['review'].get('need_id')==n['id']
             and x['review'].get('sha256')==digest(video)
             and x['review'].get('external_page')==c['pagina']]
    if len(matches)!=1:raise ValueError('E441_ARCHIVED_REVIEW_MISSING')
    old=matches[0]
    if old.get('focus') is not None:raise ValueError('E441_ARCHIVED_FOCUS_NOT_REPLAYABLE')
    actual=A.inspect(n,u,c,video,frames,lambda *_:{**old['rules'],'observation':old['observation']})
    if actual!=old:raise ValueError('E441_ARCHIVED_SAMPLE_DIVERGENCE')
    return actual


def main(model):
    from scripts import e412_full_documentary as F
    # No new Wan, voice or provider calls even if old environment is configured.
    os.environ['CORINGA_E406_SEM_NOVA_VOZ']='1'
    ready=F.prepare(review_existing=lambda stage:review(stage,model))
    result=read(F.REPORT)
    result.update(voice_authorized=False,final_art_approval=False,commercial_approval=False,local_only=True)
    write(F.REPORT,result)
    print('E440_CANONICAL_PREFLIGHT',json.dumps({'ready_for_private_prevoice_gate':bool(ready),'status':result.get('status'),'capacity_s':result.get('capacity_s'),'missing_core':result.get('missing_core'),'reason':result.get('reason')}),flush=True)

if __name__=='__main__':main(sys.argv[1])
