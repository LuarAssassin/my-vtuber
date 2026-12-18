"""Bake the authored score onto the native Winter Navy skeleton. Run from project root."""
import sys,os,math,json,shutil
from pathlib import Path
import bpy as b,numpy as np
from mathutils import Vector as V, Matrix, Quaternion as Q
from math import sin,cos,radians as rad,sqrt
ROOT=Path(__file__).resolve().parents[1]; W=ROOT/'work'; OUT=ROOT/'out'
sys.path.insert(0,str(ROOT/'scripts'))
from beats import BODY,FEET
from arms import ARMS
from stage import stage, contact
import skirt,measure,motion,continuity
args=sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else ['25']
ver=int(args[0]);tag=f'v{ver:02}';folder=W/tag;folder.mkdir(exist_ok=True)
final='final' in args
b.ops.wm.read_factory_settings(use_empty=True)
b.context.preferences.filepaths.save_version=0
b.ops.import_scene.gltf(filepath=str(ROOT.parent/'vtuber-3d-vroid/blender/azure_magus_vroid_navy.glb'))
s=b.context.scene; rig=b.data.objects['Armature']; body=b.data.objects['Body']
character=[o for o in s.objects if o.name!='Icosphere']
face=b.data.objects['Face'].data.shape_keys
skirt.bind(rig)
cam=stage(s,ver)
P=rig.pose.bones
H='J_Bip_C_Hips'
rest={p.name:p.head_local.copy()*100 for p in rig.data.bones}
axis={p.name:p.matrix_local.to_quaternion() for p in rig.data.bones}
X=lambda v:Q((1,0,0),rad(v))
Y=lambda v:Q((0,1,0),rad(v))
Z=lambda v:Q((0,0,1),rad(v))
def interp(rows,t):
 # Monotone piecewise cubic. Plateaus have a zero slope at both ends.
 if t<=rows[0][0]:return rows[0][1:]
 if t>=rows[-1][0]:return rows[-1][1:]
 i=next(i for i in range(len(rows)-1) if t<=rows[i+1][0])
 a,d=rows[i:i+2];h=d[0]-a[0];u=(t-a[0])/h
 def tangent(k,j):
  if k==0 or k==len(rows)-1:return 0
  l,c,r=rows[k-1:k+2];m=(c[j]-l[j])/(c[0]-l[0]);n=(r[j]-c[j])/(r[0]-c[0])
  return 2*m*n/(m+n) if m*n>0 else 0
 return [a[j]+(d[j]-a[j])*u*u*(3-2*u)+h*u*(1-u)*((1-u)*tangent(i,j)-u*tangent(i+1,j)) for j in range(1,len(a))]
def basis(v,w):
 e=v.normalized();g=e.cross(w).normalized()
 return Matrix([e,g.cross(e),g]).transposed().to_quaternion()
def chain(a,bn,c,start,end,pole,arm=False):
 u=rest[bn]-rest[a];v=rest[c]-rest[bn];l=u.length;m=v.length
 r=end-start;d=min(max(r.length,abs(l-m)+.02),l+m-.015);n=r.normalized()
 p=(pole-n*n.dot(pole)).normalized();k=(l*l+d*d-m*m)/(2*d)
 mid=start+n*k+p*sqrt(max(0,l*l-k*k));target=start+n*d
 # Orient both segments in the same bend plane, explicitly preserving axial twist.
 ref=V((0,0,-1)) if arm else V((0,-1,0))
 def align(src,dst):
  # The normal is shared across both links, even when the knee bends beyond 90 degrees.
  e=dst.normalized();g=n.cross(p).normalized()
  return Matrix([e,g.cross(e),g]).transposed().to_quaternion()@basis(src,ref).inverted()
 return align(u,mid-start),align(v,target-mid),mid,target
def name(side,part):return 'J_Bip_'+side+'_'+part
soles={}
for side,sign in [('L',1),('R',-1)]:
 foot=name(side,'Foot');shin=name(side,'LowerLeg')
 vv=[v for v in body.data.vertices if v.co.z<.16 and v.co.x*sign>0]
 soles[side]=(np.array([tuple(v.co*100-rest[foot]) for v in vv]),np.array([sum(g.weight for g in v.groups if body.vertex_groups[g.group].name==shin) for v in vv]))
