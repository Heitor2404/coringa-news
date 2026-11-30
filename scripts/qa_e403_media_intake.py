"""Acquire one reviewed-license candidate for inspection, never auto-approve imagery."""
import base64,hashlib,json,subprocess
from pathlib import Path
from io import BytesIO
from PIL import Image,ImageDraw
import requests
ROOT=Path('qa_e403_media')
PAGE='https://commons.wikimedia.org/wiki/File:Overhead_view_of_waves_on_the_shore.webm'
URL='https://upload.wikimedia.org/wikipedia/commons/c/c7/Overhead_view_of_waves_on_the_shore.webm'
def main():
    ROOT.mkdir(exist_ok=True)
    r={'publish':False,'page':PAGE,'url':URL,'credit':'MGA Photography · Manly Beach, Sydney','license':'CC BY 3.0','license_url':'https://creativecommons.org/licenses/by/3.0/','scope':'Contextual sea waves only; not a measured interference experiment','review':'PENDING','errors':[]}
    temp=ROOT/'original.part'
    try:
        with requests.get(URL,stream=True,timeout=(10,45),allow_redirects=False,headers={'User-Agent':'CoringaExplica/1.0 (private educational media review; github.com/Heitor2404/coringa-news)'}) as response:
            r['http']=response.status_code
            response.raise_for_status()
            assert response.status_code==200
            n=0
            with temp.open('wb') as f:
                for chunk in response.iter_content(65536):
                    n+=len(chunk)
                    if n>40_000_000:raise ValueError('SOURCE_SIZE_LIMIT')
                    f.write(chunk)
        src=ROOT/'original.webm';temp.rename(src)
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
