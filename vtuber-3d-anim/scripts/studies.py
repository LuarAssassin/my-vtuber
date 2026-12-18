"""Render two numbered comparison studies from trial frames or the final masters."""
from pathlib import Path
import shutil,sys,cv2 as cv,numpy as np
from PIL import Image,ImageDraw,ImageFont
beats={15:'Salute',36:'Guard',49:'Cross',70:'Knee chamber',78:'Forward strike',109:'Low slide',121:'Side kick',138:'Aerial kick',142:'Suspension',148:'Landing',159:'Return kick',180:'Finish'}
def make(label,frames,title,output,size):
 w=size;h=round(w*554/624);gap=round(w*.06);head=round(w*.21);bar=round(w*.14);cw=2*w+gap+4
 ink='#101821';aqua='#84E8D4';white='#F4F8FA';gray='#A4B3C0'
 sheet=Image.new('RGB',(3*cw+gap,head+((len(frames)+2)//3)*(h+bar)+gap),ink)
 def text(x,y,t,sz,color,anchor='lm'):
  ImageDraw.Draw(sheet).text((x,y),t,font=ImageFont.truetype('C:/Windows/Fonts/consolab.ttf',round(sz*w)),fill=color,anchor=anchor)
 text(gap,head*.55,'AZURE MAGUS    /    '+title,.081,white)
 text(sheet.width-gap,head*.55,'WINTER NAVY    /    24 FPS    /    '+label.upper(),.056,gray,'rm')
 for i,f in enumerate(frames):
  x=gap+cw*(i%3);y=head+(bar+h)*(i//3);file=f'{f:03}.png'
  text(x,y+bar*.5,f'F{f:03}',.061,aqua);text(x+round(.2*w),y+bar*.5,beats.get(f,''),.057,white)
  text(x+2*w+4,y+bar*.5,'REF  /  3D',.048,gray,'rm')
  a=cv.imread('work/ref_frames/'+file);v=cv.imread(str(master/file))
  if v.shape[1]==1280:v=v[:,260:1020]
  for j,img in enumerate([a,v]):
   img=cv.resize(img,(624,592),interpolation=cv.INTER_AREA)[20:574]
   img=cv.resize(img,(w,h),interpolation=cv.INTER_LANCZOS4)
   sheet.paste(Image.fromarray(img[:,:,::-1]),(x+j*(w+4),y+bar))
 sheet.save(dest/output,quality=96,subsampling=0)
 sheet.thumbnail((1440,1690));sheet.save(folder/('check_'+output),quality=94,subsampling=0)
if __name__=='__main__':
 tag='v'+sys.argv[1];folder=Path('work')/tag;final='final' in sys.argv
 master=Path('work/master') if final else folder;dest=Path('out') if final else folder
 make(tag,list(beats),'MOTION STUDY','comparison_keyframes_sheet.jpg',466 if final else 312)
 make(tag,list(range(130,166,2)),'SPIN AND RECOVERY   /   02 FRAME STEP','spin_transition_strip.jpg',390 if final else 312)
 for file in Path('scripts').glob('*.py'):shutil.copy2(file,folder/file.name)