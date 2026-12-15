"""Reuse only the exact existing bounded native clip for registered context."""
import json,shutil,subprocess
from pathlib import Path
from io import BytesIO
from PIL import Image
from src.v4.formatos import ponte_mapa_atlas as B, atlas_painel_e409 as W
from scripts.qa_e409_wide_source_pixels import expected,score
from scripts.qa_e409_native_wide_panel import verify

SRC=Path('stage_documental/e409-wide-native');OUT=Path('stage_atlas/e409-wide-reuse')
def read(p):return json.loads(p.read_text())
def main():
    reg=read(Path('benchmarks/e409/localizadores_comerciais_20261214.json'));summary=read(SRC/'summary.json')
    known={'tonga_alasca':'a3b4493d0c08996eaee293da7bd47216bcbcae7f3843a038aced4b152f1434c3','tonga_pacifico_registros':'60967dcd4d28522aeb075aa725f70e8956ccc5548d8733af1645beb2818fae86'}
    results={r['id']:r for r in summary['proofs']};rows=[];packet={'atlas':{}}
    for spec in reg['cases']:
        if spec['id'] not in known:continue
        ident=spec['id'];dest=OUT/ident;dest.mkdir(parents=True,exist_ok=True)
        try:
            p=W.preparar(spec,dest,Path('motor4/remotion/public'))
            if B.sha256(SRC/ident/'props.json')!=p['props_sha256']:raise ValueError('E409-WIDE-PROPS-REPRODUCTION')
            clip=SRC/ident/'mapa.mp4';sha=known[ident]
            if results[ident]['sha256']!=sha or B.sha256(clip)!=sha:raise ValueError('E409-WIDE-REUSE-SHA')
            q=p['wide_context']['geometry'];check=verify(clip,q,dest)
            raw=subprocess.check_output(['ffmpeg','-v','error','-ss','0.2','-i',str(clip),'-frames:v','1','-f','image2pipe','-vcodec','png','pipe:1'],timeout=30)
            pix=score(Image.open(BytesIO(raw)).convert('RGB').crop(tuple(q['safe_slot'])),expected(spec,q))
            p['wide_pixel_proof']={'props_sha256':p['props_sha256'],'video_sha256':sha,'source_pixels':pix,'frames_checked':check['frames']}
            B.jwrite(dest/'preparo_atlas.json',p);target=dest/'mapa.mp4';shutil.copyfile(clip,target)
            proof=B.confirmar(p,target,dest)
            case=read(Path('benchmarks/e409/hunga_tonga_2022_brief.json'))['caso']
            n=next(x for x in case['necessidades'] if x['id']==spec['need'])
            media={'local_source':str(target),'atlas_proof':str(dest/'comprovante_atlas.json'),'expected_sha256':sha,'necessidade_id':n['id'],'fatos':n['fatos'],'mostrar':n['mostrar'],'origem':'CURADORIA_GEOGRAFICA_VERIFICADA','intencao':'localizar'}
            if B.validar_comprovante(media):raise ValueError('E409-WIDE-DELIVERY')
            # n5_1 is an explicitly geographic lesson, NOT proof of a sound
            # measurement. Preserve that distinction in its scope/receipt.
            packet['atlas'][n['id']]=media
            rows.append({'id':ident,'status':'PRIVATE_PLANNING_CANDIDATE','source_pixels':pix,'video_sha256':sha,'duration_s':5})
        except (ValueError,OSError,KeyError,subprocess.SubprocessError) as exc:
            rows.append({'id':ident,'status':'BLOCKED','reason':str(exc)[:300]})
    B.jwrite(OUT/'entregas_verificadas.json',packet)
    B.jwrite(OUT/'summary.json',{'publish':False,'coverage_credit':False,'proofs':rows})
    print('E409 WIDE CANONICAL '+json.dumps(rows),flush=True)
    if len(packet['atlas'])!=2:raise SystemExit(1)
if __name__=='__main__':main()
