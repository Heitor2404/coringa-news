"""Prepare actual sourced ATLAS deliveries for an existing documentary case.
Use native renderer, never fabricate geography or treat a location map as footage."""
import json,sys,re,shutil
from pathlib import Path
from src.v4.formatos import ponte_cobertura_filme as P,ponte_mapa_atlas as B,diretor_visual_e202 as D

def staging_path(item_id):
    if not isinstance(item_id,str) or not re.fullmatch(r'[a-zA-Z0-9_-]{1,100}',item_id):
        raise ValueError('E403-ATLAS-ID')
    return Path('stage_atlas/e403')/item_id

def validate_delivery(delivery):
    errors=B.validar_comprovante(delivery)
    if errors:raise ValueError('E403-ATLAS-PONTE: '+'; '.join(errors))

def restore_map(item,stage):
    from scripts import qa_clean_compositor_e4022 as Q
    from scripts.qa_e4024_mixed import acquire
    spec=item['restore']
    if Q.gh('api','repos/'+Q.COFRE,'--jq','.private and (.id == 1454059520)')!='true':
        raise ValueError('E403-ATLAS-COFRE')
    folder=spec['folder']
    if not re.fullmatch(r'e403-atlas-[a-z0-9-]+',folder):raise ValueError('E403-ATLAS-RESTORE-ID')
    clip=acquire(folder,'mapa.mp4',spec['video_sha256'],stage)
    proof=acquire(folder,'comprovante_atlas.json',spec['proof_sha256'],stage)
    planning=acquire(folder,'planejamento.json',spec['planning_sha256'],stage)
    q=json.loads(proof.read_text());plan=json.loads(planning.read_text())
    if (q.get('video_sha256')!=spec['video_sha256'] or q.get('video_bytes')!=clip.stat().st_size or
        q.get('duracao_s')!=item['duration_s'] or q.get('documentary_layout') is not True or
        q.get('mapeamento',{}).get('roi')!=item['atlas']['roi'] or
        plan.get('source')!=item['fonte_localizacao'] or plan.get('scope')!=item['scope'] or
        plan.get('publish') is not False):
        raise ValueError('E403-ATLAS-RESTORE-SCOPE')
    return clip,proof

def main():
    from scripts import qa_atlas_multiscale as G,qa_documentario_geografia_e219 as E
    spec=json.loads(Path(sys.argv[1]).read_text())
    assert spec['publish'] is False
    case=next(c for c in json.loads(Path('benchmarks/e403/documentarios.json').read_text())['cases'] if c['id']==spec['case_id'])
    tri=D.triagem_documental(case['necessidades'],case['fatos'],progressivo=True)
    root=Path('qa_e403_atlas');root.mkdir(exist_ok=True)
    deliveries={}
    for item in spec['cases']:
        n=next(n for n in tri if n['id']==item['need_id'])
        assert n['necessidade']=='territorio' and n['fatos']==item['fatos'] and n['mostrar']==item['mostrar']
        assert n['id'] not in deliveries
        E.MAP=staging_path(item['id']);E.MAP.mkdir(parents=True,exist_ok=True)
        out=root/item['id'];out.mkdir(exist_ok=True)
        if item.get('restore'):
            clip,proof=restore_map(item,E.MAP)
            E.write(out/'restored.json',{'publish':False,'folder':item['restore']['folder'],'new_render':False})
        else:
            acquired=G.adquirir_bases(item)
            span=item['duration_s']
            ch,p,cam=G.resolver(item,acquired,span)
            E.write(E.MAP/'planejamento.json',{'publish':False,'scope':item['scope'],'source':item['fonte_localizacao'],'camera':cam,'rasters':acquired['metas']})
            clip,proof=E.mapclip(ch,span,plano_resolvido=p,documentary_layout=True)
        if item.get('require_clean_editorial') is True:
            certificate=json.loads(proof.read_text())
            if certificate.get('editorial_title_baked') is not False:
                raise ValueError('E403-ATLAS-CLEAN-TITLE')
        for name in ('mapa.mp4','comprovante_atlas.json','planejamento.json'):
            shutil.copyfile(E.MAP/name,out/name)
        delivery={'necessidade_id':n['id'],'fatos':n['fatos'],'mostrar':n['mostrar'],'origem':'CURADORIA_GEOGRAFICA_VERIFICADA',
                  'local_source':str(clip),'atlas_proof':str(proof),'expected_sha256':B.sha256(clip)}
        validate_delivery(delivery)
        deliveries[n['id']]=delivery
    E.write(root/'entregas_verificadas.json',{'atlas':deliveries})
    report={'publish':False,'case':case,'triagem':tri,'cobertura':[{'necessidade_id':n['id'],'estado':'DELEGAR_ATLAS' if n['necessidade']=='territorio' else 'LACUNA_PENDENTE'} for n in tri]}
    chosen,gate=P.preparar_cobertura(report,case,atlas=deliveries)
    E.write(root/'coverage.json',gate)
    assert set(chosen)==set(deliveries) and not gate['pronto_para_tts']
    print('E403 ATLAS COVERAGE',gate['capacidade_s'],flush=True)
if __name__=='__main__':main()