def bottom(side,foot,shin):
 coords,w=soles[side];fz=coords@np.array(foot.to_matrix()[2]);lz=coords@np.array(shin.to_matrix()[2])
 return float((fz+(lz-fz)*w).min())
prev={};diagnostics=[];arm_samples=[]
def pulse(t,center,width):
 return max(0,1-abs(t-center)/width)**2
PLANTS={
 'L':[(48,54,-38),(56,65,32),(69,73,1),(75,81,-36),(86,90,-44),(92,98,-23),
      (101,104,-22),(107,110,-9),(112,114,-12),(116,127,1),(129,132,30),(146,150,9),(152,153,13),(170,180,-36)],
 'R':[(34,47,35),(48,54,43),(57,66,-41),(75,80,45),(86,89,35),(92,98,38),
      (102,104,47),(108,109,-80),(113,114,42),(128,132,-24),(146,150,-8),(154,168,1),(170,180,27)]}
SWINGS={
 'L':{45:1,46:4,47:2,55:5,66:3,67:2,74:3,82:3,91:4,99:4,100:6,105:3,106:4,111:2,115:3,128:3,151:3,169:4},
 'R':{47:2,55:3,56:4,67:2,74:2,81:2,90:1,91:2,99:2,100:1,105:1,107:5,110:1,111:4,112:2,151:2,153:2,169:2}}
