"""Temporal pose cleanup on SO(3). Position constraints remain in stage space."""
import numpy as np
from mathutils import Quaternion as Q,Vector as V
from math import radians as rad
def filter_q(seq,steps,amount=.48):
 q=seq[:]
 for _ in range(steps):
  q=[q[0]]+[q[i].slerp(q[i-1].slerp(q[i+1],.5),amount) for i in range(1,len(q)-1)]+[q[-1]]
 return q
def stabilize(samples,rest):
 # Swing the pelvis toward the flexed thigh, without changing the authored heading.
 # Spread the correction over nearby keys so a chamber never goes through the waist.
 corrections=[]
 for sample in samples:
  h=sample['J_Bip_C_Hips'];down=h@V((0,0,-1));current=down.copy()
  for _ in range(4):
   for side in 'LR':
    a='J_Bip_'+side+'_UpperLeg';k='J_Bip_'+side+'_LowerLeg'
    d=(sample[a]@(rest[k]-rest[a])).normalized();theta=current.angle(d)
    if theta>rad(72):current=current.slerp(d,1-rad(72)/theta)
  corrections.append(down.rotation_difference(current))
 blurred=filter_q(corrections,2)
 return [b.slerp(a,.57) for a,b in zip(corrections,blurred)]
def cleanup(samples,P,axis,rest,diagnostics,bottom):
 # Filter the moving limbs in world space, then reconstruct their local rotations.
 for side in 'LR':
  prefix='J_Bip_'+side+'_'
  original=[r.copy() for r in samples]
  for part in ['UpperArm','LowerArm','Hand','UpperLeg','LowerLeg','Foot','ToeBase']:
   n=prefix+part;leg=part in ('UpperLeg','LowerLeg','Foot','ToeBase')
   track=[r[n] for r in samples];smooth=filter_q(track,3 if leg else 2)
   for i,r in enumerate(samples):
    f=i+1
    if leg and diagnostics[i][side][1]==0:continue
    amt=.88 if f>=100 else .45
    if f in (49,50,53,54,58,77,78,79,80):amt=.05
    if leg and (f<100 or f in (121,122,159,160)):amt=.0
    if leg and f==138:amt=.06
    r[n]=track[i].slerp(smooth[i],amt)
  a,k,ft,toe=[prefix+t for t in ('UpperLeg','LowerLeg','Foot','ToeBase')]
  for i,r in enumerate(samples):
   d=diagnostics[i];lift=d[side][1]
   if not lift:continue
   start=V(d['hips'])+r['J_Bip_C_Hips']@(rest[a]-rest['J_Bip_C_Hips'])
   def height():
    ankle=start+r[a]@(rest[k]-rest[a])+r[k]@(rest[ft]-rest[k])
    return ankle.z+bottom(side,r[ft],r[k])
   # Backtrack the swing filter if it would put any shoe below the stage.
   if height()<min(1,lift*.7):
    smooth_pose=r.copy();lo=0;hi=1
    for _ in range(14):
     mix=(lo+hi)*.5
     for n in (a,k,ft,toe):r[n]=original[i][n].slerp(smooth_pose[n],mix)
     if height()<min(1,lift*.7):hi=mix
     else:lo=mix
  for part in ['UpperArm','LowerArm','Hand','UpperLeg','LowerLeg','Foot','ToeBase']:
   n=prefix+part;last=None
   for i,r in enumerate(samples):
    p=P[n];q=axis[n].inverted()@r[p.parent.name].inverted()@r[n]@axis[n]
    if last and last.dot(q)<0:q.negate()
    last=q.copy();p.rotation_quaternion=q;p.keyframe_insert('rotation_quaternion',frame=i+1,group=n)