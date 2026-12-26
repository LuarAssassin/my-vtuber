"""Verify published GLB and the untouched source payload independently of Blender."""
import json,struct,hashlib
from pathlib import Path
import numpy as np
def glb(file):
 raw=Path(file).read_bytes()
 size=struct.unpack_from('<I',raw,12)[0]
 return json.loads(raw[20:20+size]),raw[28+size:]
orig,src=glb('../vtuber-3d-vroid/blender/azure_magus_vroid_navy.glb')
doc,buf=glb('out/azure_magus_wingchun.glb')
assert buf.startswith(src)
for key in ('images','textures','materials','samplers'):
 assert doc.get(key)==orig.get(key)
def array(i):
 a=doc['accessors'][i];v=doc['bufferViews'][a['bufferView']]
 return np.frombuffer(buf,offset=v.get('byteOffset',0)+a.get('byteOffset',0),count=a['count']*dict(VEC3=3,VEC4=4,SCALAR=1)[a['type']],dtype={5126:'<f4',5121:'u1'}[a['componentType']]).reshape(a['count'],-1)
skin=doc['skins'][0];palette=[doc['nodes'][i]['name'] for i in skin['joints']]
hip=palette.index('J_Bip_C_Hips')
assert len(doc['meshes'])==len(orig['meshes'])
waist={};animated=[];dots=[]
for node in doc['nodes']:
 if 'mesh' not in node:continue
 name=node['name'];idx=node['mesh'];original=orig['meshes'][idx];mesh=doc['meshes'][idx]
 if name in ['Atelier_Ivory','Atelier_Cuff','Atelier_Midnight','Atelier_Silver']:
  for pa,pb in zip(mesh['primitives'],original['primitives']):
   a=pa['attributes'];i=pb['attributes']['POSITION']
   before=array(i);after=array(a['POSITION']);u=np.clip((abs(before[:,0])-.318)/.19,0,1)
   assert np.allclose(before[:,:2],after[:,:2]) and np.allclose(after[:,2],before[:,2]+.029*u*u*(3-2*u))
   a['POSITION']=i
 if name not in ['Atelier_Serge','Atelier_Hem','Atelier_Midnight']:
  assert original==mesh;continue
 p=mesh['primitives'][0]['attributes'];z=array(p['POSITION'])[:,1]
 w=array(p['WEIGHTS_0']);j=array(p['JOINTS_0'])
 assert abs(w.sum(1)-1).max()<1.e-5
 if name!='Atelier_Hem':
  pins=z>.935 if name=='Atelier_Serge' else z<=.94
  assert pins.any() and ((j==hip)*w).sum(1)[pins].min()>.99999
  waist[name]=int(sum(pins))
 for k in ['JOINTS_0','WEIGHTS_0']:p[k]=original['primitives'][0]['attributes'][k]
 assert original==mesh
clip,=doc['animations']
for c in clip['channels']:
 if c['target']['path']!='rotation':continue
 name=doc['nodes'][c['target']['node']]['name']
 q=array(clip['samplers'][c['sampler']]['output'])
 dots.extend((q[1:]*q[:-1]).sum(1))
 if name.startswith('Skirt_'):
  assert len(q)==205 and np.ptp(q,axis=0).max()>.001
  animated.append(name)
assert min(dots)>=0 and len(set(animated))==12
report=dict(pinned_vertices=waist,panels=animated,min_rotation_dot=float(min(dots)),original_binary_bytes=len(src),unchanged_materials=len(doc['materials']),unchanged_images=len(doc['images']))
print(report);Path('work/asset_validation.json').write_text(json.dumps(report,indent=2))