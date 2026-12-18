"""Compare every triangle corner after the VRM 0 to 1 half turn. Include all 56 displacements."""
import numpy as np,struct,json
from pathlib import Path
from sculpt import sculpt
def load(file):
 d=Path(file).read_bytes();n=struct.unpack_from('<I',d,12)[0];g=json.loads(d[20:20+n]);base=28+n
 def acc(i):
  a=g['accessors'][i];sz={'VEC3':3,'VEC2':2,'SCALAR':1}[a['type']]
  def read(view,typ,rows,cols):
   v=g['bufferViews'][view['bufferView']]
   return np.frombuffer(d,{5126:'<f4',5123:'<u2',5125:'<u4',5121:'u1'}[typ],rows*cols,base+v.get('byteOffset',0)+view.get('byteOffset',0)).reshape((-1,cols))
  data=read(a,a['componentType'],a['count'],sz) if 'bufferView' in a else np.zeros((a['count'],sz),'f')
  if 'sparse' in a:
   sp=a['sparse'];ids=read(sp['indices'],sp['indices']['componentType'],sp['count'],1)
   data=data.copy();data[ids.ravel()]=read(sp['values'],a['componentType'],sp['count'],sz)
  return data
 mesh=g['meshes'][next(o['mesh'] for o in g['nodes'] if o['name']=='Face')]
 blocks=[];kinds=[]
 for p in mesh['primitives']:
  idx=acc(p['indices']).ravel()
  kinds.append(np.full(len(idx),p["material"]))
  blocks.append(np.hstack([acc(p['attributes']['POSITION'])[idx],acc(p['attributes']['TEXCOORD_0'])[idx]]+[acc(t['POSITION'])[idx] for t in p['targets']]))
 names=mesh.get('extras',mesh['primitives'][0].get('extras',{}))['targetNames']
 return np.vstack(blocks),np.concatenate(kinds),[n.split('000_00_')[-1] for n in names]
x,kinds,labels=load('base/AvatarSample_A.vrm');x[:,[0,2]]*=-1;x[:,5::3]*=-1;x[:,7::3]*=-1
assert len(set(labels))==56
source=x.copy()
x[:,:3]=sculpt(source[:,:3],kinds)
for j,name in enumerate(labels):
 sl=slice(5+j*3,8+j*3)
 x[:,sl]=sculpt(source[:,:3]+source[:,sl],kinds,name)-x[:,:3]
result={}
for f in Path('blender').glob('*.*'):
 if f.suffix not in ['.glb','.vrm']:continue
 y,_,ynames=load(f);assert x.shape==y.shape and labels==ynames
 # Exporters may reorder primitives. Match by position and UV, then choose the closest entire morph vector.
 lookup={}
 for i,row in enumerate(x):lookup.setdefault(tuple(np.round(row[:5],4)),[]).append(i)
 err=np.zeros(173)
 for row in y:
  ids=lookup.get(tuple(np.round(row[:5],4)),[])
  if not ids:ids=np.flatnonzero(np.max(abs(x[:,:5]-row[:5]),axis=1)<.000002)
  diffs=abs(x[ids]-row);err=np.maximum(err,diffs[diffs.max(axis=1).argmin()])
 result[f.name]=dict(triangles=len(x)//3,targets=len(labels),reference="source with documented sculpt applied to absolute keys",max_rest_edit_m=float(abs(x[:,:3]-source[:,:3]).max()),max_authored_delta_change_m=float(abs(x[:,5:]-source[:,5:]).max()),max_position_error_m=err[:3].max(),max_uv_error=err[3:5].max(),max_morph_delta_error_m=err[5:].max())
 print(result[f.name]);assert err.max()<2e-6
Path('qa/native-face.json').write_text(json.dumps(result,indent=2))