corrections=[Q() for _ in range(180)]
def bake(f):
 x,z,yaw,ch,look,lean,cant,roll=interp(BODY,f);feet=list(interp(FEET,f));arms=interp(ARMS,f)
 lean+=interp([(1,0),(138,0),(142,11),(144,7),(148,-10),(150,-8),(153,0),(157,-7),(159,-8),(162,-7),(166,0)],f)[0]
 if 100<=f<=115:
  yaw,ch,look=interp([(100,-84,-58,-61),(101,-98,-88,-77),(102,-119,-124,-110),(103,-151,-161,-153),
   (104,-192,-204,-198),(105,-236,-247,-242),(106,-279,-288,-281),(107,-320,-320,-309),
   (109,-367,-347,-327),(110,-391,-378,-357),(111,-423,-416,-395),(113,-461,-453,-437),(115,-444,-429,-427)],f)
 if 130<=f<=148:
  yaw,ch,look=interp([(130,-467,-472,-445),(132,-461,-493,-477),(133,-480,-521,-514),
   (134,-523,-564,-562),(135,-572,-613,-612),(136,-621,-661,-661),(137,-671,-706,-707),
   (138,-719,-746,-747),(139,-761,-779,-776),(141,-811,-809,-797),(143,-833,-812,-797),
   (145,-840,-814,-795),(146,-831,-811,-795),(148,-806,-807,-796)],f)
 if 148<=f<=162:
  yaw,ch,look=interp([(148,-806,-807,-796),(149,-802,-800,-790),(151,-772,-768,-765),
   (153,-700,-690,-696),(155,-615,-601,-610),(157,-535,-529,-520),(159,-508,-510,-493),(162,-503,-507,-487)],f)
 # Plant intervals are expressed in stage coordinates. Keep the pivot foot
 # fixed between transfers. Deliberate sliding is confined to the dodge.
 for i,side in enumerate('LR'):
  j=5*i
  for start,end,px in PLANTS[side]:
   if start<=f<=end:feet[j]=px
  if f==107 and side=="L":feet[j+1]=5
  if f in SWINGS[side]:
   feet[j+2]=max(feet[j+2],SWINGS[side][f])
 # Transfer weight before releasing the second foot. Only the opening hop,
 # the two quick switches and the spin deliberately have two airborne shoes.
 support={7:('R',-6),8:('R',-6),9:('R',-6),29:('L',4),32:('L',-29),33:('L',-29),
          47:('L',-38),67:('R',-41),68:('L',1),82:('L',-36),85:('R',35),
          91:('R',38),99:('L',-23),100:('R',10),105:('L',-22),111:('R',-22),
          115:('R',42),151:('R',-8),152:('R',-8),153:('L',13),169:('L',-36)}
 if f in support:
  side,px=support[f];j=0 if side=='L' else 5;feet[j]=px;feet[j+2]=0
 # Transfer body mass across the support polygon, independently from the camera.
 y=interp([(1,0),(8,2),(17,-2),(27,0),(36,-4),(46,0),(49,-3),(53,3),(57,4),
           (65,0),(69,-6),(73,-5),(78,-4),(84,1),(88,4),(97,-3),(103,0),(105,4),
           (109,-3),(113,1),(120,-5),(126,-5),(131,2),(135,1),(142,-2),(148,0),
           (153,-2),(157,-6),(162,-6),(166,-4),(170,1),(180,0)],f)[0]
 # Both horizontal axes of an ankle stay fixed until toe-off. The ankle may
 # rise around the heel/toe rocker. The sole-height solve follows below.
 for i,side in enumerate('LR'):
  j=5*i
  if diagnostics and feet[j+2]==0 and diagnostics[-1][side][1]==0:
   feet[j:j+2]=diagnostics[-1][side][2:4]
 rotations={};positions={};ground={};legs=[]
 def put(n,q):
  par=P[n].parent
  parent=rotations.get(par.name,Q()) if par else Q()
  rotations[n]=q
  positions[n]=positions[par.name]+parent@(rest[n]-rest[par.name]) if par and par.name in positions else root
  local=axis[n].inverted()@parent.inverted()@q@axis[n]
  if n in prev and prev[n].dot(local)<0:local.negate()
  prev[n]=local.copy();p=P[n];p.rotation_mode='QUATERNION';p.rotation_quaternion=local
  p.keyframe_insert('rotation_quaternion',frame=f,group=n)
 # Coarse pelvis balance before the two thigh-clearance passes.
 cant+=interp([(1,0),(30,0),(35,10),(64,9),(69,-2),(72,-2),(77,11),(98,7),(104,0),(109,13),(111,1),(115,0),(120,15),(125,16),(129,3),(133,0),(138,-21),(142,0),(154,0),(158,12),(162,14),(166,7),(175,10)],f)[0]
 tuck=interp([(1,-23),(3,-27),(7,-4),(17,-8),(26,-24),(31,0),(53,0),(57,-14),(62,-13),(67,0),(93,0),(98,-15),(102,0),(106,-14),(110,-18),(111,-47),(112,-28),(114,1),(145,0),(148,-38),(152,-34),(153,-35),(154,-27),(155,0)],f)[0]
 if 102<=f<=114:
  cant,tuck=interp([(102,7,0),(105,-4,-7),(107,0,-8),(109,12,1),(110,5,-11),(112,5,-23),(114,5,0)],f)
 if 133<=f<=143:
  cant,tuck=interp([(133,4,0),(135,-15,-5),(136,-21,-12),(137,6,-20),(138,41,2),(139,36,3),(141,11,-4),(143,-3,0)],f)
 if 151<=f<=164:
  cant,tuck=interp([(151,12,-35),(153,0,-18),(154,-5,-14),(155,4,-16),(156,24,-15),(157,39,-6),(159,46,0),(162,45,0),(164,29,-5)],f)
 hip=corrections[f-1]@Y(cant)@Z(yaw)@X(tuck)
 if 133<=f<=143 and step<3:
  # Rotate the inclined pelvis around the stage vertical. This carries the kick
  # through camera depth before the profile extension instead of after it.
  tilt=interp([(133,0),(134,10),(135,9),(136,13),(137,28),(138,49),(139,50),(140,38),(141,23),(142,10),(143,0)],f)[0]
  hip=Z(yaw)@X(interp([(133,0),(135,-5),(136,-9),(137,-4),(138,1),(141,0)],f)[0])@Y(tilt)
 if 133<=f<=143 and step==3:hip=filtered[f-1]
 if 130<=f<=149 and step==3:
  # Re-pin the unwrapped *evaluated* heading after filtering the swing.
  yaw=interp([(130,-461),(131,-463),(132,-467),(133,-480),(134,-518),(135,-562),
    (136,-606),(137,-648),(138,-690),(139,-735),(140,-777),(141,-805),
    (142,-824),(143,-834),(144,-839),(145,-840),(146,-831),(147,-819),(148,-808),(149,-800)],f)[0]
  facing=hip@V((1,0,0))
  hip=Z(yaw-math.degrees(math.atan2(facing.y,facing.x)))@hip
  if 133<=f<=145:
   hip=hip@X(interp([(133,0),(135,0),(136,3),(137,8),(138,14),(139,10),(141,0),(145,0)],f)[0])
 if 105<=f<=109 and step==3:
  hip=X(interp([(105,0),(106,-16),(107,-15),(108,-6),(109,0)],f)[0])@hip
 for i,side in enumerate('LR'):
  ax,ay,lift,heading,pitch=feet[5*i:5*i+5]
  a,k,ft=[name(side,n) for n in ['UpperLeg','LowerLeg','Foot']]
  # Aim the instep along the extended shin at each impact.
  extension=interp([(1,0),(118,0),(120,1),(125,1),(127,0),(135,0),(136,.85),(137,.95),(138,1),(139,.5),(140,0),(155,0),(156,.30),(157,1),(162,1),(164,0)],f)[0]
  if (side=='R' and f<150) or (side=='L' and f>150):
   pitch=pitch*(1-extension)-extension*47
   ax+=extension*(11 if f==136 else -6 if f!=137 else 0)
   if f in range(119,126) or f in range(157,163) or f==138:
    ax+=extension*9
    ay+=extension*(32 if side=='L' else -32)
   lift+=extension*(31 if 136<=f<=139 else 6)
  if side=='R' and 133<=f<=142:
   ax,ay,lift,pitch=interp([(133,-9,-2,5,32),(134,23,-8,24,48),(135,47,-10,57,19),
    (136,77,-29,111,-34),(137,6,-81,125,-47),(138,-88,-17,136,-47),
    (139,-72,21,103,-36),(140,-37,26,74,6),(141,2,15,54,41),(142,14,9,49,62)],f)
  if side=='L' and 153<=f<=159:
   ax,ay,lift,pitch=interp([(153,13,-6,0,0),(154,34,4,12,24),(155,42,37,38,29),
    (156,-8,68,72,3),(157,-57,54,100,-32),(158,-72,38,114,-47),(159,-72,36,116,-47)],f)
  if side=='L' and 138<=f<=145:
   ax+=interp([(138,0),(141,10),(143,7),(145,0)],f)[0]
   ay+=interp([(138,0),(141,-14),(143,-7),(145,0)],f)[0]
  if side=='R' and 105<=f<=112:
   ax,ay=interp([(105,52,-12),(106,-1,-25),(107,-58,-15),(108,-80,5),(109,-80,5),(110,-62,14),(111,-22,12),(112,12,14)],f)
  if 101<=f<=114:
   heading=interp([(101,-93,-102),(102,-112,-129),(103,-147,-164),(104,-185,-207),(105,-228,-250),
     (106,-271,-294),(107,-305,-341),(108,-310,-391),(109,-306,-421),(110,-337,-437),(111,-385,-447),(112,-426,-451),(114,-451,-450)],f)[i]
  if 129<=f<=145:
   heading=interp([(129,-439,-449),(131,-479,-481),(132,-511,-523),(133,-549,-564),(134,-587,-573),
   (135,-628,-620),(136,-669,-668),(137,-707,-717),(138,-741,-764),(139,-772,-800),(141,-810,-824),(145,-810,-814)],f)[i]
  if 149<=f<=159:
   heading=interp([(149,-805,-815),(150,-800,-809),(151,-778,-789),(152,-745,-755),(153,-700,-716),
    (154,-651,-674),(155,-597,-633),(156,-541,-598),(157,-493,-576),(158,-463,-568),(159,-454,-567)],f)[i]
  foot=Z(heading)@X(pitch)
  offset=hip@(rest[a]-rest[H]);target=V((ax,ay,lift-bottom(side,foot,foot)))
  reach=(rest[k]-rest[a]).length+(rest[ft]-rest[k]).length-.32
  if lift<.001:
   z=min(z,target.z-offset.z+sqrt(max(1,reach**2-(ax-x-offset.x)**2-(ay-y-offset.y)**2)))
  legs.append((side,a,k,ft,foot,heading,offset,target,lift))
 root=V((x,y,z))
 put(H,hip);P[H].location=axis[H].inverted()@((root-rest[H])*.01);P[H].keyframe_insert('location',frame=f,group=H)
 for side,a,k,ft,foot,heading,off,t,lift in legs:
  start=root+off;delta=t-start
  forward=Z(heading)@V((0,-1,0))
  if 102<=f<=113 and side=='R':
   forward=Z(interp([(102,-122),(103,-163),(104,-205),(105,-249),(106,-295),(107,-344),(108,-392),(109,-422),(111,-446),(113,-450)],f)[0])@V((0,-1,0))
  if 102<=f<=113 and side=='L':
   forward=Z(interp([(102,-100),(103,-128),(104,-166),(105,-203),(106,-247),(107,-278),
    (108,-292),(109,-303),(110,-336),(111,-376),(112,-416),(113,-451)],f)[0])@V((0,-1,0))
  if 149<=f<=159:
   forward=Z(interp([(149,-805,-815),(151,-775,-779),(152,-741,-744),(153,-704,-707),(154,-662,-669),
    (155,-620,-630),(156,-576,-595),(157,-529,-572),(158,-485,-568),(159,-454,-567)],f)[0 if side=='L' else 1])@V((0,-1,0))
  pole=forward*max(6,-delta.z)+V((0,0,max(0,forward.dot(delta))))
  for iteration in range(10):
   q1,q2,knee,ankle=chain(a,k,ft,start,t,pole)
   error=lift-ankle.z-bottom(side,foot,q2)
   if abs(error)<.00001 or (t-ankle).length>.15:break
   t.z+=error
  if side=='R' and 133<=f<=143:
   mix,az,thigh,shin,instep=interp([(133,0,213,58,-14,31),(134,.48,193,63,3,38),
    (135,.91,169,54,16,27),(136,1,129,59,47,1),(137,1,66,93,83,-27),
    (138,1,11,116,113,-48),(139,.98,-19,104,78,-30),(140,.85,-42,91,33,2),
    (141,.5,-40,73,-4,30),(142,.16,-20,60,-25,53),(143,0,-8,52,-42,57)],f)
   facing=Z(az-90)
   q1=q1.slerp(facing@X(-thigh),mix);q2=q2.slerp(facing@X(-shin),mix)
   foot=foot.slerp(facing@X(instep),mix)
   knee=start+q1@(rest[k]-rest[a]);ankle=knee+q2@(rest[ft]-rest[k])
  put(a,q1);put(k,q2);put(ft,foot);put(name(side,'ToeBase'),foot)
  ground[side]=[round(ankle.z+bottom(side,foot,q2),5),round(lift,3),*[round(u,3) for u in ankle],round(knee.z,3)]
 for part,amt in [('Spine',.68),('Chest',.88),('UpperChest',1)]:
  put(name('C',part),Y(lean*amt+cant*(1-amt))@Z(yaw+(ch-yaw)*amt))
 put(name('C','Neck'),Y(.45*lean+.55*roll)@Z((ch+look)/2))
 head=Y(roll)@Z(look)@X(4 if f<25 else -2)
 put(name('C','Head'),head)
 for i,side in enumerate('LR'):
  sign=1-2*i;across,front,up,grip=arms[4*i:4*i+4]
  sh,a,k,hand=[name(side,n) for n in ['Shoulder','UpperArm','LowerArm','Hand']]
  shoulder=Y(lean)@Z(ch-sign*max(0,front-27)*.62)@Y(-sign*max(0,up)*.3)
  put(sh,shoulder);start=positions[sh]+shoulder@(rest[a]-rest[sh])
  target=positions[sh]+Z(ch)@V((sign*across,-front,up))
  pole=Z(ch)@V((sign*.66,.38,-1))
  # Screen-plane counterbalance in the fixed camera, with a leading / trailing hand.
  if 102<=f<=115:
   if side=='L':
    mix,tx,ty,tz=interp([(102,0,0,0,0),(105,1,46,-17,46),(107,1,24,-24,13),(109,1,3,-26,10),(110,1,7,-22,11),(113,0,0,0,0)],f)
   else:
    mix,tx,ty,tz=interp([(102,0,0,0,0),(105,1,-37,14,74),(109,1,48,12,96),(110,1,44,16,93),(113,0,0,0,0)],f)
   target=target.lerp(V((tx,ty,tz)),mix)
  if f>=116:
   extension,lx,ly,lz,rx,ry,rz=interp([
    (116,0,0,0,0,0,0,0),(119,1,7,-32,-9,-40,6,0),(125,1,8,-32,-9,-40,6,-1),
    (128,0,0,0,0,0,0,0),(130,1,38,-10,0,-26,11,-16),(131,1,39,-10,0,-26,11,-16),
    (133,0,0,0,0,0,0,0),(136,0,0,0,0,0,0,0),(138,1,39,-12,-14,-30,-14,4),
    (140,1,41,-13,-19,-37,13,3),(143,1,43,-15,-14,-39,9,5),(145,1,31,-18,1,-35,14,7),
    (148,1,-26,-20,-17,36,16,-12),(150,1,-26,-20,-13,36,16,-9),
    (153,0,0,0,0,0,0,0),(155,0,0,0,0,0,0,0),(157,1,-43,4,11,44,-8,-15),
    (162,1,-43,4,11,44,-8,-15),(165,0,0,0,0,0,0,0)],f)
   target=target.lerp(start+V((lx,ly,lz) if side=='L' else (rx,ry,rz)),extension)
  if 128<=f<=166:
   # Offset wrists from the shoulder in chest space. Lead hand crosses the guard,
   # rear elbow opens after the kick, both forearms compress on impact.
   mix,lx,ly,lz,rx,ry,rz=interp([
    (128,0,10,-24,1,-10,-24,0),(130,.85,22,19,-2,-9,-27,-10),
    (133,1,6,-26,7,-5,-23,8),(135,1,4,-24,5,-6,-26,7),
    (138,1,-14,-29,-12,12,-25,-2),(140,1,12,12,-11,-4,-26,2),
    (142,1,19,37,-25,-6,-29,-1),(144,1,20,36,-20,-8,-25,1),
    (146,1,21,24,-9,-5,-23,-8),(148,1,17,29,-16,-13,-33,-29),
    (150,1,17,21,-17,-12,-26,-21),(153,1,16,-9,-16,-13,-28,0),
    (155,1,16,-20,4,-17,-12,-10),(157,1,32,-16,10,-36,21,-17),
    (159,1,37,-16,10,-40,21,-17),(162,1,37,-16,10,-40,21,-17),(166,0,8,-24,2,-8,-20,0)],f)
   target=target.lerp(start+Z(ch)@V((lx,ly,lz) if side=='L' else (rx,ry,rz)),mix)
   grip=max(grip,interp([(128,.3),(134,.89),(138,.92),(142,.74),(149,.5),(156,.48),(165,.25)],f)[0])
  q1,q2,elbow,wrist=chain(a,k,hand,start,target,pole,True)
  put(a,q1);put(k,q2)
  handrot=q2
  if side=='L' and 6<=f<=27:
   wave=interp([(6,0,0),(9,1,-15),(12,1,14),(15,1,-16),(18,1,17),(21,1,-9),(24,.7,10),(27,0,0)],f)
   handrot=q2.slerp(Y(wave[1]-90)@X(-85),wave[0])
  if side=='L' and f>=170:handrot=q2.slerp(Y(-118)@X(-85),interp([(170,0),(174,.92)],f)[0])
  if side=='L' and 106<=f<=112:handrot=q2.slerp(Y(91),interp([(106,0),(108,1),(110,1),(112,0)],f)[0])
  put(hand,handrot)
  for j,finger in enumerate(['Index','Middle','Ring','Little','Thumb']):
   q=handrot
   for m in range(1,4):
    angle=[64,88,55][m-1]*grip+5
    if j==4:q=q@X(12+grip*13)@Z(sign*(13+grip*13))
    else:q=q@Y(sign*angle)@Z((1-grip)*sign*(j-1.4)*5 if m==1 else 0)
    put(name(side,finger+str(m)),q)
 for strand in range(5):
  q=head
  for j in range(4):
   delay=2+j+abs(strand-2)*.4
   earlier=interp(BODY,f-delay);swing=earlier[4]-look
   drag=min(35,abs(swing)*.24)+max(0,earlier[1]-z)*.62+2.5*sin(f*.34-j)
   drag+=interp([(1,5),(15,7),(24,3),(30,0),(35,10),(42,0),(49,21),(54,8),(61,25),(69,1),(77,27),(84,3),(95,18),(99,2),(107,22),(113,0),(121,9),(131,24),(136,7),(144,23),(148,54),(151,10),(157,41),(159,43),(161,38),(165,18),(174,0)],f-delay*.35)[0]
   if f>=128:
    drag+=interp([(128,0),(134,7),(138,14),(142,16),(145,8),(148,10),(152,3),(156,7),(159,11),(163,8),(170,0)],f-j*.4)[0]
   bend=(drag+4)*(.95 if j==0 else .26)
   floor=26+abs(strand-2)*3
   if j==0:
    bend=max(bend,floor)
    bend+=interp([(105,0),(108,18),(109,28),(110,15),(113,0)],f)[0]
   if j==1:bend-=max(0,floor-(drag+4)*.95)*.91
   if j>0 and 154<=f<=165:bend*=interp([(154,1),(157,.6),(161,.72),(165,1)],f)[0]
   q=q@X(bend)@Y(max(-12,min(12,swing*.12))+(strand-2)*.35)
   put(f'Cascade_{strand}_{j}',q)
 blink=max(pulse(f,t,2.4) for t in [14,28,82,111,148,176])
 smile=interp([(1,.45),(10,.79),(20,.73),(31,0),(170,0),(180,.2)],f)[0]
 focus=interp([(1,0),(25,0),(34,.62),(105,.76),(120,.94),(163,.85),(175,.24),(180,.2)],f)[0]
 shout=max(pulse(f,t,w) for t,w in [(49,4),(53,3),(77,4),(121,6),(138,5),(158,5)])
 for key,value in dict(EYE_Close=blink,MTH_Joy=smile,BRW_Joy=smile*.45,BRW_Angry=focus,EYE_Angry=focus*.49*(1-blink),MTH_A=shout*.78,MTH_E=shout*.19).items():
  kb=face.key_blocks['Fcl_'+key];kb.value=value;kb.keyframe_insert('value',frame=f)
 arm_samples.append(rotations)
 contact(f,root,ground,feet)
 diagnostics.append(dict(frame=f,hips=list(root),yaw=yaw,**ground))
