"""Independent depsgraph checks on re-opened .blend, in centimeters."""
import bpy as b,sys,json,numpy as np
from pathlib import Path
s=b.context.scene;rig=b.data.objects['Armature'];body=b.data.objects['Body']
work=Path.cwd()/'work';tag=sys.argv[-1];folder=work/tag
data=json.loads((folder/'trajectory.json').read_text())
side_ids={side:[v.index for v in body.data.vertices if v.co.z<.16 and v.co.x*sign>0] for side,sign in [('L',1),('R',-1)]}
rows=[];prev={};jumps=[]
if 'draft' in sys.argv:
 s.render.resolution_x=416;s.render.resolution_y=234;s.eevee.taa_render_samples=2
 (work/'draft').mkdir(exist_ok=True)
for d in data:
 f=d['frame'];s.frame_set(f)
 ev=body.evaluated_get(b.context.evaluated_depsgraph_get());p=np.empty(len(ev.data.vertices)*3,dtype=np.float32)
 ev.data.vertices.foreach_get('co',p);p=p.reshape(-1,3)*100
 row={'frame':f,'body_min':float(p[:,2].min())}
 for side in 'LR':
  xyz=p[side_ids[side]];row[side]=float(xyz[:,2].min())
  for part in ['UpperLeg','LowerLeg','Foot','UpperArm','LowerArm','Hand']:
   n='J_Bip_'+side+'_'+part;q=rig.pose.bones[n].matrix.to_quaternion()
   if n in prev:
    a=np.degrees(prev[n].rotation_difference(q).angle);a=min(a,360-a)
    if a>75:jumps.append((f,n,round(float(a),1)))
   prev[n]=q.copy()
 rows.append(row)
 if 'draft' in sys.argv:
  s.render.filepath=str(work/'draft'/f'{f:03}.png');b.ops.render.render(write_still=True)
stance=[abs(r[k]) for r,d in zip(rows,data) for k in 'LR' if d[k][1]==0]
report={'max_ground_error_mm':10*max(stance),'worst_body_cm':min(r['body_min'] for r in rows),'min_shoe_cm':min(min(r['L'],r['R']) for r in rows),'stance_samples':len(stance),'airborne':[r['frame'] for r in rows if min(r['L'],r['R'])>.05],'jumps':jumps,'frames':rows}
(folder/'evaluated.json').write_text(json.dumps(report,indent=1))
print({k:v for k,v in report.items() if k!='frames'})

