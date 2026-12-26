"""Run with Blender in background. Solve the score, check evaluated meshes, photograph both angles."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from base import *
def bake(f):
 x,d,z,yaw,ch,look,lean,nod=interp(BODY,f)
 y=-d;feet=[k for track in FEET for k in interp(track,f)];arms=interp(ARMS,f)
 rotations={};positions={};ground={};legs=[]
 def put(n,q):
  par=P[n].parent
  parent=rotations.get(par.name,Q()) if par else Q()
  rotations[n]=q
  positions[n]=positions[par.name]+parent@(rest[n]-rest[par.name]) if par and par.name in positions else root
  local=(axis[n].inverted()@parent.inverted()@q@axis[n]).normalized()
  if n in prev and prev[n].dot(local)<0:local.negate()
  prev[n]=local.copy();p=P[n];p.rotation_mode='QUATERNION';p.rotation_quaternion=local
  p.keyframe_insert('rotation_quaternion',frame=f,group=n)
 hip=Z(yaw)@X(interp([(1,0),(127,0),(132,-18),(135,-21),(138,-21),(143,-16),(147,0)],f)[0])
 for i,side in enumerate('LR'):
  ax,ay,lift,heading,pitch=feet[5*i:5*i+5]
  a,k,ft=[name(side,n) for n in ['UpperLeg','LowerLeg','Foot']]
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
  pole=forward*max(3,-delta.z)+V((0,0,max(0,forward.dot(delta))))
  for _ in range(10):
   q1,q2,knee,ankle=chain(a,k,ft,start,t,pole)
   error=lift-ankle.z-bottom(side,foot,q2)
   if abs(error)<.00001 or (t-ankle).length>.15:break
   t.z+=error
  if side=='R' and 126<=f<=147:
   mix,thigh,shin,pitch=interp([(126,0,35,-32,0),(128,.52,50,-19,13),(131,1,74,-7,13),(132,1,78,4,4),(133,1,82,30,-28),(134,1,90,67,-70),(135,1,95,91,-91),(138,1,95,91,-91),(139,1,91,72,-73),(141,1,79,17,-12),(143,1,64,-4,7),(145,.52,51,-7,5),(147,0,41,-8,0)],f)
   q1=q1.slerp(X(-thigh),mix);q2=q2.slerp(X(-shin),mix);foot=foot.slerp(X(pitch),mix)
   knee=start+q1@(rest[k]-rest[a]);ankle=knee+q2@(rest[ft]-rest[k])
  put(a,q1);put(k,q2);put(ft,foot);put(name(side,'ToeBase'),foot)
  ground[side]=[round(ankle.z+bottom(side,foot,q2),5),round(lift,3),*[round(u,3) for u in ankle],round(knee.z,3)]
 for part,amt in [('Spine',.58),('Chest',.83),('UpperChest',1)]:
  put(name('C',part),X(lean*amt)@Z(yaw+(ch-yaw)*amt))
 put(name('C','Neck'),Z((ch+look)*.5)@X(nod*.5))
 head=Z(look)@X(nod);put(name('C','Head'),head)
 hands={}
 for i,side in enumerate('LR'):
  sign=1-2*i;across,front,up,grip,inward,elev,roll,swivel,aim=arms[9*i:9*i+9]
  sh,a,k,hand=[name(side,n) for n in ['Shoulder','UpperArm','LowerArm','Hand']]
  shoulder=X(lean)@Z(ch-sign*max(0,front-29)*.78)
  put(sh,shoulder);start=positions[sh]+shoulder@(rest[a]-rest[sh])
  target=positions[name('C','UpperChest')]+V((sign*across,-front,up+7))
  line=(target-start).normalized()
  down=V((0,line.z,-line.y)) if line.y>0 else V((0,-line.z,line.y))
  # Let the cloth sleeve clear the ribs. Keep the elbow low as the wrist extends.
  need=19.75
  for angle in np.arange(swivel,max(swivel+.25,61),.5):
   pole=Q(line,sign*rad(angle))@down
   _,_,e,_=chain(a,k,hand,start,target,pole,True)
   if math.hypot(e.x-root.x,(e.y-root.y+lean*.25)*1.03)>=need or swivel>60:break
  q1,q2,elbow,wrist=chain(a,k,hand,start,target,pole,True)
  # Neutral palm faces the centre. Split axial rotation over radius and wrist.
  desired=Z(-sign*(90+inward))@Y(-sign*elev)@X(roll)
  along=(wrist-elbow).normalized()
  neutral=(desired@V((sign,0,0))).rotation_difference(along)@desired
  handrot=neutral.slerp(desired,aim)
  q2=q2.slerp(neutral,.62)
  put(a,q1);put(k,q2);put(hand,handrot)
  for j,finger in enumerate(['Index','Middle','Ring','Little','Thumb']):
   q=handrot
   for m in range(1,4):
    angle=[71,88,55][m-1]*grip+3
    if j==4:q=q@Y(sign*grip*[46,-16,-9][m-1])@Z(sign*([13,10,9][m-1]+grip*[38,26,26][m-1]))
    else:q=q@Y(sign*angle)@Z(sign*(j-1.4)*(1.2-grip*3.9) if m==1 else 0)
    put(name(side,finger+str(m)),q)
  hands[side]=dict(elbow=list(elbow),wrist=list(wrist),index=list(positions[name(side,'Index1')]),little=list(positions[name(side,'Little1')]),bend=math.degrees((wrist-elbow).angle(handrot@V((sign,0,0)))))
 for strand in range(5):
  q=head
  for j in range(4):
   lag=1.4+j*1.24+abs(strand-2)*.28
   earlier=interp(BODY,f-lag);swing=earlier[4]-ch
   impulse=interp([(1,0),(19,0),(32,9),(39,0),(67,0),(74,8),(116,10),(123,5),(131,14),(138,10),(147,19),(155,0),(161,0),(165,27),(169,13),(174,1),(190,2),(204,0)],f-lag*.5)[0]
   bend=[23,-13,1,1][j]+(impulse+2*sin(f*.32-j)+max(0,earlier[2]-z))*(.45 if j==0 else .26)
   q=q@X(bend)@Y(swing*.23+(strand-2)*.5)
   put(f'Cascade_{strand}_{j}',q)
 blink=max(pulse(f,t,2.8) for t in [6,21,57,120,151,198])
 smile=interp([(1,.27),(18,.12),(30,0),(189,0),(204,.31)],f)[0]
 focus=interp([(1,0),(18,.18),(35,.55),(68,.7),(90,.96),(118,.98),(124,.79),(136,1),(151,.68),(164,1),(174,.86),(190,.31),(204,0)],f)[0]
 shout=max(pulse(f,t,w)*power for t,w,power in [(116,4,.57),(136,5,.66),(165,6,1)])
 for key,value in dict(EYE_Close=blink,MTH_Joy=smile,BRW_Joy=smile*.45,BRW_Angry=focus,EYE_Angry=focus*.56*(1-blink),MTH_A=shout*.95,MTH_E=shout*.19).items():
  kb=face.key_blocks['Fcl_'+key];kb.value=value;kb.keyframe_insert('value',frame=f)
 contact(f,root,ground,feet)
 diagnostics.append(dict(frame=f,hips=list(root),yaw=yaw,hands=hands,**ground))
for f in range(1,205):bake(f)
skirt.solve(rig,folder,diagnostics)
for obj in (rig,face):
 for layer in obj.animation_data.action.layers:
  for strip in layer.strips:
   for bag in strip.channelbags:
    for curve in bag.fcurves:
     for key in curve.keyframe_points:key.interpolation='LINEAR'
for f,n,en in POSES:s.timeline_markers.new(n+' | '+en,frame=f)
(folder/'trajectory.json').write_text(json.dumps(diagnostics,indent=1))
measure.run(folder)
if final:
 audit=json.loads((folder/'audit.json').read_text())
 assert audit['ground_mm']<1 and audit['min_sole_mm']>-.5 and not audit['collision_frames'] and not audit['triangle_pairs']
 assert not audit['sign_flips'] and not audit['airborne']
 assert not any(row['cross'] or row['torso'] for row in audit['frames'])
s.frame_set(1);s.render.filepath='//frames/';s.eevee.taa_render_samples=16;s.render.image_settings.compression=15
if final:
 b.ops.wm.save_as_mainfile(filepath=str(OUT/'azure_magus_wingchun.blend'))
 b.ops.object.select_all(action='DESELECT')
 for o in character:o.select_set(True)
 b.context.view_layer.objects.active=rig
 b.ops.export_scene.gltf(filepath=str(W/'blender_bake.glb'),use_selection=True,export_format='GLB',export_animations=True,export_animation_mode='SCENE',export_frame_range=True,export_force_sampling=True,export_morph=True)
else:b.ops.wm.save_as_mainfile(filepath=str(W/'trial.blend'))
if 'audit' not in args:
 size=640 if final else 352
 s.render.resolution_x=size;s.render.resolution_y=int(size*1.125)
 s.eevee.taa_render_samples=12 if final else 3
 for view in ['Hero','Profile']:
  c=s.camera=b.data.objects[view];c.data.lens=64*16/9*1.125
  for f,_,_ in POSES:
   s.frame_set(f);s.render.filepath=str(folder/f'{view}{f:03}.png');b.ops.render.render(write_still=True)
