import cv2 as c, numpy as np,sys
from pathlib import Path
src=Path(sys.argv[1]);dest=src.name
for i in range(3):
 tiles=[]
 for f in range(i*60+1,i*60+61):
  a=c.imread(str(src/f'{f:03}.png'))
  if a is None:break
  h,w=a.shape[:2];t=c.resize(a[:,int(.20*w):int(.8*w)],(197,184),interpolation=c.INTER_AREA)
  c.putText(t,str(f),(3,19),0,.47,(39,37,3),1,c.LINE_AA);tiles.append(t)
 if len(tiles)==60:c.imwrite(f'work/{dest}_{i}.jpg',np.vstack([np.hstack(tiles[j:j+10]) for j in range(0,60,10)]),[1,92])
