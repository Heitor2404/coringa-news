"""Browser regression using generated controls ONLY, no provider or vault.
A passing control never authorizes a real documentary or semantic review.
"""
import hashlib,json,os,shutil,subprocess,sys
from pathlib import Path
from PIL import Image,ImageDraw
import numpy as np
from src.v4.formatos.filme_editorial import propor_recorte_foto

ROOT=Path(__file__).resolve().parents[1]
def main():
    root=ROOT/'qa_e408_synthetic'
    if root.exists():shutil.rmtree(root)
    root.mkdir()
    asset=ROOT/'motor4/remotion/public/e408-synthetic/control.jpg'
    asset.parent.mkdir(parents=True,exist_ok=True)
    # Flat cyan reference background, magenta target at center. The target's
    # normalized ROI is derived from the generated source, not a fake review of real media.
    im=Image.new('RGB',(1600,900),(25,145,205));d=ImageDraw.Draw(im)
    d.rectangle((768,432,831,467),fill=(230,30,175))
    im.save(asset,quality=98)
    h=hashlib.sha256(asset.read_bytes()).hexdigest()
    crop=propor_recorte_foto({'photo_roi_candidate':{'sha256':h,'revisao_id':'synthetic-fixture-only',
        'escala_origem':'xy_0_1','bbox':[.48,.48,.52,.52]}},{'expected_sha256':h},(1600,900))
    assert crop and crop['height']==1920
    common={'type':'photo','source':'Controle sintético','source_dimensions':[1600,900],
        'evidence':'literal','subject':'Controle geométrico','headline':'Controle','lead':'Teste de recorte',
        'asset':'e408-synthetic/control.jpg','documentary_taiwan_typography_trial':True,
        'documentary_art_direction':'E407_UNIFIED_PRIVATE','documentary_clean_credit':{'placement':'POST_DESCRIPTION','private_only':True,'credit':'Controle sintético'}}
    shots=[{**common,'id':'crop','start':0,'end':2,'photo_crop_preview':crop},
           {**common,'id':'integral','start':2,'end':4,'photo_framing':'integral'}]
    props={'shots':shots,'duracao':4,'preview':True,'private_review_only':True,
           'documentary_media_preview':True,'documentary_text_probe':True,'documentary_contract_version':'coringa.aderencia.e405.v1'}
    docs={'props.json':props,'identidade-documental.json':{'routes':[{'id':s['id'],'type':'photo','route':'TAIWAN_MEDIA'} for s in shots]},
          'integral.json':{'publicar':False,'pronto_para_render_privado':False}}
    for n,data in docs.items():(root/n).write_text(json.dumps(data,ensure_ascii=False))
    # This is a deterministic browser control, not a synthetic narration or a film.
    env={k:v for k,v in os.environ.items() if k in ('PATH','HOME','LANG','LC_ALL','TMPDIR','REMOTION_CHROME','REMOTION_DISABLE_TELEMETRY')}
    env.update(CORINGA_E408_PREFLIGHT='1',CORINGA_E408_PREFLIGHT_ONLY='1',CAIXA_TETO_USD='0',
               CORINGA_CI_OFFLINE='1',REMOTION_DISABLE_TELEMETRY='1',USAR_CLAUDE='0')
    r=subprocess.run(['node','scripts/qa_clean_compositor_e4022.mjs',str(root),'forbidden.mp4','0.5'],
                     cwd=ROOT/'motor4',env=env,timeout=600)
    assert not (root/'forbidden.mp4').exists()
    report=json.loads((root/'e408-preflight-visual.json').read_text())
    rows={x['id']:x for x in report['scenes']}
    assert r.returncode!=0 and not report['ok']
    assert not rows['crop']['failures'],rows['crop']
    assert 'AREA_DE_EVIDENCIA_INSUFICIENTE' in rows['integral']['failures'],rows['integral']
    idx=json.loads((root/'e408-preview-index.json').read_text())
    measured={}
    for row in idx:
        with Image.open(root/row['file']) as f:a=np.asarray(f.convert('RGB')).astype(np.int16)
        cyan=(a[:,:,2]>150)&(a[:,:,1]>95)&(a[:,:,0]<70)
        magenta=(a[:,:,0]>160)&(a[:,:,1]<85)&(a[:,:,2]>100)
        measured.setdefault(row['shot'],[]).append({'cyan_fraction':float(cyan.mean()),'target_fraction':float(magenta.mean())})
    assert len(measured['crop'])==len(measured['integral'])==3
    assert min(x['cyan_fraction'] for x in measured['crop'])>.70,measured
    assert max(x['cyan_fraction'] for x in measured['integral'])<.40,measured
    assert min(x['target_fraction'] for x in measured['crop'])>.002,measured
    assert min(x['target_fraction'] for x in measured['integral'])>.0001,measured
    print('E408 synthetic decoded pixel control: '+json.dumps(measured),flush=True)
    print('E408 synthetic control passed; real media and semantic approval NOT evaluated.',flush=True)
if __name__=='__main__':main()
