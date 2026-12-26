from pathlib import Path
from PIL import Image,ImageFont,ImageDraw
import sys,json,shutil
from score import POSES
v=int(sys.argv[1]);w=Path(f'work/v{v:02}')
def font(s,b=False):return ImageFont.truetype('C:/Windows/Fonts/msyh'+('bd' if b else '')+'.ttc',s)
ink='#12191f';gold='#efbe82';white='#f5ede0';blue='#a0bcc7'
dx=520;dy=585;gap=20;top=124;h=dy+85;wid=(dx*2+gap)*3+gap
im=Image.new('RGB',(wid,h*4+top+gap),ink);d=ImageDraw.Draw(im)
d.text((gap,18),'咏春拳    /    WING CHUN',white,font(51,True));d.text((wid-gap,27),'咏春   •   WINTER NAVY     /     24 FPS     /     08.50 s',gold,font(32),anchor='ra')
d.text((gap,84),'十二式动作分解     /     FRONT  ¾    +    PROFILE                                           AZURE MAGUS     •     MOTION STUDY',blue,font(22))
for i,(f,cn,en) in enumerate(POSES):
 x=gap+i%3*(dx*2+gap);y=top+i//3*h
 for j,view in enumerate(['Hero','Profile']):
  a=Image.open(w/f'{view}{f:03}.png');im.paste(a.resize((dx-2,dy),Image.Resampling.LANCZOS),(x+j*dx,y))
 d.text((x,y+dy+9),f'{i+1:02}    {cn}',gold,font(32,True));d.text((x+347,y+dy+11),en.upper(),white,font(29,True));d.text((x+dx*2-5,y+dy+11),f'F {f:03}',blue,font(28),anchor='ra')
im.save(w/'sheet.jpg',quality=95,subsampling=0);shutil.copyfile(w/'sheet.jpg','out/wingchun_keyframes_sheet.jpg')
im.thumbnail((1600,1600));im.save(w/'review.jpg',quality=94)
r=json.loads((w/'audit.json').read_text());t=json.loads((w/'trajectory.json').read_text())
print({k:r[k] for k in ['ground_mm','collision_frames','triangle_pairs','sign_flips','peaks','airborne']})
print('bend',sorted([(round(d['hands'][a]['bend'],1),d['frame'],a) for d in t for a in 'LR'],reverse=True)[:8])
print('contact',[(x['f'],x.get('torso'),x.get('cross')) for x in r['frames'] if x.get('torso') or x.get('cross')][:45]);print('hits',[(x['f'],x['pairs']) for x in r['frames'] if x['pairs']][:15])
