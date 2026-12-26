"""Run in Blender. Design coordinates are millimetres: right, towards camera, up."""
import bpy,bmesh,json,math,os,sys
from math import sin,cos,pi,sqrt,exp
from mathutils import Vector,Matrix
from pathlib import Path
P=Path.cwd()
atelier='--atelier' in sys.argv
out=P/('blender/atelier' if atelier else 'blender')
out.mkdir(exist_ok=True,parents=True)
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.context.preferences.filepaths.save_version=0
if atelier:bpy.context.preferences.filepaths.file_preview_type='NONE'
bpy.ops.import_scene.gltf(filepath=str(P/'work/base.glb'))
D=bpy.data; rig=next(o for o in D.objects if o.type=='ARMATURE')
face=D.objects['Face'];body=D.objects['Body']
for ob in list(D.objects):
 if ob not in (face,body,rig):D.objects.remove(ob,do_unlink=True)
rot=Matrix.Rotation(pi,4,'Z')
for o in (face,body):o.data.transform(rot,shape_keys=True)
rig.data.transform(rot)
g=json.load(open(P/'work/base.json'))
names=g['meshes'][0]['primitives'][0]['extras']['targetNames']
for k,n in zip(list(face.data.shape_keys.key_blocks)[1:],names):k.name=n.split('000_00_')[-1]
sys.path.insert(0,str(P/'scripts'))
from sculpt import apply
apply(face)
if atelier:
 import atelier_model as art
 art.refine_face(face)
joy=json.loads((P/'studio/src/engine/joy.json').read_text())
# Store runnable previews in the project without animating the exported bind pose.
preview=D.texts.new('Expression previews.py')
preview.write('import bpy\njoy='+repr(joy)+'''

def show(preset="rest"):
    keys=bpy.data.objects["Face"].data.shape_keys.key_blocks
    values={"happy":joy,"smile":joy,"rest":{},"happy_A":dict(joy,MTH_Joy=.452,MTH_Fun=.284,MTH_A=.32016),
            "happy_E":dict(joy,MTH_Joy=.4424,MTH_Fun=.2738,MTH_E=.367908)}[preset]
    for k in list(keys)[1:]:
        k.value=values.get(k.name[4:],0)
show("happy_A")
''')
H='J_Bip_C_Head';C='J_Bip_C_UpperChest';B='J_Bip_C_Chest';S='J_Bip_C_Spine';PIV='J_Bip_C_Hips'
def pos(p):return Vector((p[0],-p[1],p[2]))*.001
bpy.context.view_layer.objects.active=rig;rig.select_set(True);bpy.ops.object.mode_set(mode='EDIT')
eb=rig.data.edit_bones
for k in list(eb):
 if 'HairJoint' in k.name or 'Hood' in k.name:eb.remove(k)
for j in range(5):
 parent=eb[H]
 for i in range(4):
  k=eb.new(f'Cascade_{j}_{i}');k.head=pos(((j-2)*44,-99-i*25,1420-120*i));k.tail=k.head+Vector((0,.025,-.12));k.parent=parent;parent=k
if atelier:art.add_controls(eb, H, pos)
bpy.ops.object.mode_set(mode='OBJECT')
mats={}
colors={'Midnight':'232943','Trim':'fdfbf6','Stocking':'30334a','Glint':'fcfeff','Silver':'a6b4c5','Steel':'515870','Onyx':'1c2131','Crown':'536f93','Rose':'ffdfd2','BlouseShade':'d1c7c4','Velvet':'1f2743','Seam':'26344f','Hem':'1a2237','Clavicle':'ebbeae','Cravat':'27355b'}
def mat(n):
 if n in mats:return mats[n]
 m=D.materials.new(n);mats[n]=m
 if not m.node_tree:m.use_nodes=True
 node=m.node_tree.nodes.get('Principled BSDF');node.inputs['Roughness'].default_value=.76
 if n in colors:
  c=[(v/255)**2.2 for v in bytes.fromhex(colors[n])]+[1];node.inputs['Base Color'].default_value=c;m.diffuse_color=c
 else:
  source=P/f'work/atelier_maps/{n}.png'
  if not atelier or not source.exists():source=P/f'tex/{n}.png'
  a=m.node_tree.nodes.new('ShaderNodeTexImage');a.location=(-390,250);a.image=D.images.load(str(source));a.image.pack()
  m.node_tree.links.new(a.outputs[0],node.inputs['Base Color'])
  if n in ['Lashes','Brows','Liner','Extra','Catchlight','Obsidian','Penny','Silk','Fringe','Under','Braid']:
   m.node_tree.links.new(a.outputs[1],node.inputs['Alpha']);m.surface_render_method='DITHERED'
 return m
