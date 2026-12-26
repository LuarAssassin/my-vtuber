"""Append a skirt skin extension and animation to the original binary.
Rebase to t=0, hold frame 204 for one sample, bundle face and rig as one clip."""
from pathlib import Path
import struct,json,hashlib,collections
import numpy as np
def read(path):
 raw=path.read_bytes()
 magic,version,size,n,tag=struct.unpack_from('<4sIIII',raw)
 assert magic==b'glTF' and version==2 and len(raw)==size and tag==0x4e4f534a
 doc=json.loads(raw[20:20+n]);buf=raw[28+n:]
 assert len(buf)>=doc['buffers'][0]['byteLength']
 return doc,buf
source,original=read(Path('../vtuber-3d-vroid/blender/azure_magus_vroid_navy.glb'))
doc,binary=read(Path('work/blender_bake.glb'))
assert [m.get('extras',{}).get('targetNames') for m in doc['meshes'] if 'weights' in m]==[m.get('extras',{}).get('targetNames') for m in source['meshes'] if 'weights' in m]
ids={node['name']:i for i,node in enumerate(source['nodes'])}
buf=bytearray(original)
def accessor(doc,buf,i):
 a=doc['accessors'][i];v=doc['bufferViews'][a['bufferView']]
 assert a['componentType']==5126 and not v.get('byteStride')
 cnt=a['count']*{'MAT4':16,'SCALAR':1,'VEC3':3,'VEC4':4}[a['type']]
 return np.frombuffer(buf,dtype='<f4',count=cnt,offset=v.get('byteOffset',0)+a.get('byteOffset',0)).copy()
def append(data,kind,bounds=False):
 raw=np.asarray(data,dtype='<f4').tobytes()
 idx=len(source['bufferViews']);source['bufferViews'].append(dict(buffer=0,byteOffset=len(buf),byteLength=len(raw)))
 buf.extend(raw);a=dict(bufferView=idx,componentType=5126,type=kind,count=len(data) if kind!='SCALAR' else data.size)
 if bounds:a.update(min=[float(data.min())],max=[float(data.max())])
 source['accessors'].append(a);return len(source['accessors'])-1
# Append the 12 local rest transforms and bind matrices. All original material,
# geometry, morph and image accessors continue to point into the source buffer.
from pleats import NAMES,binding
skin=source['skins'][0];baked_skin=doc['skins'][0]
hips=ids['J_Bip_C_Hips']
src_ibm=accessor(source,original,skin['inverseBindMatrices']).reshape(-1,16)
bake_ibm=accessor(doc,binary,baked_skin['inverseBindMatrices']).reshape(-1,16)
extra=[]
for name in NAMES:
 idx=next(i for i,n in enumerate(doc['nodes']) if n['name']==name)
 ids[name]=len(source['nodes'])
 source['nodes'].append(doc['nodes'][idx].copy())
 source['nodes'][hips]['children'].append(ids[name])
 skin['joints'].append(ids[name]);extra.append(bake_ibm[baked_skin['joints'].index(idx)])
skin['inverseBindMatrices']=append(np.vstack([src_ibm,extra]),'MAT4')
palette=np.array([skin['joints'].index(i) for i in [hips,*[ids[n] for n in NAMES]]],dtype=np.uint8)
for name in ('Atelier_Serge','Atelier_Hem'):
 node=source['nodes'][ids[name]]
 attr=source['meshes'][node['mesh']]['primitives'][0]['attributes']
 x,z,neg_y=accessor(source,original,attr['POSITION']).reshape(-1,3).T
 weights=binding(np.column_stack((x,-neg_y,z)))
 idx=np.argsort(-weights,axis=1)[:,:4]
 neww=np.take_along_axis(weights,idx,axis=1)
 assert np.allclose(neww.sum(axis=1),1)
 oldw=accessor(source,original,attr['WEIGHTS_0']).reshape(-1,4)
 a=source['accessors'][attr['JOINTS_0']];bv=source['bufferViews'][a['bufferView']]
 assert a['componentType']==5121 and not bv.get('byteStride')
 joints=np.frombuffer(original,dtype=np.uint8,count=4*len(z),offset=bv['byteOffset']+a.get('byteOffset',0)).reshape(-1,4).copy()
 mask=z<.935
 oldw[mask]=neww[mask];joints[mask]=palette[idx[mask]]
 attr['WEIGHTS_0']=append(oldw,'VEC4')
 raw=joints.tobytes()
 source['bufferViews'].append(dict(buffer=0,byteOffset=len(buf),byteLength=len(raw),target=34962))
 buf.extend(raw);source['accessors'].append(dict(bufferView=len(source['bufferViews'])-1,componentType=5121,type='VEC4',count=len(z)))
 attr['JOINTS_0']=len(source['accessors'])-1
