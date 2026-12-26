from pathlib import Path
import numpy as np,json,struct,shutil,copy,sys
atelier='--atelier' in sys.argv
def read(f):
 d=Path(f).read_bytes();n=struct.unpack_from('<I',d,12)[0];return json.loads(d[20:20+n]),bytearray(d[28+n:])
g,b=read('work/atelier.glb' if atelier else 'work/dress.glb');orig=json.load(open('work/base.json'))
ns=g['nodes'];ids={n['name']:i for i,n in enumerate(ns)}
g['scenes'][0]['nodes']=ns.pop()['children']
# Bake rest frames to glTF axes with equivalent inverse bind matrices.
sk=g['skins'][0];a=g['accessors'][sk['inverseBindMatrices']];view=g['bufferViews'][a['bufferView']]
ibm=np.frombuffer(b,dtype='<f4',count=a['count']*16,offset=view.get('byteOffset',0)+a.get('byteOffset',0)).reshape(-1,4,4)
world={i:np.linalg.inv(mat)[3,:3] for i,mat in zip(sk['joints'],ibm)}
parent={i:j for j,n in enumerate(ns) for i in n.get('children',[])}
for i,m in zip(sk['joints'],ibm):
 n=ns[i];n.pop('rotation',None);n.pop('scale',None);n['translation']=(world[i]-world.get(parent.get(i),np.zeros(3))).round(7).tolist()
 m[:]=np.eye(4);m[3,:3]=-world[i]
for m in g['materials']:
 if m.get('alphaMode')=='BLEND':m.update(alphaMode='MASK',alphaCutoff=.35)
 m['doubleSided']=True
 m['extensions']={'KHR_materials_unlit':{}}
g['extensionsUsed']=['KHR_materials_unlit']
human={}
for h in orig['extensions']['VRM']['humanoid']['humanBones']:
 k=h['bone'].replace('ThumbProximal','ThumbMetacarpal').replace('ThumbIntermediate','ThumbProximal')
 human[k]={'node':ids[orig['nodes'][h['node']]['name']]}
face=ids['Face'];targets=g['meshes'][ns[face]['mesh']]['extras']['targetNames']
vs=['neutral','angry','relaxed','happy','sad','surprised','blink','blinkLeft','blinkRight','aa','ih','ou','ee','oh']
def bind(i):return {'morphTargetBinds':[{'node':face,'index':i,'weight':1}]}
preset={k:bind(i) for k,i in zip(vs,[0,1,2,3,4,5,13,15,14,37,38,39,40,41])}
joy=json.loads(Path('studio/src/engine/joy.json').read_text())
preset['happy']={'morphTargetBinds':[dict(node=face,index=targets.index('Fcl_'+n),weight=w) for n,w in joy.items()]}
for k in vs[1:6]:preset[k].update(overrideBlink='blend',overrideMouth='blend')
vrm=dict(specVersion='1.0',meta=dict(name='Azure Magus | Ivory',version='1.0',authors=['Azure Magus','VRoid (AvatarSample_A base)'],licenseUrl='https://vrm.dev/licenses/1.0/',references=['https://vroid.pixiv.help/hc/en-us/articles/4402394424089'],commercialUsage='corporation',avatarPermission='onlyAuthor',allowRedistribution=False,modification='allowModification'),humanoid=dict(humanBones=human),expressions=dict(preset=preset,custom={k:bind(i) for i,k in enumerate(targets)}),lookAt={'type':'bone','offsetFromHeadBone':[0,.055,.075],**{'rangeMap'+k:{'inputMaxValue':90,'outputScale':10} for k in ['HorizontalInner','HorizontalOuter','VerticalDown','VerticalUp']}})
springs=dict(specVersion='1.0',springs=[dict(name=f'Cascade {j}',joints=[dict(node=ids[f'Cascade_{j}_{i}'],stiffness=1.6-i*.24,dragForce=.55,gravityPower=.09,gravityDir=[0,-1,0],hitRadius=.008) for i in range(4)]) for j in range(5)])
if atelier:
 from atelier_design import CHAINS
 vrm['meta'].update(name='Azure Magus | Atelier Ivory',version='2.0')
 for name,points in CHAINS.items():
  springs['springs'].append(dict(name=name,joints=[
   dict(node=ids[f'{name}_{i}'],stiffness=2.35-i*.24,dragForce=.59,gravityPower=.035,
        gravityDir=[0,-1,0],hitRadius=.004) for i in range(len(points)-1)]))
def write(n,g,b):
 g['buffers'][0]['byteLength']=len(b);j=json.dumps(g,separators=(',',':')).encode();j+=b' '*(-len(j)%4);b=b+b'\0'*(-len(b)%4)
 d=struct.pack('<4sIIII',b'glTF',2,28+len(j)+len(b),len(j),0x4e4f534a)+j+struct.pack('<I4s',len(b),b'BIN\0')+b
 if atelier:
  folder=Path('studio/public/model/atelier')
  folder.mkdir(exist_ok=True,parents=True)
  (folder/('azure_magus_vroid'+n)).write_bytes(d)
 else:
  p=Path('blender/azure_magus_vroid'+n);p.write_bytes(d);shutil.copy(p,'studio/public/model/')
for winter in [False,True]:
 f=copy.deepcopy(g);data=b.copy()
 if winter:
  for m in f['materials']:
   if m['name'] not in ['Ivory','Tie']:continue
   name={'Ivory':'Winter','Tie':'TieWinter'}[m['name']]
   t=f['textures'][m['pbrMetallicRoughness']['baseColorTexture']['index']];img=f['images'][t['source']];v=f['bufferViews'][img['bufferView']]
   maps=Path('work/atelier_maps' if atelier else 'tex')
   a=(maps/f'{name}.png').read_bytes();off=v['byteOffset'];delta=(len(a)+3)//4*4-(v['byteLength']+3)//4*4
   data[off:off+(v['byteLength']+3)//4*4]=a+b'\0'*(-len(a)%4)
   for vv in f['bufferViews']:
    if vv.get('byteOffset',0)>off:vv['byteOffset']+=delta
   v['byteLength']=len(a);m['name']=img['name']=name
  vrm['meta']['name']='Azure Magus | Atelier Navy' if atelier else 'Azure Magus | Winter Navy'
 suffix='_navy' if winter else ''
 if not (winter and atelier):write(suffix+'.glb',f,data)
 f['extensionsUsed']=['VRMC_vrm','VRMC_springBone','VRMC_materials_mtoon'];f['extensions']={'VRMC_vrm':vrm,'VRMC_springBone':springs}
 for m in f['materials']:
  m['extensions']={}
  m['extensions']['VRMC_materials_mtoon']=dict(specVersion='1.0',shadeColorFactor=[.74,.76,.84],shadingShiftFactor=.05,shadingToonyFactor=.82)
  if atelier:
   from atelier_design import toon
   m['extensions']['VRMC_materials_mtoon'].update(toon(m['name']))
  if 'baseColorTexture' in m['pbrMetallicRoughness']:m['extensions']['VRMC_materials_mtoon']['shadeMultiplyTexture']=m['pbrMetallicRoughness']['baseColorTexture']
 write(suffix+'.vrm',f,data)
print(len(human),len(targets),len(ns))