for i,n in enumerate(['Mouth','White','Liner','Lashes','Brows','Obsidian','Catchlight','Porcelain','Extra']):face.data.materials[i]=mat(n)
body.data.materials.append(mat('Nape'))
nape_index=len(body.data.materials)-1
bm=bmesh.new();bm.from_mesh(body.data)
def keep(f):
 x,y,z=f.calc_center_median()*1000
 return f.material_index==3 or (f.material_index==0 and (z<865 or (z>1238 and abs(x)<76) or abs(x)>(507 if atelier else 532)))
bmesh.ops.delete(bm,geom=[f for f in bm.faces if not keep(f)],context='FACES')
bmesh.ops.bisect_plane(bm,geom=list(bm.verts)+list(bm.edges)+list(bm.faces),dist=.00001,plane_co=(0,0,.419),plane_no=(0,0,1))
for f in bm.faces:
 x,y,z=f.calc_center_median()*1000
 if f.material_index==0 and z<865:f.material_index=1 if z<419 else 2
 if f.material_index==0 and z>1238 and abs(x)<76:f.material_index=nape_index
if atelier:
 # The starter body has angular fingertips. Keep the original joint weights,
 # add a smoothly interpolated ring inside each knuckle and round the nail bed.
 hand_edges=[e for e in bm.edges if min(abs(v.co.x) for v in e.verts)>.493]
 bmesh.ops.subdivide_edges(bm,edges=hand_edges,cuts=1,smooth=.62,use_grid_fill=True)
 # A midpoint can inherit weights from six neighbouring phalanges. Resolve
 # these here, so Blender and the four-influence WebGL skin use the same rig.
 deform=bm.verts.layers.deform.active
 for v in bm.verts:
  weights=v[deform]
  if len(weights)<=4:continue
  ordered=sorted(weights.items(),key=lambda pair:-pair[1])
  total=sum(weight for _,weight in ordered[:4])
  for index,_ in ordered[4:]:del weights[index]
  for index,weight in ordered[:4]:weights[index]=weight/total
bm.to_mesh(body.data);bm.free()
for i,n in enumerate(['Skin','Stocking','Rose','Penny']):body.data.materials[i]=mat(n)
def clamp(t):return max(0,min(1,t))
def blend(a,b,t):return {a:1-clamp(t),b:clamp(t)}
def torso(x,d,z):
 if z>1120:return blend(B,C,(z-1120)/80)
 if z>988:return blend(S,B,(z-988)/132)
 return blend(PIV,S,(z-906)/82)
def hair(x,d,z):
 if atelier:return art.cascade_weights(x,d,z)
 j=min(4,max(0,round(x/47)+2)); t=clamp((1460-z)/120);q=max(0,min(2.999,(1340-z)/120));i=int(q)
 return blend(H,f'Cascade_{j}_0',t) if z>1340 else blend(f'Cascade_{j}_{i}',f'Cascade_{j}_{i+1}',q-i)
def spline(arr,t):
 q=clamp(t)*(len(arr)-1);i=min(int(q),len(arr)-2);u=q-i
 a,b,c,d=[arr[max(0,min(len(arr)-1,j))] for j in [i-1,i,i+1,i+2]]
 return [v+.5*u*(w-r+u*(2*r-5*v+4*w-s+u*(3*(v-w)+s-r))) for r,v,w,s in zip(a,b,c,d)]
data={}
def grid(name,m,n,fn,weight=H,uv=lambda u,v:(u,v),flip=False):
 V,F,U,W=data.setdefault(name,([],[],[],[]));start=len(V)
 for j in range(n+1):
  v=j/n
  for i in range(m+1):
   u=i/m;p=fn(u,v);V.append(pos(p));t=uv(u,v);U.append((t[0],1-t[1]))
   W.append(weight(*p) if callable(weight) else {weight:1})
   if i and j:
    k=len(V)-1;f=(k-m-2,k-m-1,k,k-1);F.append(f[::-1] if flip else f)
