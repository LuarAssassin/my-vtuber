import cv2 as c,numpy as np
v=c.VideoCapture('ref/ref_clean_24fps.mp4')
frames=[]
for f in range(1,181):
 ok,a=v.read(); assert ok
 c.imwrite(f'work/ref_frames/{f:03}.png',a)
 t=c.resize(a,(208,197),interpolation=c.INTER_AREA)
 c.putText(t,str(f),(5,18),0,.52,(255,240,0),1,c.LINE_AA);frames.append(t)
for i in range(3):
 c.imwrite(f'work/seq{i}.jpg',np.vstack([np.hstack(frames[r:r+8]) for r in range(i*60,(i+1)*60-4,8)]+[np.hstack(frames[i*60+56:i*60+60]+[t*0]*4)]))
