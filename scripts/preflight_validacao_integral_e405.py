"""Offline preflight of fresh briefs only; never grants coverage, voice or release."""
import json,sys
from pathlib import Path
from src.v4.formatos import diretor_visual_e202 as D
ROOT=Path(__file__).resolve().parents[1]
def preflight(spec):
    if spec.get('publish') is not False or spec.get('scope')!='PRIVATE_FRESH_VALIDATION_PLANNING_ONLY' or spec.get('min_duration_s')!=60:raise ValueError('E405-FRESH-ESCOPO')
    cases=spec['cases']
    if len(cases)<3 or len({x['id'] for x in cases})!=len(cases) or len({x['niche'] for x in cases})!=len(cases):raise ValueError('E405-FRESH-MULTITEMA')
    rows=[]
    for c in cases:
        if c.get('planning_status')!='DRAFT_FRESH_VALIDATION_NO_MEDIA_NO_VOICE' or c.get('documentary_identity')!='TAIWAN_CURRENT_PRIVATE':raise ValueError('E405-FRESH-STATUS')
        if any(n.get('candidatos_historicos') or n.get('local_source') for n in c['necessidades']):raise ValueError('E405-FRESH-HISTORICO')
        ids=[i for ch in c['chapters'] for i in ch['needs']]
        if ids!=[n['id'] for n in c['necessidades']] or len(ids)!=len(set(ids)):raise ValueError('E405-FRESH-CAPITULOS')
        if any(not str(f.get('fonte','')).startswith('https://') for f in c['fatos']):raise ValueError('E405-FRESH-FONTE')
        from src.v4.formatos.revisao_documental import termos_consulta
        for n in c['necessidades']:
            queries=n.get('consultas_en') or []
            signatures=[frozenset(termos_consulta(q))-{'vertical','portrait','horizontal','footage','video'} for q in queries]
            if len(signatures)<2 or any(not s for s in signatures) or len(set(signatures))!=len(signatures):
                raise ValueError('E405-FRESH-CONSULTAS-DUPLICADAS')
        from scripts.qa_revisao_documental_e247 import validar_brief_antes_da_rede
        validar_brief_antes_da_rede(c)
        tri=D.triagem_documental(c['necessidades'],c['fatos'],biblioteca={},progressivo=True)
        if not tri or tri[0]['evidencia_visual']!='movimento':raise ValueError('E405-FRESH-GANCHO')
        if any(n['pronto_para_render'] or not n['pesquisa']['verificar_direitos'] for n in tri):raise ValueError('E405-FRESH-READY')
        # This is an optimistic envelope for ordinary shots only, NOT actual
        # coverage or a target to fill with irrelevant footage.
        envelope=round(len(tri)*3.8,2)
        if envelope<60:raise ValueError('E405-FRESH-CAPACIDADE-TEORICA')
        words=sum(len(ch['speech'].split()) for ch in c['chapters'])
        rows.append({'id':c['id'],'niche':c['niche'],'needs':len(tri),'chapters':len(c['chapters']),'words':words,'ordinary_shot_envelope_s':envelope,'measured_duration_s':None,'verified_media_s':0,'actual_coverage':'NOT_STARTED','preferir_imersao_vertical':True,'exigir_evidencia_direta':True,'source_reuse':'ONLY_AFTER_CURRENT_REVIEW','publish':False,'editorial_approval':False})
    return {'publish':False,'stage':'BRIEF_PREFLIGHT_ONLY','production_hold':True,'voice_authorized':False,'new_ai':0,'new_tts':0,'cases':rows}
def main():
    spec=json.loads((ROOT/'benchmarks/e405/validacao_integral_nova.json').read_text())
    hold=json.loads((ROOT/'docs/arquitetura/PORTAO_CONSOLIDACAO_E405.json').read_text())
    if hold['production_hold'] is not True or hold['publication_allowed'] is not False:raise ValueError('E405-FRESH-HOLD')
    out=preflight(spec)
    Path(sys.argv[1]).write_text(json.dumps(out,ensure_ascii=False,indent=2))
    print(json.dumps(out,ensure_ascii=False))
if __name__=='__main__':main()