def ribbon(name,arr,w=H,angle=0,arch=.19,cols=8,steps=32,uv=lambda u,v:(u,v)):
 def point(u,t):
  x,d,z,r,*extra=spline(arr,t);a=extra[0] if extra else angle;q=2*u-1;h=arch*(1-q*q)*r
  if name=='Tie':
   d+=3.35*sin(3*pi*u+.7*sin(4*t))*sin(pi*u)*(.4+.6*exp(-((z-1127)/35)**2))
   x+=2.8*sin(4*t+1)*clamp((1130-z)/95)
   z+=math.copysign(1,x)*clamp((1130-z)/75)*4.6+q*1.6
  if name=='Fringe':
   # Sweep the temple pieces back past the eyelid, split the tips unequally.
   retreat=clamp((abs(x)-42)/20)*exp(-((z-1402)/57)**2)
   d-=10.5*retreat
   x+=math.copysign(2.45*retreat,x)
   r*=1-.12*retreat
   z+=q*4.1*sin(t*pi)**.65*sin(arr[-1][0]*.17)
  return x+q*r*cos(a)+h*sin(a),d-q*r*sin(a)+h*cos(a),z
 if name in ('Fringe','Silk','Under'):
  phase=sin(arr[-1][0]*.155+arr[-1][2]*.051)
  grid(name,cols,steps,point,w,lambda u,v:uv(u,v+.057*phase*sin(pi*v)),True)
 else:grid(name,cols,steps,point,w,uv,True)
def tube(name,points,weight=H,steps=32,cols=8):
 def point(u,v):
  c=spline(points,v);t=(Vector(spline(points,v+.001)[:3])-Vector(spline(points,v-.001)[:3])).normalized()
  a=t.cross(Vector((0,1,0))).normalized();b=t.cross(a)
  return Vector(c[:3])+c[3]*(a*cos(2*pi*u)+b*sin(2*pi*u))
 grid(name,cols,steps,point,weight)
