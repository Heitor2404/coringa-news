"""Focal use of existing canonical contracts, no new production path."""
import json,os,sys
from pathlib import Path
from scripts import portao_validacao_privada_e405 as G,operacao_integral_e405 as O

def scope(case):
    hold=json.loads((G.ROOT/'docs/arquitetura/PORTAO_CONSOLIDACAO_E405.json').read_text())
    private=hold['private_validation']
    if (os.getenv('GITHUB_REF')!='refs/heads/'+G.BRANCH or case not in G.CASES or
        hold['production_hold'] is not True or hold['publication_allowed'] is not False or hold['global_certification'] is not False or
        private['authorized'] is not True or private['branch']!=G.BRANCH or private['spec']!=G.SPEC or private['paid_api_allowed'] is not False or private['existing_budget_books_required'] is not True or private['politica_recursos']!='CONTABILIZACAO_SEM_COTA'):
        raise ValueError('E405-FOCAL-SCOPE')
    base='e405-validacao-'+case.replace('_','-')
    books={'vision':base,'tts':'tts-'+base,'acquisition':base}
    if private['cases'][case]!=books:raise ValueError('E405-FOCAL-BOOK')
    return {'mode':'private_validation','publish':False,'books':books,'politica_recursos':'CONTABILIZACAO_SEM_COTA'}

def local_review(case):
    from src import caixa
    if caixa.faturamento('gemini')!='cota':raise ValueError('E405-FOCAL-PROVIDER')
    auth=scope(case);books=auth['books'];q=O.quotas(books['vision'],books['tts'],livre=True)
    values={'CORINGA_AUTORIZACAO_VISAO':books['vision'],'CORINGA_E405_CANONICAL':'1','CORINGA_SEM_COTA_DOCUMENTAL':'1','CORINGA_VISAO_MAX_TENTATIVAS':str(q['attempt_cap'])}
    with open(os.environ['GITHUB_ENV'],'a',encoding='utf8') as f:
        for k,v in values.items():f.write(k+'='+v+'\n')

def relief(case):
    from scripts.entregas_integral_e405 import reserved_map,review_scope
    from src.v4.formatos import diretor_visual_e202 as D,relevo_documental as RD
    from src.v3 import previa_telegram as TG
    auth=scope(case)
    if os.getenv('CORINGA_SEM_COTA_DOCUMENTAL')!='1':raise ValueError('E405-FOCAL-POLICY')
    c=next(x for x in json.loads((G.ROOT/G.SPEC).read_text())['cases'] if x['id']==case)
    tri=D.triagem_documental(c['necessidades'],c['fatos'],progressivo=True)
    needs=[n for n in tri if (n.get('solicitacao_atlas') or {}).get('objetivo')=='relevo']
    if not needs:raise ValueError('E405-FOCAL-RELIEF')
    for n in needs:
        m=review_scope(n,next(x for x in c['atlas_reviews'] if x['need_id']==n['id']),case)
        d=reserved_map(n,m,Path('stage_atlas/e405-integral'),{'case_id':case,'authorization':auth})
        proof=json.loads(Path(d['atlas_proof']).read_text());data=RD.check(proof,n)
        root=Path(d['local_source']).parent
        (root/'entrega-relevo.json').write_text(json.dumps(d,ensure_ascii=False,indent=2))
        chat,_=TG.chat_autorizado()
        response=TG._api('sendVideo',{'chat_id':chat,'caption':'CORINGA | ATLAS relevo | comparação de níveis máximos publicados. Prévia técnica privada, sem voz, não homologada.','supports_streaming':'true'},('video',d['local_source']),retry_ambiguous=False)
        if not isinstance(response,dict) or not response.get('message_id'):raise RuntimeError('E405-FOCAL-TELEGRAM')
        (root/'delivery.json').write_text(json.dumps({'publish':False,'message_id':response['message_id'],'difference_m':data['difference_m'],'visual_approval':'PENDING'}))
        print('E405 RELIEF',case,n['id'],data['difference_m'],'frames',proof['quadros_decodificados'],'telegram',response['message_id'],flush=True)

if __name__=='__main__':
    {'local-review':local_review,'relief':relief}[sys.argv[1]](sys.argv[2])
