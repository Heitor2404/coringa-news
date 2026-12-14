"""E408: only allowlisted aggregate diagnostics may leave private review storage."""
import json,hashlib,math,re,subprocess,tempfile,time
from collections import Counter
from pathlib import Path

FAILURES=frozenset(('PREVIA_OU_MEDICAO_AUSENTE','QUADRO_SEM_MEDICAO_VINCULADA',
'QUADRO_SEM_LEGENDA_MEDIDA','VINCULO_IDENTIDADE_AUSENTE','LEGENDA_SEM_MEDICAO',
'TEXTO_ROI_OU_IDENTIDADE','AREA_DE_EVIDENCIA_INSUFICIENTE','ROI_DESCONHECIDA_SOB_TEXTO','QUADRO_PRETO','LEGENDA_DUPLICADA','LEGENDA_FORA_DA_FALA'))
REASONS=frozenset(('CENTRAL_PROMISE_NOT_DEMONSTRATED','E406-ROTEIRO-MUDOU-NOVA-VOZ-NECESSARIA',
'E405-VERIFICACAO-FACTUAL-AUSENTE','E405-SEM-AFIRMACOES_VERIFICADAS','E405-SEM-AFIRMACOES-VERIFICADAS',
'E405-FALA-NAO-VERIFICADA','PREFLIGHT_FILME','PREFLIGHT_REAL','E405-PLANO-NAO-CONFORME',
'REPLANEJAR_DIRECAO_SHORT','SINCRONIA_MEDIDA_REPROVADA','TEMPO_REAL_INSUFICIENTE',
'FALA_EXCEDE_EVIDENCIA_REPLANEJAR','E408-PREFLIGHT-VISUAL-REPROVADO','NO_REVIEWED_EVIDENCE',
'CORE_UNVERIFIED','INSUFFICIENT_VERIFIED_CAPACITY','INSUFFICIENT_SPEECH_CAPACITY','COVERAGE_INSUFFICIENT',
'COBERTURA_INSUFICIENTE','E254-CAPACIDADE-PREFLIGHT','E254-TEMPO-PREFLIGHT'))
STATES=frozenset(('GEOMETRY_PASS','GEOMETRY_BLOCKED','NO_PROPS','NOT_ELIGIBLE'))
def enum(value,allowed):
    return value if isinstance(value,str) and value in allowed else ('OTHER' if value is not None else None)
def number(v):
    return v if type(v) in (int,float) and math.isfinite(v) else None
def compactar(s):
    if s.get('schema')!='coringa.e408.preserved_stills.v1' or s.get('publish') is not False or s.get('authorizes_film') is not False:
        raise ValueError('E408-SUMMARY-SCOPE')
    out={}
    for k in ('old_cut_current_renderer','new_cut'):
        v=s.get(k)
        if not isinstance(v,dict):continue
        rows=v.get('scenes',[])
        areas=[number(x.get('min_area')) for x in rows]
        areas=[x for x in areas if x is not None and 0<=x<=1]
        out[k]={'status':enum(v.get('status'),STATES),'frames':number(v.get('frames')),
                'blocked_scenes':sum(bool(x.get('failures')) for x in rows),'scenes':len(rows),
                'failure_counts':dict(Counter(enum(f,FAILURES) for x in rows for f in set(x.get('failures',[])))),
                'median_area':round(sorted(areas)[len(areas)//2],3) if areas else None}
    v=s.get('canonical_replan')
    if isinstance(v,dict):
        out['canonical_replan']={'exit':number(v.get('exit')),'reason':enum(v.get('reason'),REASONS),
            'props_generated':v.get('props_generated') is True,'measured_words':v.get('measured_words') is True,
            'conditional':v.get('conditional') is True,'capacity_s':number(v.get('capacity_s'))}
    return out

def main():
    from scripts import cofre_release_resiliente as C
    tag='review-e408-quadros-preservados-48842550883-1'
    C.confirmar_cofre(C.invoke,time.sleep)
    r=C.exact_release(tag,C.invoke,time.sleep)
    if not r or r.get('draft') is not True or r.get('tag_name')!=tag:raise ValueError('E408-SUMMARY-RELEASE')
    rows=[a for a in r.get('assets',[]) if a.get('name')=='proof-summary.json']
    if len(rows)!=1:raise ValueError('E408-SUMMARY-ASSET')
    a=rows[0]
    if type(a.get('size')) is not int or not 0<a['size']<=1_000_000 or not re.fullmatch('sha256:[0-9a-f]{64}',a.get('digest') or ''):
        raise ValueError('E408-SUMMARY-METADATA')
    with tempfile.TemporaryDirectory() as tmp:
        r=subprocess.run(['gh','release','download',tag,'--repo',C.REPO,'--pattern','proof-summary.json','--dir',tmp],capture_output=True,timeout=120)
        if r.returncode:raise ValueError('E408-SUMMARY-DOWNLOAD')
        raw=(Path(tmp)/'proof-summary.json').read_bytes()
        if len(raw)!=a['size'] or 'sha256:'+hashlib.sha256(raw).hexdigest()!=a['digest']:raise ValueError('E408-SUMMARY-HASH')
        data=json.loads(raw)
        if data.get('source_run')!=48637421190 or data.get('source_commit')!='33a6ceeb21a3':raise ValueError('E408-SUMMARY-SOURCE')
        print('E408 aggregate diagnostic: '+json.dumps(compactar(data)),flush=True)
if __name__=='__main__':main()