def mirror(arr):return [(s*x,d,z,r,s*a) for x,d,z,r,a in arr]
if not atelier:
 # Crown with offset part, raised fringe and carved temple wisps.
 def cap(u,v):
  a=2*pi*u; th=.012+v*(1.59-.54*cos(a)+.14*sin(a)**2)
  return 101*sin(th)*sin(a),-10+121*sin(th)*cos(a),1434+125*cos(th)
 grid('Crown',72,26,cap,H,flip=True)
 for j in range(-9,10):
  a=j*.325
  def lock(u,v):
   b=a+(u-.5)*.44+.075*sin(pi*v);th=.02+v*(1.57-.52*cos(b)+.14*sin(b)**2)
   return (102+1.6*sin(pi*u))*sin(th)*sin(b),-10+(122+2*sin(pi*u))*sin(th)*cos(b),1434+127*cos(th)
  grid('Silk',7,21,lock,H,lambda u,v:(u,v*.86),True)
 for s in (-1,1):
  for k in range(3):
   off=k*10
   ribbon('Fringe',mirror([(2,17,1560,3,.1),(25+off*.4,71,1540,21,.36),(50+off,89-off*.84,1499,20,.54),(68+off,76-off*1.5,1432,14,.87),(66+off*.80,65-off*1.22,1369,13,.96),(65+off*.84,58-off*1.53,1325,10,.84),(46+off*1.34,56-off*1.6,1291+11*k,.12,.37)]))
  for k in range(2):
   ribbon('Fringe',mirror([(0,24,1560,2,.1),(24,78,1537,20,.32),(46+k*9,98-k*6,1494,17,.52),(49+k*10,96-k*10,1454,11,.5),(45+k*12+s*2,94-k*10,1425-12*k+s*5,.25,.48)]))
  ribbon('Fringe',mirror([(1,26,1561,2,.1),(16,81,1536,19,.18),(27,108,1494,17,.3),(29,109,1455,7,.32),(28+s*2,102,1423+4*s,.2,.4)]))
  ribbon('Fringe',mirror([(61,79,1463,6,.4),(70,70,1411,6,.5),(66,76,1386,4,.43),(58,80,1374,.15,.4)]))
 for x,w,tip,z in [(-12,16,-3,1412),(11,16,6,1415),(-3,15,12,1403)]:
  ribbon('Fringe',[(0,16,1560,2),(x*.72,72,1543,w*.8),(x,106,1510,w),(x-5,114,1468,w*.99),(x*.58+tip*.42-5,111,1435,w*.68),(tip,105,z,.19)],arch=.24)
 tube('Fringe',[(0,63,1545,.75),(-12,56,1568,4),(-11,46,1587,3.35),(1,38,1602,2.1),(20,31,1607,.18)],steps=45)
 # Thin relief strokes along the outside edges of the forelocks.
 for s in (-1,1):
  tube('Seam',[(s*5,69,1547,.12),(s*25,102,1509,.44),(s*30,111,1472,.46),(s*29,111,1442,.32),(s*(28+s*2),103,1423+4*s,.06)],steps=26,cols=5)
  ribbon('Fringe',mirror([(13,84,1531,1,.25),(32,106,1506,6,.31),(41,108,1477,4,.39),(38+s*1.5,105,1442,2.1,.43),(40+s*2,102,1422-s*2,.09,.46)]),arch=.24)
  tube('Silk',[(s*40,93,1500,.36),(s*52,99,1476,1.7),(s*53,93,1440,1.2),(s*57,77,1414,.06)],steps=26,cols=6)
  tube('Silk',[(s*53,88,1480,.3),(s*69,67,1430,1.6),(s*67,60,1398,1.2),(s*59,68,1377,.1)],steps=24,cols=5)
 tube('Seam',[(-11,96,1527,.12),(-15,116,1489,.33),(-12,119,1459,.53),(-2,116,1427,.38),(12,106,1403,.09)],steps=28,cols=5)
 # Two offset rows of softly waving back locks and fine loose outer strands.
 # Overlapping central cascade covers the meeting line of the back panels.
 for j in (-1,1):
  ribbon('Silk',[(2*j,-58,1542,4,pi),(19*j,-138,1477,19,pi),(27*j,-166,1392,26,pi),(19*j,-177,1301,26,pi),(31*j,-188,1172,30,pi),(14*j,-195,1070,21,pi),(j*13,-168,1007,14,pi),(j*34,-145,965-22*j,.16,pi)],hair,steps=54)
 for layer in range(2):
  for j in range(-7,8):
   q=j/7; a=abs(q);r=22-layer*3;w=sin(j*7.61+layer*1.5);depth=-142+95*a**2+layer*23
   ribbon('Silk' if layer==0 else 'Under',[(q*16,-37,1554,6,3.14),(q*83,-122+49*a*a,1500,20,pi-q*.89),(q*92,depth-14,1400,24,pi-q*.88),(q*102+w*4,depth-22,1322,r,pi-q*.68),(q*125+w*9,depth-31,1203,r+4,pi-q*.56),(q*143+w*17,depth-43+11*w,1116+w*33,r+2,pi-q*.43+.28*w),(q*122+w*28,depth-27+17*w,1022+32*a+w*21,16,pi-q*.54+.44*w),(q*95+w*46,depth+3+16*w,929+81*a+w*32+layer*24,.22,pi-q*.81+.86*w)],hair,steps=46)
 for s in [-1,1]:
  for k in range(3):
   ribbon('Silk',mirror([(80,-56,1468,9,1.6),(85,-72,1370,15,1.5),(111,-74,1280,14,1.6),(134,-87-17*k,1180+12*k,19,2.3),(151+k*9,-107-12*k,1109+10*k,13,2.6),(146+k*10,-100-16*k,1050,8,2.45),(128+k*13,-91-14*k,1027+k*8,.2,2.5)]),hair)
  tube('Silk',[(s*84,-68,1429,2),(s*109,-59,1325,2.8),(s*169,-49,1225,2.15),(s*182,-69,1156,1.6),(s*156,-74,1103,.13)],hair)
  # Curved half-up fall, radiating from the crown to the bow.
  for i in range(6):
   q=i/5
   ribbon('Silk',mirror([(3,-17,1562,3,pi),(5+q*43,-77+q*15,1544,13,pi-.3*q),(9+q*62,-123+q*29,1508,18,pi-.5*q),(12+q*81,-145+q*58,1461+q*16,17,pi-.92*q),(41+q*59,-140+q*67,1424+q*19,16,2.85-.98*q),(81+q*21,-100+q*34,1404+q*8,11,2.25-.48*q),(102,-53,1400,2,1.9)]),H,arch=.16,steps=36,uv=lambda u,v:(u,v*.73))
  # Temple underlay shaped around the ear, with a separate hairline
  ribbon('Under',mirror([(64,25,1506,11,1.44),(89,15,1460,35,1.59),(86,19,1434,30,1.57),(84,26,1410,11,1.51),(82,28,1390,.3,1.38)]))
  ribbon('Under',mirror([(65,-48,1509,16,1.6),(84,-65,1448,27,1.5),(85,-63,1397,25,1.53),(82,-59,1348,24,1.62),(69,-71,1305,4,1.65)]))
  # Fine tapered sideburns bridge the hairline and ear.
  for i in range(3):
   ribbon('Fringe',mirror([(78,16,1491,8,1.46),(92,24+i*8,1450,15,1.48),(91,21+i*8,1418,14,1.56),(85,16+i*9,1392,9,1.44),(77,10+i*12,1374-9*i,.16,1.48)]))
  # Three plaits exchanging lateral and radial positions along the temple.
  for strand in range(3):
   pts=[]
   for k in range(52):
    t=k/51;a=.59+1.56*t;phi=2*pi*(3.3*t+strand/3);q=sin(phi);rad=sin(2*phi+.08)
    depth=122*cos(a)-10
    size=min(1,.12+t*3.9,.39+(1-t)*5.5)
    pts.append((s*((104.6+rad*2.85*size)*sin(a)+q*2.05*size),depth-q*4.4*size,1521-120*t+q*5.55*size,5.56*size))
   tube('Braid',pts,steps=82,cols=10)
  # Lift a fine outer lock away from each shoulder.
  ribbon('Silk',mirror([(88,-55,1421,3,1.5),(108,-50,1328,6,1.84),(134,-42,1252,7,2.35),(168,-48,1160,9,2.56),(180,-65,1106,7,2.44),(178,-53,1062,4.7,2.6),(166,-41,1030,.13,2.67)]),hair,steps=42)
  # Pleated loops on the back of the knot.
  for side in [-1,1]:
   def loopbow(u,v):
    q=2*u-1;return s*(87+side*(28-5*q*q)*v+q*5*v),-110-21*sin(pi*v)-6*cos(9*u+.6*v)*v,1402+v*13+q*(4+12*v+5*sin(v*pi))-side*7*v
   grid('Bandeau' if side==1 else 'Rib',9,12,loopbow)
   ribbon('Rib',mirror([(88,-109,1403,6,pi),(91+side*9,-112,1378,11,pi),(94+side*14,-120,1346,10,pi),(97+side*20,-125,1312+side*7,10,pi)]))
  tube('Velvet',[(s*87,-116,1413,7),(s*87,-117,1404,10),(s*87,-116,1393,7)],steps=9)
  # Rounded outside loop, doubled under the fold with a shadow lining.
  def bow(u,v,lining=False):
   q=2*u-1
   span=(34-6*q*q)*v
   depth=12*sin(pi*v)+3.8*sin(8*u+v)*sin(pi*v)+4*q*v
   return s*(96+span+q*6*v),-53+depth-(4.8*sin(pi*v) if lining else 0),1400+q*(4+11*v+3*sin(pi*v))-7*v+2*sin(pi*v)
  grid('Rib',22,22,bow)
  grid('Velvet',22,22,lambda u,v:bow(u,v,True),flip=True)
  for side in [-1,1]:
   ribbon('Bandeau' if side==1 else 'Rib',mirror([(96,-53,1402,4,1.36),(102+side*5,-55+side*9,1380,9,1.1),(112+side*7,-61+side*18,1351,12,.85),(119+side*8,-65+side*23,1324+side*6,10,.75),(122+side*10,-69+side*24,1317+side*7,8,.69)]),arch=.37)
  tube('Midnight',[(s*98,-54,1411,6),(s*100,-54,1402,10),(s*100,-54,1393,7)],steps=12)

