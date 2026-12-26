"""Compare the GLB reimport against every pose in the saved scene."""
from pathlib import Path
import bpy as b,numpy as np,json,sys,shutil
sys.path.insert(0,str(Path.cwd()/'scripts'))
import measure
s=b.context.scene
def sample(start):
 rig=next(o for o in s.objects if o.type=='ARMATURE')
 keys=next(o.data.shape_keys.key_blocks for o in s.objects if o.type=='MESH' and o.data.shape_keys)
 joints=sorted(p.name for p in rig.pose.bones)
 matrices=[];weights=[];surface=[]
 for f in range(start,start+204):
  s.frame_set(f);matrices.append([list(rig.matrix_world@rig.pose.bones[n].head) for n in joints])
  surface.append(np.vstack([measure.mesh(b.data.objects[n]) for n in ("Atelier_Serge","Atelier_Hem","Atelier_Midnight","Atelier_Cuff","Atelier_Ivory","Atelier_Silver")]))
  weights.append([k.value for k in keys][1:])
 return joints,np.array(matrices),np.array(weights),np.array(surface)
names,p,q,cloth=sample(1)
images=[i.name for i in b.data.images if i.source=='FILE' and not i.packed_file and i.filepath]
b.ops.wm.read_factory_settings(use_empty=True);s=b.context.scene;s.render.fps=24
b.ops.import_scene.gltf(filepath=str(Path.cwd()/'out/azure_magus_wingchun.glb'))
names2,x,y,cloth2=sample(0);assert names==names2
check={'frames':len(p),'joints':len(names),'morphs':q.shape[1],'active_morphs':int((np.ptp(q,axis=0)>0.0001).sum()),'unpacked_images':images,'max_joint_deviation_mm':float(np.max(np.linalg.norm(x-p,axis=-1))*1000),'max_expression_difference':float(abs(y-q).max())}
check['max_cloth_deviation_mm']=float(np.linalg.norm(cloth-cloth2,axis=2).max()*1000)
check['animated_skirt_joints']=len([n for n in names if n.startswith('Skirt_')])
print(check);Path('work/roundtrip.json').write_text(json.dumps(check,indent=2))
assert check['max_joint_deviation_mm']<.1 and check['max_expression_difference']<.001 and not images


assert check['max_cloth_deviation_mm']<.1 and check['animated_skirt_joints']==12
folder=Path('work/glb_reimport');folder.mkdir(exist_ok=True)
shutil.copyfile(Path('work')/sys.argv[-1]/'trajectory.json',folder/'trajectory.json')
measure.run(folder,start=0)
report=json.loads((folder/'audit.json').read_text())
assert report['collision_frames']==0 and report['ground_mm']<.5
