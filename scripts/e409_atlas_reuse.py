"""Reuse verified localizer MP4s through the existing E254 delivery interface.

No rendering, acquisition or TTS. Never promote a proof with a different
geographic lesson, no canonical proof, no source pixels, or a mismatched SHA.
The resulting packet is a PRIVATE planning candidate, not visual approval.
"""
import json,shutil,hashlib
from pathlib import Path
from src.v4.formatos import ponte_mapa_atlas as B

SRC=Path('stage_documental/e409-native-commercial')
OUT=Path('stage_atlas/e409-commercial-reuse')
REG=Path('benchmarks/e409/localizadores_comerciais_20261214.json')

def load(p):return json.loads(p.read_text())

def prepare():
    reg=load(REG)
    summary=load(SRC/'summary.json')
    if reg.get('publish') is not False or summary.get('publish') is not False or summary.get('coverage_credit') is not False:
        raise ValueError('E409-ATLAS-REUSE-SCOPE')
    results={r['id']:r for r in summary['proofs']}
    OUT.mkdir(parents=True,exist_ok=True)
    audit=[];packets={}
    for spec in reg['cases']:
        case=spec['case'];ident=spec['id'];need=spec['need']
        n=next(n for n in load(Path('benchmarks/e409')/(case+'_brief.json'))['caso']['necessidades'] if n['id']==need)
        row={'id':ident,'case':case,'need':need,'publish':False,'coverage_credit':False}
        # A broad map panel has no canonical receipt. Aral's current pin
        # alone does not establish the two named countries in its lesson.
        if ident!='tonga_local':
            audit.append({**row,'status':'BLOCKED','reason':'COUNTRIES_NOT_EXPLICIT' if ident=='aral_regiao' else 'CANONICAL_WIDE_RECEIPT_PENDING'})
            continue
        r=results.get(ident,{})
        if r.get('status')!='NATIVE_RENDER_TECHNICAL_PASS' or r.get('source_pixels',{}).get('pass') is not True:
            raise ValueError('E409-ATLAS-REUSE-PIXELS')
        root=SRC/ident;clip=root/'mapa.mp4';receipt=root/'comprovante_atlas.json'
        plan=load(root/'planning.json');proof=load(receipt)
        if plan['case']!=case or plan['need']!=need or plan['coverage_credit'] is not False or n['necessidade']!='territorio':
            raise ValueError('E409-ATLAS-REUSE-BINDING')
        points=plan['receipt']['points']
        if len(points)!=1 or points[0]['name']!=spec['points'][0]['name'] or points[0]['source']!=spec['points'][0]['source'] or points[0]['lat']!=spec['points'][0]['lat'] or abs((points[0]['lon']-spec['points'][0]['lon'])%360)>1e-6:
            raise ValueError('E409-ATLAS-REUSE-GEOGRAPHY')
        if r['video_sha256']!=B.sha256(clip) or proof['video_sha256']!=r['video_sha256']:
            raise ValueError('E409-ATLAS-REUSE-SHA')
        if plan['receipt']['raster_sha256'] not in [x['sha256'] for x in proof['mapeamento']['rasters_ativos']]:
            raise ValueError('E409-ATLAS-REUSE-RASTER')
        dest=OUT/ident;dest.mkdir(exist_ok=True)
        target=dest/'mapa.mp4';pr=dest/'comprovante_atlas.json'
        shutil.copyfile(clip,target);shutil.copyfile(receipt,pr)
        media={'local_source':str(target),'atlas_proof':str(pr),'expected_sha256':r['video_sha256'],
               'necessidade_id':need,'fatos':n['fatos'],'mostrar':n['mostrar'],'origem':'CURADORIA_GEOGRAFICA_VERIFICADA','intencao':'localizar'}
        errors=B.validar_comprovante(media)
        if errors:raise ValueError('E409-ATLAS-REUSE-PROOF '+str(errors))
        # Exercise the real integration, not a parallel representation.
        film={'formato':'filme_editorial','tipo':'PROVA_VISUAL_PRIVADA','publicar':False,'shots':[{'id':need,'start':0,'end':proof['duracao_s'],'headline':n['sujeito']}]}
        test=B.inserir_no_filme(film,need,target,pr)
        if test['shots'][0]['type']!='atlas_map':raise ValueError('E409-ATLAS-REUSE-INSERT')
        packets.setdefault(case,{'atlas':{}})['atlas'][need]=media
        audit.append({**row,'status':'PRIVATE_PLANNING_CANDIDATE','duration_s':proof['duracao_s'],'video_sha256':r['video_sha256'],'human_approval':'PENDING'})
    if len(packets)!=1:raise ValueError('E409-ATLAS-REUSE-COUNT')
    for case,packet in packets.items():
        B.jwrite(OUT/(case+'_entregas_verificadas.json'),packet)
    B.jwrite(OUT/'summary.json',{'publish':False,'coverage_credit':False,'candidates':audit})
    print('E409 ATLAS REUSE '+json.dumps(audit,ensure_ascii=False),flush=True)
if __name__=='__main__':prepare()
