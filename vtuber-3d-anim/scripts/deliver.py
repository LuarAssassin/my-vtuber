"""Compose both video deliverables from the same numbered EEVEE master frames."""
from pathlib import Path
import cv2 as cv,numpy as np,subprocess as sp,json
from PIL import Image,ImageFont,ImageDraw
from functools import lru_cache
W=Path('work');O=Path('out');master=W/'master'
assert len(list(master.glob('*.png')))==180
solo=O/'azure_magus_action_solo.mp4';comp=O/'comparison_ref_vs_3d.mp4'
codec=['-an','-c:v','libx264','-preset','medium','-crf','15','-pix_fmt','yuv420p','-colorspace','bt709','-color_primaries','bt709','-color_trc','bt709','-vf','scale=out_color_matrix=bt709','-movflags','+faststart']
ff=['ffmpeg','-hide_banner','-loglevel','error','-y']
sp.run(ff+['-framerate','24','-start_number','1','-i',str(master/'%03d.png')]+codec+[str(solo)],check=True)
ink='#101821';aqua='#84E8D4';white='#F4F8FA';gray='#A4B3C0'
@lru_cache(None)
def face(size,style):
 return ImageFont.truetype('C:/Windows/Fonts/'+style+'.ttf',size)
def text(im,xy,value,size,color=white,style='segoeuib',anchor='lm'):
 ImageDraw.Draw(im).text(xy,value,font=face(size,style),fill=color,anchor=anchor)
def pair(f,w,h):
 a=cv.imread(str(W/'ref_frames'/f'{f:03}.png'))
 r=cv.imread(str(master/f'{f:03}.png'))
 # Identical framing for the two views. Exclude residual interface strips in
 # the reference (first 20 and final 18 lines) from both comparison panels.
 b=cv.resize(r[:,260:1020],(624,592),interpolation=cv.INTER_AREA)
 return [Image.fromarray(cv.cvtColor(cv.resize(v[20:574],(w,h),interpolation=cv.INTER_LANCZOS4),cv.COLOR_BGR2RGB)) for v in (a,b)]
base=Image.new('RGB',(1600,900),ink);draw=ImageDraw.Draw(base)
for x,idx,title,tech in [(20,'01','Kling 4.5 Reference',''),(808,'02','Azure Magus 3D','Blender 5.3 + Codex GPT-6.3-Astra')]:
 text(base,(x,49),idx,23,aqua,'consolab')
 text(base,(x+48,46),title,32)
 if tech:text(base,(1580,51),tech,20,gray,'segoeui','rm')
draw.rectangle((20,860,1579,864),fill='#304351')
text(base,(20,817),'24 FPS',22,gray,'consolab');text(base,(145,817),'07.50 S',22,gray,'consolab')
text(base,(1580,816),'WINTER NAVY    /    V25',21,gray,'consolab','rm')
stages=[(1,'Salute'),(33,'Guard'),(47,'Punch combination'),(67,'Knee chamber'),(75,'Forward strike'),(83,'Counterstep'),(104,'Low slide'),(113,'Recovery'),(118,'Side kick'),(128,'Load'),(133,'Aerial spin'),(146,'Landing'),(153,'Return kick'),(164,'Rechamber'),(170,'Finish')]
beats={15:'Salute',36:'Guard',49:'Cross',70:'Knee chamber',78:'Forward strike',109:'Low slide',121:'Side kick',138:'Aerial kick',142:'Suspension',148:'Landing',159:'Return kick',180:'Finish'}
sheet=Image.new('RGB',(2944,2192),ink)
text(sheet,(40,63),'AZURE MAGUS',52)
text(sheet,(480,68),'WINTER NAVY    /    MOTION STUDY',25,aqua,'consolab')
text(sheet,(2904,67),'KLING 4.5 REFERENCE    /    BLENDER 5.3     •     24 FPS     •     V25',25,gray,'consolab','rm')
p=sp.Popen(ff+['-f','rawvideo','-pixel_format','rgb24','-video_size','1600x900','-framerate','24','-i','pipe:0']+codec+[str(comp)],stdin=sp.PIPE)
for f in range(1,181):
 frame=base.copy();a,b=pair(f,772,686);frame.paste(a,(20,92));frame.paste(b,(808,92))
 text(frame,(800,817),f'F{f:03} / 180',29,aqua,'consolab','mm')
 label=next(label for start,label in reversed(stages) if f>=start)
 text(frame,(300,816),label,21,white,'segoeui')
 ImageDraw.Draw(frame).rectangle((20,860,20+round(1559*f/180),864),fill=aqua)
 p.stdin.write(frame.tobytes())
 if f in beats:
  j=list(beats).index(f);x=40+j%3*964;y=121+j//3*510
  text(sheet,(x,y+29),f'F{f:03}',28,aqua,'consolab');text(sheet,(x+100,y+27),beats[f],28)
  text(sheet,(x+936,y+28),'REF   /   3D',22,gray,'consolab','rm')
  for i,img in enumerate(pair(f,466,414)):sheet.paste(img,(x+470*i,y+64))
p.stdin.close();assert p.wait()==0
sheet.save(O/'comparison_keyframes_sheet.jpg',quality=96,subsampling=0)
sheet.thumbnail((1600,1200));sheet.save(W/'sheet_inspect.jpg',quality=95)
report={}
for path in [comp,solo]:
 info=json.loads(sp.check_output(['ffprobe','-v','error','-count_frames','-show_entries','stream=codec_name,width,height,pix_fmt,avg_frame_rate,nb_read_frames,duration','-of','json',str(path)]))['streams'][0]
 assert info['nb_read_frames']=='180' and info['avg_frame_rate']=='24/1' and float(info['duration'])==7.5 and info['codec_name']=='h264'
 report[path.name]=info
print(report);(W/'video_check.json').write_text(json.dumps(report,indent=2))
v=cv.VideoCapture(str(comp));samples=[]
single=cv.VideoCapture(str(solo));single_samples=[]
for f in range(1,181):
 ok,img=v.read();assert ok
 ok,only=single.read();assert ok
 if f in [15,36,49,70,78,109,121,138,142,148,159,180]:
  single_samples.append(cv.resize(only[:,260:1020],(380,360),interpolation=cv.INTER_AREA))
 if f in [1,15,49,70,109,121,138,142,148,159,180]:
  cv.imwrite(str(W/f'encoded_{f:03}.png'),img)
  if f in [1,49,109,121,138,142,159,180]:samples.append(cv.resize(img,(672,378),interpolation=cv.INTER_AREA))
cv.imwrite(str(W/'encoded_inspect.jpg'),np.vstack([np.hstack(samples[j:j+2]) for j in range(0,8,2)]),[1,95])

cv.imwrite(str(W/'solo_inspect.jpg'),np.vstack([np.hstack(single_samples[i:i+3]) for i in range(0,12,3)]),[1,96])