# Pattern blocks. Each torso section stores transverse radius, front, rear, height.
sections=[(44,46,51,1263),(116,58,64,1257),(140,83,78,1212),(137,114,80,1154),(128,117,77,1122),(106,89,76,1049),(106,78,71,991),(109,79,73,957),(100,71,68,934)]
if atelier:
 sections[2:6]=[(140,93,78,1212),(137,124,80,1154),(128,123,77,1122),(106,94,76,1049)]
def cloth(u,v):
 a=(u-.5)*2*pi;r,f,b,z=spline(sections,v);h=cos(a);fold=sin(a*13+v*3)**7*1.45*sin(pi*v)**2+2.2*sin(17*a-2*v)**5*clamp((v-.68)*4)*clamp((.85-v)*22)
 x=(r+fold)*sin(a);d=((f+b)/2+fold)*h+(f-b)/2
 if atelier and d>0:
  z-=38*clamp((94-abs(x))/28)*clamp((z-1195)/62)*clamp(d/14)
 return x,d,z-35*max(0,h)**5*max(0,1-v*3.1)**2
if not atelier:
 grid('Neck',28,16,lambda u,v:((u*2-1)*(46+31*v),40+48*v-15*(u*2-1)**2,1280-67*v+4*(u*2-1)**2),torso,flip=True)
