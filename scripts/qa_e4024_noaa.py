"""Acquire exactly one official contextual source before any editorial insertion.
This footage is not evidence of pulse interference."""
import base64,hashlib,json,subprocess
from pathlib import Path
from io import BytesIO
from PIL import Image,ImageDraw
import requests
ROOT=Path('qa_e4024')
URL='https://oceanexplorer.noaa.gov/wp-content/uploads/2012/09/072121-highseas-1920x1080-1.mp4'
PAGE='https://oceanexplorer.noaa.gov/ocean-fact/waves/'
CREDIT='NOAA Ocean Exploration, 2021 North Atlantic Stepping Stones: New England and Corner Rise Seamounts'
LIMIT=12_000_000

def main():
    ROOT.mkdir(exist_ok=True)
    report={'publish':False,'url':URL,'page':PAGE,'credit':CREDIT,'scope':'Context of rough ocean waves; not evidence of constructive/destructive interference.','review':'PENDING','license_note':'NOAA FAQ public domain unless noted; retain original credit.','errors':[]}
    try:
        temp=ROOT/'source.part'
        with requests.get(URL,stream=True,timeout=(10,35),allow_redirects=False) as resp:
            report['http']=resp.status_code
            if resp.status_code!=200:raise ValueError('SOURCE_HTTP_'+str(resp.status_code))
            n=0
            with temp.open('wb') as f:
                for b in resp.iter_content(65536):
                    n+=len(b)
                    if n>LIMIT:raise ValueError('SOURCE_SIZE')
                    f.write(b)
        assert n>1000
        meta=json.loads(subprocess.check_output(['ffprobe','-v','error','-show_streams','-show_format','-of','json',str(temp)]))
        v=next(s for s in meta['streams'] if s['codec_type']=='video')
        dur=float(meta['format']['duration'])
        assert 3<=dur<=180 and v['width']>=640 and v['height']>=360
        subprocess.run(['ffmpeg','-v','error','-xerror','-i',str(temp),'-map','0:v:0','-f','null','-'],check=True)
        src=ROOT/'noaa-original.mp4';temp.rename(src)
        report.update(bytes=n,sha256=hashlib.sha256(src.read_bytes()).hexdigest(),duration_s=dur,dimensions=[v['width'],v['height']],codec=v['codec_name'],decode=True)
        sheet=Image.new('RGB',(900,600),'#111');d=ImageDraw.Draw(sheet)
        times=[round((dur-.25)*i/8,3) for i in range(9)]
        for i,t in enumerate(times):
            im=Image.open(BytesIO(subprocess.check_output(['ffmpeg','-v','error','-ss',str(t),'-i',str(src),'-frames:v','1','-f','image2pipe','-vcodec','png','-']))).convert('RGB')
            im.thumbnail((300,174));x=i%3*300;y=i//3*200
            sheet.paste(im,(x+(300-im.width)//2,y));d.text((x+6,y+178),f'{t:.2f}s',fill='white')
        contact=ROOT/'contact.jpg';sheet.save(contact,quality=84)
        # Text-safe envelope permits visual inspection via the connected GitHub text reader.
        (ROOT/'contact-envelope.json').write_text(json.dumps({'mime':'image/jpeg','base64':base64.b64encode(contact.read_bytes()).decode(),'sha256':hashlib.sha256(contact.read_bytes()).hexdigest()}))
        report['sample_times']=times
    except Exception as e:
        report['errors'].append(type(e).__name__+': '+str(e)[:300]);raise
    finally:
        (ROOT/'acquisition.json').write_text(json.dumps(report,ensure_ascii=False,indent=2))
        (ROOT/'source.part').unlink(missing_ok=True)
if __name__=='__main__':main()
