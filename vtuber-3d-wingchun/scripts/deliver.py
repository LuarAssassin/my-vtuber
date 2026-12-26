"""Encode the two synchronised films from the same two PNG sequences; inspect decoded samples."""
from pathlib import Path
from PIL import Image,ImageFont,ImageDraw
from subprocess import run,check_output
import json,shutil,sys,numpy as np
from score import POSES
out=Path('out');work=Path('work')
def frames(s):return ['-framerate','24','-start_number','1','-i',str(work/s/'%03d.png')]
def encode(name,inputs):
 file=out/(name+'.mp4')
 run(['ffmpeg','-loglevel','error','-y',*inputs,'-frames:v','204','-an','-c:v','libx264','-preset','medium','-crf','15','-pix_fmt','yuv420p','-movflags','+faststart','-colorspace','bt709','-color_trc','bt709','-color_primaries','bt709',str(file)],check=True)
 info=json.loads(check_output(['ffprobe','-loglevel','error','-count_frames','-show_entries','stream=codec_name,width,height,avg_frame_rate,duration,nb_read_frames,pix_fmt','-of','json',str(file)]))['streams'][0]
 assert info['nb_read_frames']=='204' and info['avg_frame_rate']=='24/1' and float(info['duration'])==8.5 and info['codec_name']=='h264'
 print(name,info)
 return info
def master():
 for v in ['Hero','Profile']:
  for f in range(1,205):
   with Image.open(work/v/f'{f:03}.png') as im:
    assert im.size==((1920,1080) if v=='Hero' else (960,1080));im.verify()
 profiles={}
 profiles['hero']=encode('wingchun_hero',frames('Hero')+['-vf','scale=out_color_matrix=bt709'])
 shutil.copyfile(out/'wingchun_hero.mp4',out/'wingchun_hero_1080p.mp4')
 profiles['dual']=encode('wingchun_multiangle',frames('Hero')+frames('Profile')+['-filter_complex','[0:v]crop=960:1080:480:0[a];[a][1:v]hstack=inputs=2,scale=1600:900:flags=lanczos:out_color_matrix=bt709,setsar=1,drawbox=x=798:y=0:w=4:h=900:color=0x111924:t=fill'])
 (work/'video.json').write_text(json.dumps(profiles,indent=2))
def font(s,b=False):return ImageFont.truetype('C:/Windows/Fonts/msyh'+('bd' if b else '')+'.ttc',s)
ink='#101820';gold='#efbc7b';white='#fff5e8';blue='#a3b9ca'
def strip():
 cw,ch,gap=810,374,15
 im=Image.new('RGB',(5*(cw+gap)+gap,7*(ch+gap)+244),ink);d=ImageDraw.Draw(im)
 for i,f in enumerate([*range(69,119,2),*range(153,172,2)]):
  x=gap+(cw+gap)*(i%5);y=110+(i//5)*(ch+gap)+(110 if i>=25 else 0)
  if i in [0,25]:
   d.text((gap,y-89),'日字连环冲拳    /    CHAIN PUNCHES' if i==0 else '寸劲    /    ONE-INCH PUNCH',white,font(48,True))
   d.text((im.width-gap,y-73),'FRONT  ¾    +    PROFILE       •       2 FRAMES / STEP       •       24 FPS',gold,font(32),anchor='ra')
  for j,v in enumerate(['Hero','Profile']):
   with Image.open(work/v/f'{f:03}.png') as src:
    left=688 if j==0 else 221
    image=src.crop((left,22,left+715,585)).resize((404,318),Image.Resampling.LANCZOS)
    im.paste(image,(x+j*406,y))
  d.text((x+4,y+324),f'F {f:03}',gold,font(28,True))
  labels={73:'L',75:'L',81:'R',87:'L',89:'L',95:'R',101:'L',103:'L',109:'R',117:'R  /  POWER',159:'COIL',161:'COIL',165:'IMPACT',167:'IMPACT'}
  if f in labels:d.text((x+cw-5,y+324),labels[f],blue,font(28,True),anchor='ra')
 im.save(out/'wingchun_chain_punch_strip.jpg',quality=96,subsampling=0)
 im.thumbnail((1950,1600));im.save(work/'strip_review.jpg',quality=94)
def decode():
 selection=[1,15,32,43,53,63,74,77,81,116,124,132,136,143,159,165,185,198,204]
 for tag in ['hero','multiangle']:
  folder=work/('decoded_'+tag);folder.mkdir(exist_ok=True)
  run(['ffmpeg','-loglevel','error','-y','-i',str(out/f'wingchun_{tag}.mp4'),'-vf','select='+ '+'.join('eq(n\\,'+str(i-1)+')' for i in selection),'-fps_mode','vfr',str(folder/'%02d.png')],check=True)
  checks=[];w=456 if tag=='hero' else 512;h=int(w*9/16)
  im=Image.new('RGB',(w*4,5*(h+28)),ink);d=ImageDraw.Draw(im)
  for i,f in enumerate(selection):
   dec=Image.open(folder/f'{i+1:02}.png').convert('RGB')
   orig=Image.open(work/'Hero'/f'{f:03}.png').convert('RGB')
   if tag=='multiangle':
    pair=Image.new('RGB',(1920,1080));pair.paste(orig.crop((480,0,1440,1080)));pair.paste(Image.open(work/'Profile'/f'{f:03}.png'),(960,0))
    orig=pair.resize((1600,900),Image.Resampling.LANCZOS)
   err=np.abs(np.asarray(dec,dtype=float)-np.asarray(orig,dtype=float))
   checks.append((f,float(err.mean()),*[float(a.mean()) for a in np.split(err,2,axis=1)]))
   x=i%4*w;y=i//4*(h+28)
   im.paste(dec.resize((w,h),Image.Resampling.LANCZOS),(x,y));d.text((x+5,y+h+1),f'F {f:03}',gold,font(17))
  im.save(work/f'{tag}_decoded.jpg',quality=95)
  print(tag,'max mean pixel error by half',np.max(np.array(checks)[:,1:],axis=0))
  assert np.max(np.array(checks)[:,1:])<6
  (folder/'checks.json').write_text(json.dumps(checks,indent=1))
if __name__=='__main__':master();strip();decode()