grid('Ivory',112,36,cloth,torso,flip=True)
def loop(n,sections,w,m=72,h=9):
 def p(u,v):
  x,d,z,r,b=spline(sections,v);return x+r*sin(2*pi*u),d+b*cos(2*pi*u),z
 grid(n,m,h,p,w,flip=True)
loop('Midnight',[(0,0,965,114,84),(0,0,951,114,85),(0,0,932,115,87)],torso)
def skirt(u,v):
 a=u*2*pi;f=(u*24)%1
 a+=.016*sin(5*a+.45)+.011*sin(9*a+2.1)*v+.024*v*v
 pleat=(f if f<.8 else (1-f)*4)*(.28+.72*v**.6)*(1+.15*sin(7*a+.4))
 return (111+89*v**.82+pleat*14)*sin(a),(85+87*v**.82+pleat*13)*cos(a)-10*v,936-350*v+pleat*2+v*v*(3.6*sin(3*a)+2.1*sin(7*a+.8))
grid('Serge',240,18,skirt,PIV,flip=True)
grid('Hem',240,2,lambda u,v:tuple(a*b+c for a,b,c in zip(skirt(u,.993+.007*v),(1.001,1.001,1),(0,0,-.25))),PIV,flip=True)
for s in [-1,1]:
 arm='J_Bip_'+('L' if s==1 else 'R')+'_'
 def sleeveweight(x,d,z):
  distance=abs(x)
  if atelier and distance<235:
   # The seam is sewn into the shoulder. The sleeve cap follows less of
   # the humeral twist than the free cloth of the upper arm.
   turn=clamp((distance-62)/81)
   seam=clamp((distance-74)/52)*clamp((235-distance)/79)
   return blend(C,arm+'UpperArm',turn*(1-.395*seam*clamp((d+9)/42)))
  if distance>143:return blend(arm+'UpperArm',arm+'LowerArm',(distance-278)/78)
  return blend(C,arm+'UpperArm',(distance-62)/81)
 def sleeve(u,v):
  x,z,r=spline([(68,1249,24),(101,1241,48),(142,1238,51),(219,1236,42),(303,1235,38),(340,1235,40),(413,1234,38),(473,1235,43),(496,1235,39),(508,1235,23)],v)
  a=u*2*pi
  r+=sin(9*a+v*4)*v**3*4*clamp((1-v)*12)+2*sin(5*a+v*6)
  r+=2.6*sin(41*v+2.8*cos(a))*exp(-((v-.54)/.088)**2)+2.4*sin(7*a+v*4)*exp(-((v-.86)/.16)**2)
  axis=4-7*sin(pi*v)+10*v**2 if atelier else 4-21*v**2
  if atelier:
   z-=clamp((175-x)/42)*(6.1*clamp(sin(a)*1.7)+2.6)
   r-=clamp((158-x)/36)*3.25
  return s*x,axis+r*cos(a),z+r*sin(a)
 grid('Ivory',60,56,sleeve,sleeveweight,lambda u,v:(u*.23,v),s<0)
 if atelier:
  grid('Cuff',40,12,lambda u,v:(s*(501+46*v),13+2*v+(36-7*v)*cos(u*2*pi),1235+(35-11*v)*sin(u*2*pi)),arm+'LowerArm',flip=s<0)
  grid('Midnight',40,6,lambda u,v:(s*(547-10*v*v),15+(29-12*v)*cos(u*2*pi),1235+(24-13*v)*sin(u*2*pi)),arm+'LowerArm',flip=s<0)
 else:
  grid('Cuff',40,8,lambda u,v:(s*(503+45*v),-16+(35-9*v)*cos(u*2*pi),1235+(35-9*v)*sin(u*2*pi)),arm+'LowerArm',flip=s<0)
  grid('Midnight',40,4,lambda u,v:(s*(548-3*v),-16+(26-11*v)*cos(u*2*pi),1235+(26-11*v)*sin(u*2*pi)),arm+'LowerArm',flip=s<0)

 for button in (517,535):
  depth=40.4-(button-517)*.11 if atelier else 8
  tube('Silver',[(s*(button-4),depth,1253,1.7),(s*button,depth+1,1254,4.1),(s*(button+4),depth,1253,1.7)],arm+'LowerArm',steps=7,cols=9)
 # Outer/inner curved collar seams from the point to the shoulder and over to the back
 outer=[(0,131,1140),(55,121,1168),(100,91,1206),(130,42,1251),(133,-22,1270),(132,-73,1242),(129,-91,1175),(127,-94,1111)]
 inner=[(0,131,1140),(16,126,1170),(34,102,1212),(48,69,1265),(44,-5,1294),(34,-62,1286),(14,-91,1243),(0,-94,1111)]
 def collar(u,v):
  a=spline(outer,v);b=spline(inner,v)
  x,d,z=[p*(1-u)+q*u for p,q in zip(a,b)]
  if atelier:
   # Roll the striped edge over the sleeve head. Lift and round the shoulder
   # without moving the opening of the V or pulling the brooch off centre.
   roll=exp(-((v-.407)/.108)**2)*(1-u)**1.45
   x-=5.8*roll
   d+=12.5*roll
   z+=9.3*roll
  return s*x,d+sin(pi*u)*12*max(0,1-v*2),z+sin(pi*u)*6
 grid('Collar',26,54,collar,torso,flip=s<0)
 def binding(u,v):
  x,d,z=collar(0,v)
  return x-s*.9*u,d-2.3*cos(pi*v)*u,z-2.7*u
 grid('Hem',3,54,binding,torso,flip=s<0)
 if atelier:
  def rolled_edge(u,v):
   x,d,z=collar(0,v)
   inside=clamp((v-.14)*5)*clamp((.887-v)*5)
   return x-s*(4+17*inside)*u,d-(12+7*inside)*cos(pi*v)*u,z-u*(5.4+20.4*inside)
  grid('Midnight',6,66,rolled_edge,torso,flip=s<0)
 tube('Cravat',[(*collar(.996,k/25),.92) for k in range(26)],torso,58,6)
 # Bias-cut underfold closes the interval between the collar roll and neckerchief.
 def underfold(u,v):
  x,d,z=spline([(0,131,1139),(34,127,1158),(62,120,1174),(82,107,1195),(99,91,1206)],v)
  return s*x,d+sin(pi*u)*3.5-1,z-(3+20*sin(v*pi))*u+2
 grid('Cravat',10,28,underfold,torso,flip=s>0)
 if not atelier:
  ribbon('Tie',mirror([(98,75,1216,2,.65),(76,113,1176,13,.58),(47,130,1147,18,.35),(17,137,1135,12,.21),(1,134,1129,6,.15)]),torso)
  ribbon('Tie',mirror([(0,135,1130,6,.13),(14,133,1103,16,.3),(28,117,1064,23,.34),(34,103,1027,14,.26),(30,94,1000,.35,.19)]),torso,arch=.45,uv=lambda u,v:(1-u if s>0 else u,v))