for step in range(4):
 arm_samples.clear();diagnostics.clear();prev.clear()
 for f in range(1,181):bake(f)
 if step<2:corrections=[a@b for a,b in zip(motion.stabilize(arm_samples,rest),corrections)]
 if step==2:
  raw=[sample[H] for sample in arm_samples]
  filtered=continuity.mellow(raw[:],46,7,.16)
  corrections=[(q@r.inverted()@c).normalized() for q,r,c in zip(filtered,raw,corrections)]
# Smooth the arm bend plane through rapid changes of pole direction in world
# space. Rebuild local transforms afterwards, maintaining the rest lengths.
for side in 'LR':
 shoulder=name(side,'Shoulder')
 for part in ['UpperArm','LowerArm','Hand']:
  n=name(side,part)
  for sample in arm_samples:sample['raw'+n]=sample[n].copy()
  last=None
  for i,sample in enumerate(arm_samples):
   def at(t):return arm_samples[min(179,max(0,t))]['raw'+n]
   center=at(i);q=center.copy()
   for j,w in ((1,.245),(2,.054)):
    a=at(i-j).copy();d=at(i+j).copy()
    if a.dot(center)<0:a.negate()
    if d.dot(center)<0:d.negate()
    q=Q(tuple(q[k]+w*(a[k]+d[k]-2*center[k]) for k in range(4)))
   q.normalize()
   # Preserve straight impact lines on the authored punch holds.
   if (side=='L' and i+1 in (53,54,77,78,79,80)) or (side=='R' and i+1 in (49,50,58)):
    q=q.slerp(center,.94)
   if i and q.dot(arm_samples[i-1][n])<0:q.negate()
   if i:
    previous=arm_samples[i-1][n]
    angle=previous.rotation_difference(q).angle
    if angle>rad(68):q=previous.slerp(q,rad(68)/angle)
   sample[n]=q
   local=axis[n].inverted()@sample[P[n].parent.name].inverted()@q@axis[n]
   if last and last.dot(local)<0:local.negate()
   last=local.copy();P[n].rotation_quaternion=local
   P[n].keyframe_insert('rotation_quaternion',frame=i+1,group=n)
