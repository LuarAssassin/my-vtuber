"""Constrained smoothing. All quaternions here are world rest-to-pose rotations."""
from mathutils import Quaternion as Q,Vector as V
from math import radians as rad,acos,sqrt
def toward(a,b,speed,relax):
 theta=2*acos(min(1,abs(a.dot(b))))
 return a.slerp(b,relax*(1-speed/theta)) if theta>speed else a
def bounds(track,lim,omega=.5):
 for order in (range(1,len(track)),range(len(track)-1,0,-1)):
  for i in order:
   a,b=track[i-1:i+1];track[i-1]=toward(a,b,lim,omega);track[i]=toward(b,a,lim,omega)
def mellow(track,limit,passes=5,amount=.24):
 for _ in range(passes):
  bounds(track,rad(limit))
  track[1:-1]=[q.slerp(a.slerp(c,.5),amount) for a,q,c in zip(track,track[1:],track[2:])]
 return track
def finish(samples,P,axis,rest,diagnostics,bottom):
 H='J_Bip_C_Hips';Z=V((0,0,1));tracks={n:[r[n].copy() for r in samples] for n in samples[0] if not n.startswith('raw')}
 parts=['J_Bip_C_'+n for n in ('Spine','Chest','UpperChest','Neck','Head')]
 for side in 'LR':
  parts+=['J_Bip_'+side+'_'+n for n in ('Shoulder','UpperArm','LowerArm','Hand','UpperLeg','LowerLeg','Foot')]
 def project(side,i):
  prefix='J_Bip_'+side+'_';a,k,ft=[prefix+p for p in ('UpperLeg','LowerLeg','Foot')]
  d=diagnostics[i];lift=d[side][1];root=V(d['hips'])+tracks[H][i]@(rest[a]-rest[H])
  q,r,s=[tracks[n][i] for n in (a,k,ft)]
  u=q@(rest[k]-rest[a]);v=r@(rest[ft]-rest[k])
  if not lift:
   # Project onto the two-link locus of the original ankle. The knee is the closest
   # point on its feasible circle. Minimal swing preserves the filtered axial twist.
   for _ in range(3):
    target=V((d[side][2],d[side][3],-bottom(side,s,r)))-root
    length=target.length;n=target.normalized();h=(length*length+u.length_squared-v.length_squared)/(2*length)
    pole=(u-n*u.dot(n)).normalized()
    mid=n*h+pole*sqrt(max(0,u.length_squared-h*h))
    q=u.rotation_difference(mid)@q;r=v.rotation_difference(target-mid)@r
    u=q@(rest[k]-rest[a]);v=r@(rest[ft]-rest[k])
  else:
   # Keep airborne shoes above the stage even when their adjacent plant is filtered.
   for _ in range(6):
    err=min(lift*.8,1.2)-(root.z+u.z+v.z+bottom(side,s,r))
    if err<.0001:break
    g=u.cross(Z);j=v.cross(Z);scale=err/max(.01,g.length_squared+j.length_squared)
    q=Q(g,min(.18,g.length*scale))@q;r=Q(j,min(.18,j.length*scale))@r
    u=q@(rest[k]-rest[a]);v=r@(rest[ft]-rest[k])
  tracks[a][i]=q.normalized();tracks[k][i]=r.normalized()
 for j in range(48):
  for n in parts:
   t=tracks[n];par=P[n].parent.name
   if n.endswith('Foot'):
    for i in range(1,180):
     if diagnostics[i][n[6]][1]:
      t[i]=toward(t[i],t[i-1],rad(47),.66)
      t[i]=toward(t[i],t[i+1],rad(47),.66)
    continue
   bounds(t,rad(47))
   if par in tracks:
    local=[a.inverted()@q for a,q in zip(tracks[par],t)]
    bounds(local,rad(46))
    tracks[n]=[(a@q).normalized() for a,q in zip(tracks[par],local)]
  for side in 'LR':
   for i in range(180):project(side,i)

 for n in parts:
  last=None;p=P[n]
  for i,q in enumerate(tracks[n]):
   local=axis[n].inverted()@tracks[p.parent.name][i].inverted()@q@axis[n]
   if last and last.dot(local)<0:local.negate()
   last=local.copy();p.rotation_quaternion=local;p.keyframe_insert('rotation_quaternion',frame=i+1,group=n)
   samples[i][n]=q