if not atelier:
 grid('Trim',28,22,lambda u,v:((2*u-1)*(47-46*v),95+38*v-9*(2*u-1)**2+7*sin(pi*v),1233-93*v-7*(2*u-1)**2),torso,flip=True)
 for z in (1226,1219):
  tube('BlouseShade',[(-37,99,z-4,.85),(-20,105,z-1,1.3),(0,107,z,1.25),(20,105,z-1,1.3),(37,99,z-4,.85)],torso,24,6)
 for s in (-1,1):
  tube('Clavicle',[(s*3,72,1247,.1),(s*14,70,1251,.58),(s*27,68,1254,.65),(s*40,65,1255,.1)],torso,18,5)
grid('Midnight',30,12,lambda u,v:((u-.5)*250,-95+20*(u-.5)**2,1260-149*v),torso)
if not atelier:
 # Faceted diamond frame, recessed enamel field and four-point silver star
 # The outer and inner bevels meet at a raised ridge. Leave the four
 # spaces around the centre star open so the cravat shows through.
 for j in range(4):
  a=j*pi/2;b=a+pi/2
  def facet(u,v):
   r,d=spline(profile,v)
   return r*((1-u)*cos(a)+u*cos(b)),d,1127+r*1.19*((1-u)*sin(a)+u*sin(b))
  for metal,profile in [('Onyx',[(18,145),(18,148)]),('Steel',[(18,148),(16.6,151)]),
                        ('Glint' if j in (0,1) else 'Silver',[(16.6,151),(15.4,152)]),
                        ('Silver' if j in (0,1) else 'Steel',[(15.4,152),(13.5,149.5)]),
                        ('Onyx',[(13.5,149.5),(13.5,146)])]:
   grid(metal,2,1,facet,torso)
 for s in [-1,1]:
  tube('Steel',[(s*12,146,1133,1.6),(s*18,147,1131,1.6),(s*21,147,1127,1.8),(s*18,147,1123,1.6),(s*12,146,1121,1.6)],torso,20)
  tube('Silver',[(s*17,149,1127,.45),(s*19,150,1127,2.15),(s*21,149,1127,.45)],torso,10)
 for j in range(8):
  a=j*pi/4;b=a+pi/4
  def gem(u,v):
   f=1-v*.996;l=4.8 if j%2 else 15;r=15 if j%2 else 4.8
   return (l*cos(a)*(1-u)+r*cos(b)*u)*f,149.5+6.2*v,1127+1.17*(l*sin(a)*(1-u)+r*sin(b)*u)*f
  grid(['Glint','Steel','Silver','Glint','Steel','Silver','Glint','Steel'][j],1,1,gem,torso)
 # Navy gathered knot behind the pierced setting.
 grid('Velvet',16,12,lambda u,v:((2*u-1)*(14.5-13*abs(v*2-1)),145.5+sin(pi*u)*1.8,1109+36*v),torso)
 loop('Onyx',[(0,142,1136,2,3),(0,142,1127,7,5),(0,142,1118,2,3)],torso,24,6)
 jewel=[(3.4,155,1127,.44),(0,156,1131,.5),(-3.4,155,1127,.44),(0,156,1123,.55),(3.4,155,1127,.44)]
 tube('Steel',jewel,torso,24,6)
