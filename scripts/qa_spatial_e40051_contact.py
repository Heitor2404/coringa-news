from pathlib import Path
from PIL import Image,ImageDraw
root=Path('qa_spatial_e40051')
files=sorted((root/'preflight').glob('*.png'))
if files:
    w,h=180,342
    sheet=Image.new('RGB',(w*4,h*((len(files)+3)//4)),'#111')
    d=ImageDraw.Draw(sheet)
    for i,p in enumerate(files):
        im=Image.open(p).convert('RGB');im.thumbnail((180,320));x=i%4*w;y=i//4*h
        sheet.paste(im,(x,y));d.text((x+3,y+320),p.stem,fill='white')
    sheet.save(root/'preflight-contact.jpg',quality=84)
