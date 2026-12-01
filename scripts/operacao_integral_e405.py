"""Canonical private operation contract. Select reviewed specs, not arbitrary shell paths.
Only existing authorizations; never create/expand quota at workflow startup."""
import hashlib,json,os,re,sys
from pathlib import Path
from src.v4 import orcamento_visao as O
ROOT=Path(__file__).resolve().parents[1]
CASES={'gelo_paisagem':'benchmarks/e254/documentario.json','kilauea':'benchmarks/e403/documentarios.json','eolica':'benchmarks/e403/documentarios.json','ondas':'benchmarks/e403/documentarios.json'}
def select(case_id):
    if case_id not in CASES:raise ValueError('E405-CASO-NAO-REGISTRADO')
    path=CASES[case_id];data=(ROOT/path).read_bytes();spec=json.loads(data)
    cases=[c for c in spec['cases'] if c['id']==case_id]
    if spec.get('publish') is not False or len(cases)!=1:raise ValueError('E405-CASO-ESCOPO')
    case=cases[0];title=case['tema']
    if not isinstance(title,str) or not title.strip() or any(c in title for c in '\r\n'):raise ValueError('E405-TITULO')
    return {'case_id':case_id,'spec':path,'spec_sha256':hashlib.sha256(data).hexdigest(),'title':title,'publish':False}
def quotas(vision,tts,*,saldo=None):
    if not isinstance(vision,str) or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_-]{0,79}',vision) or vision.startswith('tts-'):
        raise ValueError('E405-VISAO-AUTORIZACAO')
    if not isinstance(tts,str) or not re.fullmatch(r'tts-[a-z0-9-]{1,60}',tts):
        raise ValueError('E405-TTS-AUTORIZACAO')
    saldo=saldo or O.saldo
    v,t=saldo(vision),saldo(tts)
    if v['autorizacao']!=vision or t['autorizacao']!=tts:raise ValueError('E405-LIVRO-DIVERGENTE')
    cap=v['max_operacoes_por_chamada']
    if type(cap) is not int or cap<1 or v['saldo_logico']<1 or v['saldo_operacoes']<cap:raise O.SaldoEsgotado('E405-VISAO-SEM-SALDO')
    if (t['limite_logico'],t['limite_operacoes'],t['max_operacoes_por_chamada'])!=(2,2,1) or min(t['saldo_logico'],t['saldo_operacoes'])<1:
        raise O.SaldoEsgotado('E405-TTS-SEM-SALDO')
    return {'vision':vision,'tts':tts,'attempt_cap':cap}
def main():
    spec=select(os.environ['E405_CASE_REQUEST'])
    if not os.getenv('CORINGA_ORCAMENTO_TOKEN'):raise ValueError('E405-LIVRO-SEM-TOKEN')
    q=quotas(os.environ['CORINGA_AUTORIZACAO_VISAO'],os.environ['CORINGA_TTS_AUTORIZACAO'])
    env={'E405_CASE':spec['case_id'],'E405_SPEC':spec['spec'],'E405_TITLE':spec['title'],'CORINGA_VISAO_MAX_TENTATIVAS':str(q['attempt_cap']),'CORINGA_E405_CANONICAL':'1'}
    with open(os.environ['GITHUB_ENV'],'a',encoding='utf8') as f:
        for k,v in env.items():f.write(k+'='+v+'\n')
    Path('stage_documental/e254').mkdir(parents=True,exist_ok=True)
    Path('stage_documental/e254/operacao.json').write_text(json.dumps({**spec,**q},ensure_ascii=False,indent=2),encoding='utf8')
if __name__=='__main__':main()
