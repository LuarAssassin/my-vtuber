from PIL import Image,ImageDraw
import json,struct,numpy as np
from pathlib import Path
g=json.load(open('work/base.json'));data=Path('work/base.glb').read_bytes();data=data[28+struct.unpack_from('<I',data,12)[0]:]
def acc(i):
 a=g['accessors'][i];v=g['bufferViews'][a['bufferView']];return np.frombuffer(data,'<f4',a['count']*3,v.get('byteOffset',0)+a.get('byteOffset',0)).reshape((-1,3))
if __name__=='__main__':
 for m in g['meshes']:
  print(m['name'],m.get('extras',{}),m['primitives'][0].get('extras'))
  for p in m['primitives']:
   a=acc(p['attributes']['POSITION']);ix=np.unique(np.frombuffer(data,'<u2' if g['accessors'][p['indices']]['componentType']==5123 else '<u4',g['accessors'][p['indices']]['count'],g['bufferViews'][g['accessors'][p['indices']]['bufferView']].get('byteOffset',0)+g['accessors'][p['indices']].get('byteOffset',0)));a=a[ix]
   i=p['material'];t=g['materials'][i];print(i,t['name'],t['pbrMetallicRoughness'].get('baseColorTexture'),t.get('alphaMode'),a.min(0).round(4),a.max(0).round(4))
 print([(i,t['source']) for i,t in enumerate(g['textures'])])
 for n in g['nodes']:
  if 'mesh' in n:print(n)
 for k,f in enumerate(['../assets/master/master_ivory.jpg','../assets/master/master_navy.jpg','../vtuber-3d/refs/turnaround_3view.jpg','base/_thumbs/AvatarSample_A.png']):
  a=Image.open(f);print(f,a.size);a.thumbnail((1050,860));a.save('work/ref%d.png'%k)
 sheet=Image.new('RGB',(1200,5*186),'#81919d');d=ImageDraw.Draw(sheet)
 for i in range(len(g['images'])):
  a=Image.open(f'work/{i}.png').convert('RGBA');x=i%6*200;y=i//6*186;d.text((x,y),str(i)+'  '+str(a.size)+'  '+str(a.getextrema()[-1]));a.thumbnail((195,164));sheet.paste(a,(x,y+18),a)
 sheet.save('work/textures.png')
