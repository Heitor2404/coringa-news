"""Archive/revalidate exact original SVG, full-frame MP4 and private receipt.
This does NOT attach the diagnostic semantic result to a factual obligation."""
import json,shutil
from pathlib import Path
from scripts import e432_animar as D
from scripts.media_contract_e418 import digest

RUN=50169036194
TAG='review-e437-vector-assets-50169036194-1'
HASHES={1:'4aef0081602f80e7c64852634470991cc575e1a5a3719231f3c4252dbb1e159d',2:'7c88a9862690f363e1989fdb569d213b31598fa260d3f5344dc8078d5dfb8218'}

def entry(mode,proof):
    c=D.candidate(mode)
    return {'clean_layout':'E402_REFERENCE_NATIVE_PRIVATE','reference_sha256':HASHES[mode],'frames':168,
            'source':c['pagina'],'vector_receipt':proof,'external_origin':{
              'original_sha256':c['sha256'],'url':c['url'],'page':c['pagina'],'author':c['autor_integral'],
              'license':c['licenca'],'license_url':c['licenca_url'],'rights_status':'PENDING_INDIVIDUAL_AUDIT'}}

def check(folder,mode):
    folder=Path(folder);c=D.candidate(mode)
    svg=folder/f'mode{mode}.svg';video=folder/f'mode{mode}.mp4';receipt=folder/f'mode{mode}-proof.json'
    if digest(svg)!=c['sha256'] or digest(video)!=HASHES[mode]:raise ValueError('E437_PINNED_BYTES')
    D.source(svg,mode)
    e=entry(mode,json.loads(receipt.read_text()))
    q=D.revalidate_vector(video,e)
    if q['sha256']!=HASHES[mode]:raise ValueError('E437_VIDEO_BINDING')
    return q

def prepare(sources,renders,out):
    sources,renders,out=map(Path,(sources,renders,out));out.mkdir(parents=True,exist_ok=False)
    rows=[]
    for mode in (1,2):
        name=f'Pumped_Storage_Hydroelectric_Power_Plant_0{mode}-ja.svg'
        src,=sources.rglob(name)
        proof,=(renders/str(mode)).glob('portrait-*.json')
        for a,b in ((src,out/f'mode{mode}.svg'),(renders/f'mode{mode}.mp4',out/f'mode{mode}.mp4'),(proof,out/f'mode{mode}-proof.json')):
            shutil.copyfile(a,b)
        q=check(out,mode)
        rows.append({'mode':mode,'video_sha256':q['sha256'],'source_sha256':q['source_sha256'],'layout':q['layout']})
    (out/'bundle.json').write_text(json.dumps({'source_run':RUN,'publish':False,'coverage_credit':False,'rows':rows},indent=2))
    print('E437_VECTOR_BUNDLE',json.dumps(rows),flush=True)

if __name__=='__main__':
    import sys
    prepare(*sys.argv[1:])
