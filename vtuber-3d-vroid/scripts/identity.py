"""Crop only, without retouching. Match pupil spacing to about 200 pixels."""
from pathlib import Path
from PIL import Image, ImageFont, ImageDraw
import sys
root=Path('qa')
last=root/('pass-'+sys.argv[1])
sheet=Image.new('RGB',(1200,376),'#17253a')
draw=ImageDraw.Draw(sheet)
font=ImageFont.truetype('C:/Windows/Fonts/segoeuib.ttf',18)
for col,(file,cx,cy,pd,label) in enumerate([
 ('../assets/master/master_ivory.jpg',432,336,103,'LOCKED   /   IVORY'),
 (root/'pass-08/qa_vroid_macro.png',300,347,196,'08   /   BASELINE'),
 (last/'qa_vroid_macro.png',300,346,196,sys.argv[1]+'   /   STUDIO')]):
 im=Image.open(file).convert('RGB')
 draw.text((col*400+14,5),label,font=font,fill='#deebfa')
 rect=(cx-pd,cy-pd*.40,cx+pd,cy+pd*1.32)
 tile=im.resize((400,344),Image.Resampling.LANCZOS,box=rect)
 sheet.paste(tile,(400*col,32))
sheet.save(last/'identity.png')

