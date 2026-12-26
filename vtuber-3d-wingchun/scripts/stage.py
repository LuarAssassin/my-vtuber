"""Timber practice hall with rice-paper clerestories and a muk yan jong."""
import bpy as b, math
from math import radians,sin,cos,pi
from mathutils import Vector as V
from contact import contact
def stage(s,version):
 s.render.engine='BLENDER_EEVEE';s.render.fps=24;s.frame_start=1;s.frame_end=204
 s.render.resolution_percentage=100;s.render.image_settings.file_format='PNG';s.render.image_settings.color_mode='RGB'
 s.render.resolution_x=1920;s.render.resolution_y=1080
 s.view_settings.view_transform='Standard'
 s.world=b.data.worlds.new('Moonlight');s.world.color=(.16,.207,.285)
 def mat(n,col,emit=False):
  m=b.data.materials.new(n);m.use_nodes=True;nt=m.node_tree
  sh=nt.nodes.get('Principled BSDF');sh.inputs[0].default_value=(*col,1);sh.inputs['Roughness'].default_value=.55
  if emit:
   sh=nt.nodes.new('ShaderNodeEmission');sh.inputs[0].default_value=(*col,1);nt.links.new(sh.outputs[0],nt.nodes.get('Material Output').inputs['Surface'])
  return m
 paper=mat('Mulberry paper',(.34,.39,.47),True)
 nt=paper.node_tree;nodes=nt.nodes;link=nt.links.new
 geo=nodes.new('ShaderNodeNewGeometry');sep=nodes.new('ShaderNodeSeparateXYZ');link(geo.outputs[0],sep.inputs[0])
 ratio=nodes.new('ShaderNodeMath');ratio.operation='MULTIPLY';ratio.inputs[1].default_value=.44;link(sep.outputs[2],ratio.inputs[0])
 ramp=nodes.new('ShaderNodeValToRGB');link(ratio.outputs[0],ramp.inputs[0])
 ramp.color_ramp.elements[0].color=(.09,.061,.047,1);ramp.color_ramp.elements[1].color=(.06,.145,.26,1)
 ramp.color_ramp.elements.new(.33).color=(.35,.198,.118,1);ramp.color_ramp.elements.new(.67).color=(.165,.26,.36,1)
 link(ramp.outputs[0],next(n for n in nodes if n.type=='EMISSION').inputs[0])
 frame=mat('Rosewood',(.049,.019,.016));rail=mat('Walnut',(.19,.075,.032));brass=mat('Aged brass',(.52,.26,.083))
 amber=mat('Lantern', (1.55,.59,.14),True);oak=mat('Waxed oak',(.275,.096,.035))
 floor=mat('Oiled timber',(.23,.097,.055));grout=mat('Seam',(.038,.014,.01))
 vs=[];fs=[];indices=[];materials=[]
 def poly(points,faces,m):
  if m not in materials:materials.append(m)
  i=len(vs);vs.extend(points);fs.extend([tuple(i+j for j in face) for face in faces]);indices.extend([materials.index(m)]*len(faces))
 def box(x,y,z,w,d,h,m):
  poly([(x+a*w/2,y+c*d/2,z+k*h/2) for k in [-1,1] for a,c in [(-1,-1),(1,-1),(1,1),(-1,1)]],[(3,2,1,0),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)],m)
 def rod(a,c,r,m,end=None):
  a,c=V(a),V(c);q=(c-a).to_track_quat('Z','Y');n=32
  poly([o+q@V((rr*cos(i*2*pi/n),rr*sin(i*2*pi/n),0)) for o,rr in [(a,r),(c,end or r)] for i in range(n)],
   [(i,(i+1)%n,(i+1)%n+n,i+n) for i in range(n)]+[tuple(reversed(range(n))),tuple(range(n,2*n))],m)
 box(0,0,-.032,14,14,.064,floor)
 for i in range(-22,23):
  box(0,i*.208,.00004,11,.002,.00008,grout)
  for j in range(-2,3):box(j*2.3+i%3*.755,i*.208+.104,.00004,.002,.208,.00008,grout)
 for side in [0,1]:
  def wall(u,v,z,w,d,h,m):
   if not side:box(u,v,z,w,d,h,m)
   else:box(v,-u,z,d,w,h,m)
  wall(0,2.74,1.6,10,.1,3.2,paper)
  wall(0,2.64,.20,10,.075,.40,frame)
  for i in range(-24,25):
   u=.21*i
   wall(u,2.65,1.61,.012,.039,2.48,frame)
   if i%6==0:
    wall(u,2.59,1.5,.093,.12,3,rail);wall(u,2.52,1.5,.063,.04,3,frame)
    wall(u,2.51,.34,.101,.05,.03,brass)
  for j in range(12):
   z=.4+.212*j
   wall(0,2.64,z,10,.045,.012,frame)
  for z,h,m in [(.07,.14,rail),(.12,.019,brass),(.35,.09,rail),(.4,.018,brass),(2.11,.065,rail),(2.19,.013,brass),(2.48,.19,rail)]:wall(0,2.55,z,10,.14,h,m)
  for u in ((-3.78,1.26) if side else (-3.78,-.29,3.1)):
   for z,h,w,m in [(1.75,.49,.175,amber),(1.48,.058,.22,frame),(2.01,.05,.22,frame),(1.32,.28,.014,brass),(2.29,.54,.014,frame)]:
    wall(u,2.34,z,w,w,h,m)
   for j in range(6):wall(u,2.34,1.56+.075*j,.184,.184,.006,rail)
 # A freestanding wooden dummy, outside the action corridor.
 x,y=-.64,1.35
 box(x,y,.045,.61,.55,.09,frame);box(x,y,.105,.4,.36,.042,rail)
 rod((x,y,.11),(x,y,1.66),.122,oak,.105)
 for z in [.13,.19,1.47,1.56]:rod((x,y,z),(x,y,z+.028),.121 if z<1 else .111,frame)
 for z,dx in [(1.31,-.19),(1.23,.17),(.94,.015)]:
  rod((x,y+.16,z-.036),(x+dx,y-.43,z+.06),.042,oak,.027)
 rod((x,y,.72),(x+.04,y-.33,.5),.057,rail);rod((x+.04,y-.33,.5),(x+.08,y-.40,.085),.052,oak,.036)
 mesh=b.data.meshes.new('Joinery');mesh.from_pydata(vs,[],fs);mesh.update()
 obj=b.data.objects.new('Practice hall • timber and paper',mesh);s.collection.objects.link(obj)
 for m in materials:mesh.materials.append(m)
 mesh.polygons.foreach_set('material_index',indices)
 for loc,energy,size,col in [((-2.2,-3.1,3.7),250,2.5,(1,.86,.75)),((1.4,1.3,3),215,1.7,(.66,.83,1)),((2,-2,2),75,1.8,(1,.69,.44))]:
  b.ops.object.light_add(type='AREA',location=loc);ob=b.context.object;ob.data.energy=energy;ob.data.shape='DISK';ob.data.size=size;ob.data.color=col
  ob.rotation_euler=(V((0,-.3,.87))-V(loc)).to_track_quat('-Z','Y').to_euler()
 for side in [False,True]:
  b.ops.object.camera_add();c=b.context.object;c.name='Profile' if side else 'Hero';c.data.lens=64;c.data.sensor_fit='HORIZONTAL';c.data.dof.use_dof=True;c.data.dof.aperture_fstop=3.2;c.data.dof.focus_distance=5.72
  if not side:s.camera=c
  for f,advance,angle,height,wide in [(1,0,28,.815,3.32),(32,.03,30,.78,3.21),(65,.085,31,.78,3.17),(90,.32,33,.77,3.16),(117,.53,35,.78,3.15),(136,.79,35,.81,3.25),(151,.765,34,.765,3.18),(166,.815,33,.77,3.14),(185,.75,31,.795,3.24),(204,.59,29,.815,3.32)]:
   a=radians(90 if side else angle);target=V((0,-advance,height));dist=wide*64/36
   lift=.4 if side else {1:.56,32:.48,65:.42,90:.49,117:.85,136:1.44,151:.92,166:.47,185:.43,204:.58}[f]
   c.location=target+V((-sin(a)*dist,-cos(a)*dist,lift));c.rotation_euler=(target-c.location).to_track_quat('-Z','Y').to_euler()
   for field in ['location','rotation_euler']:c.keyframe_insert(field,frame=f)


 # Soft projected occlusion follows the hull and each shoe on the stage only.
 for surface in (floor,grout):
  nodes=surface.node_tree.nodes;link=surface.node_tree.links.new
  shader=nodes.get('Principled BSDF');col=shader.inputs[0].default_value[:]
  base=nodes.new('ShaderNodeRGB');base.outputs[0].default_value=col;rgb=base.outputs[0]
  for label,strength in [('Core',.55),('L',.76),('R',.76)]:
   ob=b.data.objects.get('Penumbra '+label)
   if not ob:
    ob=b.data.objects.new('Penumbra '+label,None);s.collection.objects.link(ob)
    ob.empty_display_type='CIRCLE';ob.empty_display_size=.15
   coord=nodes.new('ShaderNodeTexCoord');coord.object=ob
   length=nodes.new('ShaderNodeVectorMath');length.operation='LENGTH';link(coord.outputs['Object'],length.inputs[0])
   remap=nodes.new('ShaderNodeMapRange');remap.interpolation_type='SMOOTHERSTEP'
   link(length.outputs['Value'],remap.inputs[0]);remap.inputs[3].default_value=strength;remap.inputs[4].default_value=0
   mix=nodes.new('ShaderNodeMixRGB');mix.blend_type='MULTIPLY';link(remap.outputs[0],mix.inputs[0])
   link(rgb,mix.inputs[1]);mix.inputs[2].default_value=(.035,.07,.16,1);rgb=mix.outputs[0]
  link(rgb,shader.inputs[0])
 # Long grain and a restrained satin finish.
 nt=floor.node_tree;nodes=nt.nodes;link=nt.links.new;sh=nodes.get('Principled BSDF')
 sh.inputs['Roughness'].default_value=.38
 geo=nodes.new('ShaderNodeNewGeometry');vec=nodes.new('ShaderNodeVectorMath');vec.operation='MULTIPLY'
 link(geo.outputs['Position'],vec.inputs[0]);vec.inputs[1].default_value=(1.3,39,1)
 noise=nodes.new('ShaderNodeTexNoise');link(vec.outputs[0],noise.inputs[0]);noise.inputs['Scale'].default_value=2.3
 ramp=nodes.new('ShaderNodeValToRGB');link(noise.outputs[0],ramp.inputs[0])
 ramp.color_ramp.elements[0].color=(.028,.008,.005,1);ramp.color_ramp.elements[1].color=(.165,.065,.032,1)
 first=next(n for n in nodes if n.type=='MIX_RGB');link(ramp.outputs[0],first.inputs[1])
 # Mask the specular lobe as well as the albedo below each foot.
 for surface in (floor,grout):
  nt=surface.node_tree;nodes=nt.nodes;link=nt.links.new
  sh=nodes.get('Principled BSDF');out=nodes.get('Material Output')
  union=None
  for fall in [n for n in nodes if n.type=='MAP_RANGE']:
   if union is None:union=fall.outputs[0];continue
   add=nodes.new('ShaderNodeMath');add.operation='ADD';add.use_clamp=True
   link(union,add.inputs[0]);link(fall.outputs[0],add.inputs[1]);union=add.outputs[0]
  multiply=nodes.new('ShaderNodeMath');multiply.operation='MULTIPLY';multiply.inputs[1].default_value=.74;link(union,multiply.inputs[0])
  shade=nodes.new('ShaderNodeEmission');shade.inputs[0].default_value=(.009,.005,.012,1)
  mixer=nodes.new('ShaderNodeMixShader');link(multiply.outputs[0],mixer.inputs[0]);link(sh.outputs[0],mixer.inputs[1]);link(shade.outputs[0],mixer.inputs[2]);link(mixer.outputs[0],out.inputs[0])
 # Directional values over the existing unlit maps. Original image nodes and UVs are intact.
 for m in list(b.data.materials):
  if not m.use_nodes:continue
  nt=m.node_tree;nodes=nt.nodes;link=nt.links.new
  e=next((n for n in nodes if n.type=='EMISSION' and n.inputs[0].is_linked),None)
  if not e or not any(n.type=='TEX_IMAGE' for n in nodes):continue
  source=e.inputs[0].links[0].from_socket
  geo=nodes.new('ShaderNodeNewGeometry');dot=nodes.new('ShaderNodeVectorMath');dot.operation='DOT_PRODUCT'
  link(geo.outputs['Normal'],dot.inputs[0]);dot.inputs[1].default_value=(-.38,-.55,.74)
  ramp=nodes.new('ShaderNodeValToRGB');link(dot.outputs['Value'],ramp.inputs[0])
  low=(.80,.73,.75,1) if m.name in ('Porcelain','Skin','Rose') else (.64,.69,.82,1)
  ramp.color_ramp.elements[0].color=low;ramp.color_ramp.elements[1].position=.31;ramp.color_ramp.elements[1].color=(1.03,1,.98,1)
  mult=nodes.new('ShaderNodeMixRGB');mult.blend_type='MULTIPLY';mult.inputs[0].default_value=1
  link(source,mult.inputs[1]);link(ramp.outputs[0],mult.inputs[2]);link(mult.outputs[0],e.inputs[0])
 return s.camera
