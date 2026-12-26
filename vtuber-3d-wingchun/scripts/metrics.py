"""Additional trajectory tests in the reopened master scene."""
from pathlib import Path
import sys,bpy as b,numpy as np,json
sys.path.insert(0,str(Path.cwd()/'scripts'))
from measure import mesh,tree
work=Path('work');folder=work/sys.argv[-1]
s=b.context.scene;obj=b.data.objects;P=obj['Armature'].pose.bones;body=obj['Body']
rows=json.loads((folder/'trajectory.json').read_text())
hands=[[tuple(p.vertices) for p in body.data.polygons if p.center.x*k>.53] for k in [1,-1]]
results={};positions={};dist=[];fists=[];feet=[];ankles={};camera={}
from bpy_extras.object_utils import world_to_camera_view
for f,row in enumerate(rows,1):
 s.frame_set(f)
 v=mesh(body)
 if f in range(13,19):
  a=tree(v,hands[0])
  dist.append(min(a.find_nearest(v[i])[3]*1000 for i in set(i for p in hands[1] for i in p)))
 for side in 'LR':
  name='J_Bip_'+side+'_'
  p=np.array(P[name+'Foot'].head)
  if row[side][1]==0:
   if side in ankles:feet.append(float(np.linalg.norm((p-ankles[side])[:2])*1000))
   ankles[side]=p
  else:ankles.pop(side,None)
  if (side=='L' and f in [73,87,101]) or (side=='R' and f in [80,94,108,116,164]):
   r=P[name+'Index1'].head-P[name+'Little1'].head
   fists.append(dict(frame=f,side=side,tilt_deg=float(np.degrees(np.arccos(abs(r.z)/r.length))),wrist_cm=[round(x*100,3) for x in P[name+'Hand'].head]))
 for label in ('Hero','Profile'):
  c=obj[label]
  # A square portrait window is cut out of the wide sensor for both films.
  points=[P['J_Bip_'+side+'_'+k].head for side in 'LR' for k in ['Hand','ToeBase','Index3','LowerArm','Foot','Thumb3']]
  points.extend([P['J_Bip_C_Head'].head])
  pts=np.array([list(world_to_camera_view(s,c,p))[:2] for p in points])
  margin=min(pts[:,0].min()-.25,.75-pts[:,0].max())*1920
  camera[label]=min(camera.get(label,9999),float(margin))
results.update(salute_min_mm=dist,plant_xy_drift_mm=max(feet),punches=fists,landmark_edge_clearance_px=camera)
print(results);(folder/'metrics.json').write_text(json.dumps(results,indent=2))
