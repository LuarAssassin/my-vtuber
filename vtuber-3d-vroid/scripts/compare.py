"""Review-only scaled sheets beside unaltered locked references."""
from pathlib import Path
from PIL import Image, ImageOps
import sys
out=Path('qa')/('pass-'+sys.argv[1])
refs=[Image.open(p) for p in ('../assets/master/master_ivory.jpg','../assets/master/master_navy.jpg','../vtuber-3d/refs/turnaround_3view.jpg')]
for name,width in [('macro',1250),('acceptance',1050),('turnaround',1080),('navy_detail',1000),('studio_live',1000)]:
    a=Image.open(out/('qa_vroid_'+name+'.png'))
    a.thumbnail((width,1050),Image.Resampling.LANCZOS)
    h=a.height
    refw=min(480,int(h*.76))
    canvas=Image.new('RGB',(a.width+refw+6,h),'#111e32')
    canvas.paste(a,(0,0))
    x=a.width+6
    ht=round(refw*9/16)
    for j,ref in enumerate(refs[:2]):
        sample=ref.crop((204,76,660,532)) if name=='macro' else ref
        w=refw//2
        tile=ImageOps.contain(sample,(w,h-ht),Image.Resampling.LANCZOS)
        canvas.paste(tile,(x+j*w+(w-tile.width)//2,0))
    tile=ImageOps.contain(refs[2],(refw,ht),Image.Resampling.LANCZOS)
    canvas.paste(tile,(x,h-ht))
    gap=h-ht-min(round(refw*.5*(1 if name=='macro' else 4/3)),h-ht)
    if gap>100:
        ref=refs[0].crop((290,282,574,453))
        tile=ImageOps.contain(ref,(refw,gap),Image.Resampling.LANCZOS)
        canvas.paste(tile,(x+(refw-tile.width)//2,h-ht-gap))
    canvas.save('work/review-'+name+'.jpg',quality=95,subsampling=0)