# Match the waistband-to-spine transition in skirt.bind, preserving all other vertices.
node=source['nodes'][ids['Atelier_Midnight']]
attr=source['meshes'][node['mesh']]['primitives'][0]['attributes']
z=accessor(source,original,attr['POSITION']).reshape(-1,3)[:,1]
w=accessor(source,original,attr['WEIGHTS_0']).reshape(-1,4)
a=source['accessors'][attr['JOINTS_0']];bv=source['bufferViews'][a['bufferView']]
assert a['componentType']==5121
j=np.frombuffer(original,dtype=np.uint8,count=4*len(z),offset=bv['byteOffset']+a.get('byteOffset',0)).reshape(-1,4)
u=np.clip((z-.94)/.029,0,1);u=u*u*(3-2*u)
for i in np.flatnonzero(z<.969):
 spine=np.nonzero(j[i]==skin['joints'].index(ids['J_Bip_C_Spine']))[0][0]
 pelvis=np.nonzero(j[i]==palette[0])[0][0]
 w[i,spine]*=u[i];w[i,pelvis]=1-w[i,spine]
attr['WEIGHTS_0']=append(w,'VEC4')
# Preserve UVs and normals. Append only the four adjusted distal-sleeve position arrays.
for part in ['Ivory','Cuff','Midnight','Silver']:
 node=source['nodes'][ids['Atelier_'+part]]
 for prim in source['meshes'][node['mesh']]['primitives']:
  attr=prim['attributes'];p=accessor(source,original,attr['POSITION']).reshape(-1,3)
  u=np.clip((abs(p[:,0])-.318)/.19,0,1);p[:,2]+=.029*u*u*(3-2*u)
  idx=append(p,'VEC3');attr['POSITION']=idx
  source['accessors'][idx].update(min=p.min(0).tolist(),max=p.max(0).tolist())
time=append(np.arange(205,dtype='<f4')/24,'SCALAR',True)
clip=dict(name='Azure Magus | Wing Chun',samplers=[],channels=[])
stats={}
for act in doc['animations']:
 for channel in act['channels']:
  t=channel['target'];name=doc['nodes'][t['node']]['name'];key=t['path']
  if key=='scale' or (key=='translation' and name!='J_Bip_C_Hips'):continue
  sampler=act['samplers'][channel['sampler']];index=sampler['output']
  times=accessor(doc,binary,sampler['input']);values=accessor(doc,binary,index).reshape(len(times),-1)
  if np.max(np.ptp(values,axis=0))<1e-6 and key=='rotation' and np.linalg.norm(values[0,:3])<1e-6:continue
  assert len(times)==204 and np.allclose(times,np.arange(1,205)/24,atol=1e-5),(name,key,len(times))
  if key=='rotation':
   for j in range(1,len(values)):
    if values[j]@values[j-1]<0:values[j]*=-1
   assert np.allclose(np.linalg.norm(values,axis=1),1,atol=1e-4)
  output=append(np.vstack([values,values[-1]]),doc['accessors'][index]['type'])
  clip['channels'].append(dict(sampler=len(clip['samplers']),target=dict(node=ids[name],path=key)))
  clip['samplers'].append(dict(input=time,output=output,interpolation='LINEAR'))
  stats[name+'.'+key]=round(float(np.max(np.ptp(values,axis=0))),5)
source['animations']=[clip];source['buffers'][0]['byteLength']=len(buf)
meta=json.dumps(source,ensure_ascii=False,separators=(',',':')).encode();meta+=b' '*(-len(meta)%4)
out=Path('out/azure_magus_wingchun.glb')
out.write_bytes(struct.pack('<4sIIII',b'glTF',2,28+len(meta)+len(buf),len(meta),0x4e4f534a)+meta+struct.pack('<II',len(buf),0x004e4942)+buf)
d,p=read(out);assert p[:len(original)]==original
assert all(stats[k]>.01 for k in ('J_Bip_C_Hips.translation','J_Bip_C_Hips.rotation','J_Bip_R_UpperLeg.rotation','J_Bip_L_Hand.rotation','Face.weights','Cascade_1_2.rotation'))
for a in d['animations'][0]['samplers']:
 t=accessor(d,p,a['input']);q=accessor(d,p,a['output'])
 assert t[0]==0 and t[-1]==8.5 and np.all(np.diff(t)>0) and np.isfinite(q).all()
assert all(stats[n+'.rotation']>.001 for n in NAMES)
report=dict(skirt_channels=len(NAMES),joints=len(skin['joints']),channels=len(stats),paths=dict(collections.Counter(c['target']['path'] for c in clip['channels'])),duration=8.5,original_binary_bytes=len(original),preserved_source_binary_sha256=hashlib.sha256(original).hexdigest(),ranges=stats)
Path('work/glb_check.json').write_text(json.dumps(report,indent=2))
print({k:v for k,v in report.items() if k!='ranges'})
