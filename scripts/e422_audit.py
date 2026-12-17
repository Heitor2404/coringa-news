"""Real archival provenance and map candidate proof, CPU only. No voice, provider vision, paid resources or publication; bounded public source probe."""
import json,sys
from pathlib import Path
from scripts import e417_reflow as R
from scripts.qa_recuperar_cofre_e405 import LeituraExata,TransporteHistorico,C
from scripts.retomar_lancamento_e406 import localizar_por_tag
from src.v4.formatos import politica_animacao as PA

def run(root):
    root=Path(root);root.mkdir(parents=True,exist_ok=False)
    result={'publish':False,'cost_usd':0,'coverage_credit':False,'voice':False,'human_approval':'PENDING','native':[],'maps':[]}
    def save():
        R.write(root/'status.json',result)
        print('E422_AUDIT '+json.dumps(result,ensure_ascii=False),flush=True)
    c=LeituraExata();meta=c.get('/repos/'+C.REPO)
    if meta.get('private') is not True or meta.get('id')!=1454059520:raise ValueError('E422-VAULT')
    t=TransporteHistorico(c,localizar_por_tag(c,R.TAG,paginas=10),R.TAG)
    for name in ('props.json','status.json','qa-tela-e414.json'):
        t.baixar(name,root/('original-'+name))
    p=R.read(root/'original-props.json');q=R.read(root/'original-status.json');screen=R.read(root/'original-qa-tela-e414.json')
    if (q.get('status')!='SILENT_VISUAL_DIAGNOSTIC_REJECTED' or q.get('publish') is not False or R.sha(root/'original-props.json')!=R.PROPS_SHA
        or q.get('video_sha256')!=R.VIDEO_SHA or q.get('props_sha256')!=R.PROPS_SHA
        or R.sha(root/'original-qa-tela-e414.json')!=q.get('screen_sha256') or screen.get('video_sha256')!=R.VIDEO_SHA or screen.get('props_sha256')!=R.PROPS_SHA):
        raise ValueError('E422-ARCHIVAL-BINDING')
    errors={x['id']:x['erros'] for x in screen['cenas']}
    for shot in p['shots']:
        if shot['type']!='animation_clip':continue
        proof=shot['animation_proof'];blocked=PA.quarantined(proof['renderer'],proof['sha256'])
        result['native'].append({'id':shot['id'],'source_sha256':proof['sha256'],'source_run':proof['run'],'renderer':proof['renderer'],'historical_errors':errors.get(shot['id'],[]),'quarantined':blocked})
        if proof['renderer'].startswith('native_e405_') and not blocked:raise ValueError('E422-LEGACY-BYPASS')
    result['status']='ARCHIVAL_QUARANTINE_VERIFIED';save()
    from scripts import qa_e409_native_commercial as M,qa_documentario_geografia_e219 as G
    from src.v4.formatos import ponte_mapa_atlas as B
    cases=R.read(M.REG)['cases']
    for spec in [s for s in cases if s['id'] in ('tonga_alasca','tonga_pacifico_registros')]:
        dest=root/spec['id'];dest.mkdir()
        row={'id':spec['id'],'status':'PREPARING','publish':False}
        try:
            from src.v4.formatos import mapa_relacao_e415 as MR
            points=spec['points'];destinations=[x for x in points[1:] if 'offshore' not in str(x.get('scope'))] or points[1:]
            ch,plan,receipt=MR.planejar({**spec,'points':[points[0],destinations[0]]})
            if not ch.get('relation_context'):raise ValueError('E422-NO-VERIFIED-RELATION')
            old=G.MAP;G.MAP=dest
            try:clip,proof=G.mapclip(ch,M.SPAN,plano_resolvido=plan,documentary_layout=True)
            finally:G.MAP=old
            p=R.read(proof)
            if not p.get('relation_context') or not p.get('arrival_context') or p.get('video_sha256')!=B.sha256(clip):raise ValueError('E422-RELATION-PROOF')
            import subprocess
            subprocess.run(['ffmpeg','-v','error','-y','-i',str(clip),'-vf','fps=2,scale=270:480,tile=5x2','-frames:v','1',str(dest/'contact.jpg')],check=True,timeout=60)
            row.update(arrival=p['arrival_context'],camera=receipt['zoom'],status='PRIVATE_RELATION_CANDIDATE',video_sha256=p['video_sha256'],points=len(p['relation_context']['points']),frames=p['quadros_decodificados'])
        except Exception as exc:
            row.update(status='BLOCKED_REPLAN',reason=type(exc).__name__+':'+str(exc)[:300])
        result['maps'].append(row);save()
    # Real asset bytes and exact licence text; never give these probes coverage.
    from src.v4.formatos import github_animation_e423 as GH
    from src.v4.aquisicao_documental import Transporte
    from scripts.animacoes_externas_e406 import source_info
    transport=Transporte(max_http=6,max_bytes=5_000_000,max_wait=5,max_elapsed=120)
    result['github_assets']=[]
    import os
    for entry in ([] if os.getenv('CORINGA_E425_SKIP_VERIFIED_GITHUB')=='1' else GH.entries()):
        row={'repo':entry['repo'],'status':'PENDING','publish':False}
        try:
            candidate=GH.candidate(entry);rights=GH.verify_license(candidate,transport)
            dest=root/('github-'+entry['blob'][:12]);dest.mkdir()
            original=dest/'original.mp4'
            tr=transport.get_file(candidate['url'],{'raw.githubusercontent.com'},entry['size'],original)
            GH.verify_file(candidate,original)
            duration,v=source_info(original)
            row.update(status='COMMERCIAL_DECLARATION_AND_SOURCE_BYTES_VERIFIED',sha256=tr['sha256'],rights=rights,duration_s=duration,
                       width=v['width'],height=v['height'],art_approval='PENDING',coverage_credit=False)
        except (ValueError,RuntimeError,OSError,KeyError,StopIteration) as exc:
            row.update(status='BLOCKED',reason=str(exc)[:240])
        result['github_assets'].append(row);save()
    result['github_http']=transport.http;result['github_bytes']=transport.bytes
    result['status']='PRIVATE_E425_AUDIT_COMPLETE';save()

if __name__=='__main__':run(sys.argv[1])
