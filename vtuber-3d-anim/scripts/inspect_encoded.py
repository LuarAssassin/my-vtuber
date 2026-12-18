"""Decode both deliveries completely. Produce frame-indexed crops for manual review."""
import cv2 as cv,numpy as np,json
from pathlib import Path
w=Path('work');out=Path('out')
videos=[cv.VideoCapture(str(out/name)) for name in ('azure_magus_action_solo.mp4','comparison_ref_vs_3d.mp4')]
rows=[];tiles=[];wide=[];detail=[]
for i in range(1,181):
 (ok,s),(ok2,c)=[v.read() for v in videos]
 assert ok and ok2 and s.shape[:2]==(720,1280) and c.shape[:2]==(900,1600)
 master=cv.imread(str(w/'master'/f'{i:03}.png'))
 ref=cv.imread(str(w/'ref_frames'/f'{i:03}.png'))
 source=cv.resize(master[:,260:1020],(624,592),interpolation=cv.INTER_AREA)
 values=[cv.PSNR(master,s)]
 for a,x in [(ref,20),(source,808)]:
  actual=c[92:778,x:x+772]
  expected=cv.resize(a[20:574],(772,686),interpolation=cv.INTER_LANCZOS4)
  values.append(cv.PSNR(expected,actual))
 rows.append(values)
 crop=s[:,260:1020]
 tile=cv.resize(crop,(209,198),interpolation=cv.INTER_AREA)
 cv.putText(tile,f'{i:03}',(4,17),cv.FONT_HERSHEY_SIMPLEX,.46,(50,50,50),1,cv.LINE_AA);tiles.append(tile)
 if i in (70,109,121,138,142,148,159):
  cy={70:405,109:557,121:375,138:327,142:340,148:504,159:366}[i]
  clip=crop[cy-140:cy+140,115:645].copy()
  cv.putText(clip,f'F{i:03}',(8,24),cv.FONT_HERSHEY_SIMPLEX,.55,(50,50,50),1,cv.LINE_AA)
  detail.append(clip)
 if 130<=i<=165:
  wide.append(cv.resize(c[92:778,808:1580],(274,244),interpolation=cv.INTER_AREA))
assert not any(v.read()[0] for v in videos)
for v in videos:v.release()
for i in range(3):
 start=i*60;cv.imwrite(str(w/f'solo_all_{i}.jpg'),np.vstack([np.hstack(tiles[j:j+10]) for j in range(start,start+60,10)]),[1,94])
cv.imwrite(str(w/'spin_all.jpg'),np.vstack([np.hstack(wide[j:j+6]) for j in range(0,36,6)]),[1,96])
detail.append(np.full_like(detail[0],36))
cv.imwrite(str(w/'skirt_close.jpg'),np.vstack([np.hstack(detail[j:j+2]) for j in range(0,8,2)]),[1,97])
report={'order':['solo','comparison_reference','comparison_render'],'min_psnr_db':np.min(rows,axis=0).round(3).tolist(),'decoded_pairs':len(rows)}
print(report);(w/'encoded_check.json').write_text(json.dumps(report,indent=1))
assert min(report['min_psnr_db'])>27