if atelier:
 art.dress(data,colors,rig,grid,ribbon,tube,spline,torso,hair)
for name,(V,F,U,W) in data.items():
 mesh=D.meshes.new(name);mesh.from_pydata(V,[],F);mesh.update()
 obj=D.objects.new('Atelier_'+name,mesh);bpy.context.collection.objects.link(obj);obj.parent=rig
 obj.data.materials.append(mat(name));
 if name not in colors:
  uv=mesh.uv_layers.new()
  for i,l in enumerate(mesh.loops):uv.data[i].uv=U[l.vertex_index]
 for f in mesh.polygons:f.use_smooth=True
 groups={}
 for i,weights in enumerate(W):
  for k,t in weights.items():
   if t<.00001:continue
   if k not in groups:groups[k]=obj.vertex_groups.new(name=k)
   groups[k].add([i],t,'REPLACE')
 obj.modifiers.new('Humanoid','ARMATURE').object=rig
for n in ('Winter','TieWinter'):mat(n).use_fake_user=True
if atelier:
 from atelier_contact import bake
 bake(list(bpy.context.scene.objects))
for o in bpy.context.scene.objects:o.select_set(False)
bpy.context.view_layer.objects.active=face
for screen in D.screens:
 for a in screen.areas:
  if a.type=='VIEW_3D':
   a.spaces.active.overlay.show_overlays=False;a.spaces.active.shading.color_type='TEXTURE';v=a.spaces.active.region_3d
   v.view_distance=1.26;v.view_location=(0,0,1.12);v.view_rotation=(.7071,.7071,0,0)
bpy.ops.outliner.orphans_purge(do_recursive=True)
bpy.ops.wm.save_as_mainfile(filepath=str(out/'azure_magus_vroid.blend'))
gltf_path=P/('work/atelier.glb' if atelier else 'work/dress.glb')
bpy.ops.export_scene.gltf(filepath=str(gltf_path),export_format='GLB',export_animations=False,export_morph=True,export_morph_normal=False,export_image_format='AUTO',export_yup=True,export_all_influences=False,export_vertex_color='ACTIVE' if atelier else 'MATERIAL')