motion.cleanup(arm_samples,P,axis,rest,diagnostics,bottom)
# The trailing leg opens away from the lens as the striking leg sweeps across.
# Move its knee back before the foot folds up. Keep a readable side-on impact.
for f in range(133,146):
 sample=arm_samples[f-1]
 sweep,fold,raise_kick=interp([(133,0,0,0),(135,-6,4,3),(136,-6,10,5),(137,-15,20,7),
  (138,-23,26,6),(139,-18,20,2),(140,-10,10,0),(142,0,0,0),(145,0,0,0)],f)
 for part in ('UpperLeg','LowerLeg','Foot','ToeBase'):
  n=name('R',part);sample[n]=Y(raise_kick)@Z(sweep)@sample[n]
  if part=='UpperLeg':sample[n]=X(interp([(133,0),(135,6),(136,12),(137,7),(138,0)],f)[0])@sample[n]
  n=name('L',part);sample[n]=X(fold if part=='UpperLeg' else -fold*.42)@sample[n]
continuity.finish(arm_samples,P,axis,rest,diagnostics,bottom)
# Re-evaluate shadow anchors from the final, constrained FK rather than the IK goals.
for i,(d,r) in enumerate(zip(diagnostics,arm_samples)):
 root=V(d['hips']);feet=list(interp(FEET,i+1))
 for j,side in enumerate('LR'):
  a,k,ft=[name(side,n) for n in ('UpperLeg','LowerLeg','Foot')]
  knee=root+r[H]@(rest[a]-rest[H])+r[a]@(rest[k]-rest[a]);ankle=knee+r[k]@(rest[ft]-rest[k])
  d[side]=[ankle.z+bottom(side,r[ft],r[k]),d[side][1],*ankle,knee.z]
  direction=r[ft]@V((0,-1,0))
  feet[5*j+3]=math.degrees(math.atan2(direction.x,-direction.y))
 contact(i+1,root,d,feet)
