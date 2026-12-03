"""Acquire one reviewed-license candidate for inspection, never auto-approve imagery."""
import base64,hashlib,json,subprocess,os
from pathlib import Path
from io import BytesIO
from PIL import Image,ImageDraw
import requests
ROOT=Path('qa_e403_media')
# Wikimedia returned 429. Do not retry it or switch identities to evade limits.
# These are independent official sources, with public-domain declarations on the pages.
CANDIDATES={
    'nps':{'page':'https://npgallery.nps.gov/AssetDetail/6fc09aec-7fc2-47ed-b8cc-e1b10861dd3e','url':'https://npgallery.nps.gov/GetAsset/6fc09aec-7fc2-47ed-b8cc-e1b10861dd3e/proxyhires','credit':'NPS Video · Acadia B-Roll: Coastal Scenery','license':'Public domain','license_evidence':'Public domain:Full Granting Rights'},
    'usgs':{'page':'https://www.usgs.gov/media/videos/wave-runup-during-tropical-storm-colin-madeira-beach-florida','url':'https://usgs-ocapsv2-public-input-media.s3.us-west-2.amazonaws.com/assets/palladium/production/s3fs-public/atoms/video/runup-USGS-intro.mp4','credit':'USGS · St. Petersburg Coastal and Marine Science Center · 2016','license':'Public domain','license_evidence':'Sources/Usage: Public Domain.'},
}
def main():
    ROOT.mkdir(exist_ok=True)
    case=os.environ['MEDIA_CASE'];r={'publish':False,**CANDIDATES[case],'case':case,'scope':'Contextual sea waves only; not a measured interference experiment','review':'PENDING','errors':[]}
    temp=ROOT/'original.part'
    try:
        with requests.get(r['url'],stream=True,timeout=(10,45),allow_redirects=False,headers={'User-Agent':'CoringaExplica/1.0 (private educational media review; github.com/Heitor2404/coringa-news)'}) as response:
            r['http']=response.status_code
            if response.status_code==429:
                r['retry_after']=response.headers.get('Retry-After');r['review']='RATE_LIMITED_NO_RETRY'
            response.raise_for_status()
            assert response.status_code==200
            n=0
            with temp.open('wb') as f:
                for chunk in response.iter_content(65536):
                    n+=len(chunk)
                    if n>40_000_000:raise ValueError('SOURCE_SIZE_LIMIT')
                    f.write(chunk)
        src=ROOT/'original.mp4';temp.rename(src)
        meta=json.loads(subprocess.check_output(['ffprobe','-v','error','-show_streams','-show_format','-of','json',str(src)]))
        v=next(s for s in meta['streams'] if s['codec_type']=='video');dur=float(meta['format']['duration'])
        assert 15<dur<120 and min(v['width'],v['height'])>=700
        subprocess.run(['ffmpeg','-v','error','-xerror','-i',str(src),'-map','0:v:0','-f','null','-'],check=True)
        times=[round((dur-.5)*i/11,3) for i in range(12)]
        sheet=Image.new('RGB',(900,800),'#111');d=ImageDraw.Draw(sheet)
        for i,t in enumerate(times):
            im=Image.open(BytesIO(subprocess.check_output(['ffmpeg','-v','error','-ss',str(t),'-i',str(src),'-frames:v','1','-f','image2pipe','-vcodec','png','-']))).convert('RGB')
            im.thumbnail((300,174));x=i%3*300;y=i//3*200;sheet.paste(im,(x+(300-im.width)//2,y));d.text((x+6,y+178),f'{t:.2f}s',fill='white')
        jpg=ROOT/'contact.jpg';sheet.save(jpg,quality=85)
        (ROOT/'contact-envelope.json').write_text(json.dumps({'mime':'image/jpeg','base64':base64.b64encode(jpg.read_bytes()).decode()}))
        r.update(bytes=n,sha256=hashlib.sha256(src.read_bytes()).hexdigest(),duration_s=dur,dimensions=[v['width'],v['height']],sample_times=times,decode=True)
    except Exception as exc:
        r['errors'].append(str(exc)[:300]);raise
    finally:
        (ROOT/'acquisition.json').write_text(json.dumps(r,ensure_ascii=False,indent=2))
        temp.unlink(missing_ok=True)
if __name__=='__main__':main()
