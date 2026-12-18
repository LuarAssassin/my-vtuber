from pathlib import Path
import sys,cv2 as c,numpy as np,json,shutil
tag=f'v{int(sys.argv[1]):02}';w=Path('work');p=w/tag
tiles=[]
for path in sorted(p.glob('*.png')):
 f=path.stem
 a=c.imread(str(w/'ref_frames'/path.name));b=c.imread(str(path))
 t=np.hstack([c.resize(a,(196,186),interpolation=c.INTER_AREA),c.resize(b,(196,186),interpolation=c.INTER_AREA)])
 t[:7,:196]=(34,25,19)
 t=c.copyMakeBorder(t,3,3,3,3,c.BORDER_CONSTANT,value=(34,25,19))
 c.putText(t,'F'+f,(8,24),0,.48,(255,246,168),1,c.LINE_AA);tiles.append(t)
sheet=np.vstack([np.hstack(tiles[i:i+4]) for i in range(0,len(tiles),4)])
c.imwrite(str(w/f'compare_{tag}_sheet.jpg'),sheet,[1,95])
data=json.loads((p/'trajectory.json').read_text())
print('stance residual > 0.5mm',[(r['frame'],side,r[side][0]) for r in data for side in 'LR' if not r[side][1] and abs(r[side][0])>.05])
print('hips jumps',[(r['frame'],round(r['hips'][2]-l['hips'][2],1)) for l,r in zip(data,data[1:]) if abs(r['hips'][2]-l['hips'][2])>15])
for file in Path('scripts').glob('*.py'):shutil.copy2(file,p/file.name)