skirt.solve(rig,folder,diagnostics)
for obj in (rig,face):
 act=obj.animation_data.action
 for layer in act.layers:
  for strip in layer.strips:
   for bag in strip.channelbags:
    for curve in bag.fcurves:
     for key in curve.keyframe_points:
      key.interpolation='BEZIER';key.handle_left_type=key.handle_right_type='AUTO_CLAMPED'
for f,n in [(1,'Salute'),(35,'Guard'),(48,'Cross'),(53,'Jab'),(63,'Rise'),(69,'Chamber'),(77,'Drive'),(86,'Parry'),(109,'Slide'),(121,'Side kick'),(133,'Liftoff'),(138,'Whirl'),(146,'Land'),(158,'Return kick'),(175,'Resolve')]:s.timeline_markers.new(n,frame=f)
(folder/'trajectory.json').write_text(json.dumps(diagnostics,indent=1))
measure.run(folder)
if final:
 report=json.loads((folder/'audit.json').read_text())
 assert report['ground_mm']<.5 and report['min_sole_mm']>-.5 and not report['collision_frames']
 assert report['min_hem_mm'][0]>0
 assert report['sign_flips']==0 and abs(report['spin_deg']+360)<.01
 assert max(report['peaks'][k][1][0] for k in ('world','local'))<50
s.frame_set(1);s.render.filepath='//frames/';s.eevee.taa_render_samples=16
b.ops.wm.save_as_mainfile(filepath=str(W/'azure_magus_action.blend'))
if final:
 shutil.copy2(W/'azure_magus_action.blend',OUT/'azure_magus_action.blend')
 b.ops.object.select_all(action='DESELECT')
 for o in character:o.select_set(True)
 b.context.view_layer.objects.active=rig
 b.ops.export_scene.gltf(filepath=str(W/'blender_bake.glb'),use_selection=True,export_format='GLB',export_animations=True,export_animation_mode='SCENE',export_frame_range=True,export_force_sampling=True,export_morph=True)
elif 'audit' not in args:
 cam.data.ortho_scale=2.27*39/37;s.render.resolution_x=468;s.render.resolution_y=444
 s.eevee.taa_render_samples=3
 for f in sorted({15,36,49,70,78,109,121,138,142,148,159,180,*range(130,166,2)}):
  s.frame_set(f);s.render.filepath=str(folder/f'{f:03}.png');b.ops.render.render(write_still=True)

