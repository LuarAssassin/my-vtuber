"""Audit evaluated triangles and local/world joint velocities, one row per video frame."""
from pathlib import Path
import bpy as b, numpy as np,json,sys
from mathutils.bvhtree import BVHTree as BVH
from mathutils import Vector as V
def mesh(o):
 ev=o.evaluated_get(b.context.evaluated_depsgraph_get())
 v=np.empty((len(ev.data.vertices),3),np.float32);ev.data.vertices.foreach_get('co',v.ravel())
 return v
def tris(o,materials=None,maxz=9):
 return [tuple(p.vertices) for p in o.data.polygons if (not materials or o.data.materials[p.material_index].name in materials) and o.data.vertices[p.vertices[0]].co.z<maxz]
def tree(v,t):return BVH.FromPolygons(v.tolist(),t,all_triangles=True)
def run(folder,start=1):
 s=b.context.scene;obj=b.data.objects;rig=obj['Armature'];P=rig.pose.bones;body=obj['Body']
 skirt=[obj['Atelier_Serge'],obj['Atelier_Hem']]
 leg=tris(body,['Rose','Stocking','Penny']);cloth=[tris(o,maxz=.95) for o in skirt]
 shoe={side:[v.index for v in body.data.vertices if v.co.z<.16 and v.co.x*sign>0] for side,sign in [('L',1),('R',-1)]}
 diagnostics=json.loads((folder/'trajectory.json').read_text())
 tracked=['J_Bip_C_'+n for n in ('Hips','Spine','Chest','UpperChest','Head')]+['J_Bip_'+side+'_'+n for side in 'LR' for n in ('UpperLeg','LowerLeg','UpperArm','LowerArm')]
 jacket=obj['Atelier_Ivory']
 def region(o,test):
  return [tuple(p.vertices) for p in o.data.polygons if test(p.center.x)]
 core=region(jacket,lambda x:abs(x)<.135)
 sleeves=[region(jacket,lambda x:x*k>.26) for k in [1,-1]]
 hands=[region(body,lambda x:x*k>.515) for k in [1,-1]]
 prev={};rows=[];errors=[];flips=[];mins=[];panels=[p.name for p in P if p.name.startswith('Skirt_')]
 for f in range(1,205):
  s.frame_set(f+start-1);v=mesh(body);legs=tree(v,leg);hits=0;examples=[]
  floor=10.
  for o,t in zip(skirt,cloth):
   a=mesh(o);floor=min(floor,float(a[:,2].min()));pairs=legs.overlap(tree(a,t));hits+=len(pairs)
   if pairs:
    pt=P['J_Bip_C_Hips'];inv=pt.bone.matrix_local@pt.matrix.inverted()
    examples.extend([list((inv@V(a[list(t[j])].mean(0)))*100) for i,j in pairs[::max(1,len(pairs)//6)]])
  ground={side:float(v[shoe[side],2].min())*1000 for side in 'LR'}
  errors.extend(abs(ground[k]) for k in 'LR' if diagnostics[f-1][k][1]==0)
  row=dict(f=f,hem_mm=floor*1000,pairs=hits,examples=examples,sole_mm=ground,world={},local={},panels={},other={})
  jv=mesh(jacket);chest=tree(jv,core)
  arms=[tree(jv,a) for a in sleeves];palms=[tree(v,a) for a in hands]
  row['regions']=[len(chest.overlap(a)) for a in arms+palms];row['torso']=sum(row['regions'])
  row['cross']=sum(len(a.overlap(c)) for a in [palms[0],arms[0]] for c in [palms[1],arms[1]])
  pelvis=P['J_Bip_C_Hips']
  tm=pelvis.matrix@pelvis.bone.matrix_local.inverted()
  row['heading']=float(np.degrees(np.arctan2(tm[1][0],tm[0][0])))
  for n in P.keys():
   for space,q in [('world',P[n].matrix.to_quaternion()),('local',P[n].rotation_quaternion)]:
    key=(space,n);u=np.array(q);u/=np.linalg.norm(u)
    if f>1:
     dot=float(u@prev[key]);deg=float(np.degrees(2*np.arccos(min(1,abs(dot)))))
     if space=='local' and dot<0:flips.append((f,n))
     if n in tracked:row[space][n]=round(deg,4)
     elif n in panels and space=='local':row['panels'][n]=round(deg,4)
     elif n not in panels and space=='world':row['other'][n]=round(deg,4)
    prev[key]=u
  rows.append(row)
 def peak(space,lo,hi):return max(((a,r['f'],n) for r in rows if lo<=r['f']<=hi for n,a in r[space].items()),default=None)
 result=dict(ground_mm=max(errors),samples=len(errors),collision_frames=sum(r['pairs']>0 for r in rows),triangle_pairs=sum(r['pairs'] for r in rows),sign_flips=len(flips),flips=flips[:8],
             peaks={k:[peak(k,1,204),peak(k,125,165)] for k in ('world','local','other','panels')},airborne=[r['f'] for r in rows if min(r['sole_mm'].values())>.5])
 heading=np.degrees(np.unwrap(np.radians([r['heading'] for r in rows])))
 result['peak_yaw']=float(abs(heading).max())
 result['min_sole_mm']=min(min(r['sole_mm'].values()) for r in rows)
 result['min_hem_mm']=min((r['hem_mm'],r['f']) for r in rows)
 print('AUDIT',result,flush=True)
 (folder/'audit.json').write_text(json.dumps(dict(**result,frames=rows),indent=1))
if __name__=='__main__':run(Path('work')/sys.argv[-1])