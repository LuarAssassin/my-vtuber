"""Stage-local skirt skeleton. Geometry and distances in metres."""
import bpy as b,numpy as np,json
from mathutils import Quaternion as Q,Vector as V
from pleats import binding,NAMES,ANGLES,PIVOTS,RADIAL
from measure import mesh,tris
H='J_Bip_C_Hips'
def bind(rig):
 b.ops.object.select_all(action='DESELECT');rig.select_set(True);b.context.view_layer.objects.active=rig
 b.ops.object.mode_set(mode='EDIT')
 for name,base,d in zip(NAMES,PIVOTS,RADIAL):
  p=rig.data.edit_bones.new(name);p.head=base;p.tail=base+d*.085+[0,0,-.346];p.parent=rig.data.edit_bones[H]
 b.ops.object.mode_set(mode='OBJECT')
 for name in ('Atelier_Serge','Atelier_Hem'):
  o=b.data.objects[name];groups=[o.vertex_groups.get(n) or o.vertex_groups.new(name=n) for n in [H,*NAMES]]
  v=np.array([v.co[:] for v in o.data.vertices]);w=binding(v)
  for i in np.flatnonzero(v[:,2]<.935):
   groups[0].remove([int(i)])
   for k in np.flatnonzero(w[i]>1.e-8):groups[k].add([int(i)],float(w[i,k]),'REPLACE')
 # Lock the lower edge of the native waistband to the exact same pelvis space
 # as the top ring. Fade back to the authored spine weights over the upper belt.
 o=b.data.objects['Atelier_Midnight']
 for v in o.data.vertices:
  if v.co.z>=.969:continue
  u=np.clip((v.co.z-.94)/.029,0,1);u=u*u*(3-2*u)
  g=o.vertex_groups['J_Bip_C_Spine'];w=g.weight(v.index)*u
  g.add([v.index],w,'REPLACE');o.vertex_groups[H].add([v.index],1-w,'REPLACE')
def low(a,n):
 for _ in range(n):
  pad=np.pad(a,((1,1),(0,0)),mode='edge')
  a=.25*pad[:-2]+.5*pad[1:-1]+.25*pad[2:]
 return a
def solve(rig,folder,diagnostics):
 scene=b.context.scene;body=b.data.objects['Body'];P=rig.pose.bones
 indices=np.unique(tris(body,['Rose','Stocking','Penny']))
 lifts=[];gravity=[];stage_clearance=[]
 for f in range(1,205):
  scene.frame_set(f)
  p=P[H];inv=p.bone.matrix_local@p.matrix.inverted();mat=np.array(inv)
  points=mesh(body)[indices]@mat[:3,:3].T+mat[:3,3]
  # Sample both tapered thigh capsules, including the knee caps. Add actual deformed
  # leg and stocking vertices to account for noncircular cross sections and folded shins.
  samples=[points];phi=np.arange(16)*np.pi/8
  for side in 'LR':
   hip,knee=[np.array(inv@P['J_Bip_'+side+'_'+n].head) for n in ('UpperLeg','LowerLeg')]
   axis=knee-hip;axis/=np.linalg.norm(axis);x=np.cross(axis,[0,1,0]);x/=np.linalg.norm(x);y=np.cross(axis,x)
   ring=x*np.cos(phi[:,None])+y*np.sin(phi[:,None])
   for t in np.linspace(.12,1,9):
    samples.append(hip+(knee-hip)*t+ring*(.070-.029*t))
  v=np.vstack(samples);x,y,z=v.T;r=np.hypot(x,y);theta=np.arctan2(x,-y)
  depth=.936-z;base=.084+.026*np.sin(theta)**2
  reach=r-base
  valid=(reach>-.002)&(np.hypot(depth,reach)<.376)
  slope=np.degrees(np.arctan2(reach[valid]+.010,depth[valid]))-9
  dist=np.degrees(np.arccos(np.clip(np.cos(theta[valid,None]-ANGLES),-1,1)))
  lifts.append(np.clip((slope[:,None]-.010*np.maximum(dist-12,0)**2).max(0),0,81))
  # Test each panel ray against the stage plane, retaining a hem allowance
  # for pleat depth, column blending and tangential lag during the low slide.
  world=np.array(p.matrix@p.bone.matrix_local.inverted())
  z0=PIVOTS@world[2,:3]+world[2,3]
  radial=RADIAL@world[2,:3]
  angle=np.radians(np.arange(0,86)[:,None]+13)
  height=z0+.366*(np.sin(angle)*radial-np.cos(angle)*world[2,2])
  stage_clearance.append(np.where(height<.021,np.arange(1,87)[:,None],0).max(0))
  gravity.append(RADIAL@mat[:3,:3]@np.array([0,0,-1.]))
 yaw=np.array([d['yaw'] for d in diagnostics]);omega=np.gradient(yaw)
 trail=low(omega[:,None],4);lag=np.roll(trail,2,axis=0);lag[:2]=0
 twist=np.clip(-.22*lag,-10,10)
 demands=np.array(lifts);free=np.maximum(0,np.array(gravity)*11+abs(lag)*.24)
 target=np.maximum(np.maximum(free,demands),stage_clearance)
 # Zero-phase smoothing with a one-sided clearance bound and trailing recovery.
 # Propagate a fraction of the contact impulse into neighboring pleats and frames.
 shoulder=np.maximum(np.roll(target,1,axis=1),np.roll(target,-1,axis=1))
 required=np.maximum(target,shoulder-11)
 angles=required.copy()
 for i in range(1,len(angles)):angles[i]=np.maximum(angles[i],angles[i-1]-12)
 for i in reversed(range(len(angles)-1)):angles[i]=np.maximum(angles[i],angles[i+1]-12)
 angles=np.maximum(required+.7,low(angles,2)+1)
 for i in range(1,len(angles)):angles[i]=np.maximum(angles[i],angles[i-1]*.65)
 # Keep the outermost pleats draped at the flank while the front rides up.
 envelope=np.interp(np.arange(1,205),[1,126,132,139,145,204],[0,0,1,1,0,0])
 angles[:,9]-=envelope*14
 angles[:,10]-=envelope*13
 angles[:,8]-=envelope*8
 (folder/'panels.json').write_text(json.dumps(angles.round(2).tolist()))
 for j,n in enumerate(NAMES):
  p=P[n];axis=p.bone.matrix_local.to_quaternion();p.rotation_mode='QUATERNION'
  tangent=V((-RADIAL[j,1],RADIAL[j,0],0));prev=None
  for i,row in enumerate(angles):
   q=Q((0,0,1),np.radians(twist[i,0]))@Q(tangent,-np.radians(row[j]))
   local=axis.inverted()@q@axis
   if prev and local.dot(prev)<0:local.negate()
   prev=local.copy();p.rotation_quaternion=local;p.keyframe_insert('rotation_quaternion',frame=i+1,group=n)