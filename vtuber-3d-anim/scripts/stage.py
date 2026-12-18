import bpy as b
from mathutils import Vector
from math import radians
def stage(s,version):
 s.render.engine='BLENDER_EEVEE'
 s.render.fps=24;s.frame_start=1;s.frame_end=180
 s.render.resolution_percentage=100;s.render.image_settings.file_format='PNG'
 s.render.resolution_x=1280;s.render.resolution_y=720
 s.view_settings.view_transform='Standard'
 s.world=b.data.worlds.new('Skylight');s.world.color=(.48,.57,.68)
 b.ops.object.camera_add(location=(.105,-8,1.59),rotation=(radians(84),0,0))
 c=s.camera=b.context.object;c.name='CAM | Courtyard • locked';c.data.type='ORTHO'
 c.data.ortho_scale=2.27*16/9
 def mat(name,color,power=1):
  m=b.data.materials.new(name);m.use_nodes=True
  nt=m.node_tree; shader=nt.nodes.get('Principled BSDF')
  shader.inputs[0].default_value=(*color,1);shader.inputs['Roughness'].default_value=.74
  if power:
   e=nt.nodes.new('ShaderNodeEmission');e.inputs[0].default_value=(*color,1);e.inputs[1].default_value=power
   nt.links.new(e.outputs[0],nt.nodes.get('Material Output').inputs['Surface'])
  return m
 def block(n,loc,size,m):
  b.ops.mesh.primitive_cube_add(size=1,location=loc);o=b.context.object;o.name=n;o.dimensions=size;o.data.materials.append(m)
 wall=mat('Frost',(.49,.58,.68));slate=mat('Slate',(.32,.41,.52));trim=mat('Nickel',(.43,.53,.64))
 glow=mat('Opal',(.83,.97,1),1.25);floor=mat('Stone',(.33,.39,.47),0)
 grout=mat('Joint',(.22,.27,.34),0)
 block('Limestone',(0,0,-.04),(14,10,.08),floor)
 for i in range(-8,9):
  block('Cross seam',(i*.75,0,.0001),(.0025,10,.0002),grout)
  block('Long seam',(0,i*.75+.38,.0001),(14,.003,.0002),grout)
 # Broad raking daylight bands across the recessed gallery wall.
 nt=wall.node_tree;link=nt.links.new;nodes=nt.nodes
 geo=nodes.new('ShaderNodeNewGeometry')
 dot=nodes.new('ShaderNodeVectorMath');dot.operation='DOT_PRODUCT'
 link(geo.outputs['Position'],dot.inputs[0]);dot.inputs[1].default_value=(.205,0,-.136)
 offset=nodes.new('ShaderNodeMath');offset.operation='ADD';offset.inputs[1].default_value=.62
 link(dot.outputs['Value'],offset.inputs[0])
 ramp=nodes.new('ShaderNodeValToRGB');link(offset.outputs[0],ramp.inputs[0])
 ramp.color_ramp.interpolation='EASE'
 palette=[(0,(.36,.45,.56)),(.19,(.44,.53,.63)),(.23,(.62,.72,.82)),(.34,(.57,.67,.78)),(.37,(.48,.59,.71)),(.54,(.43,.54,.66)),(.575,(.57,.69,.79)),(.71,(.53,.63,.76)),(.75,(.36,.47,.60)),(1,(.31,.41,.52))]
 for j,(t,color) in enumerate(palette):
  e=ramp.color_ramp.elements[j] if j<2 else ramp.color_ramp.elements.new(t)
  e.position=t;e.color=(*color,1)
 link(ramp.outputs[0],next(n for n in nodes if n.type=='EMISSION').inputs[0])
 block('Rear',(0,2.52,1.5),(12,.1,3),wall)
 for i in range(-3,4):
  x=.105+i*1.98
  block('Reveal',(x+.99,2.447,1.4),(.104,.05,3),slate)
  block('Pilaster',(x+.99,2.408,1.4),(.076,.048,3),trim)
  block('Inlay',(x+.965,2.38,1.47),(.013,.012,2.54),glow)
 for i in [-1,1]:
  x=.105+i*1.52
  block('Inset bay',(x,2.44,1.35),(.74,.02,2.7),trim)
  block('Light panel',(x,2.42,1.38),(.693,.02,2.45),wall)
  for dx in [-.325,.325]:block('Stainless bead',(x+dx,2.394,1.38),(.006,.012,2.45),glow)
  for zc in [.19,1.73]:
   block('Return',(x,2.395,zc),(.68,.01,.012),slate)
  block('Kick rail',(x,2.396,.238),(.63,.01,.005),glow)
  block('Groove',(.105+i*.84,2.445,1.4),(.003,.008,2.8),trim)
  for j in range(3):block('Index',(.105+i*.89,2.43,1.44+j*.032),(.028 if j==2 else .016,.01,.004),glow)
 block('Wainscot',(0,2.35,.056),(12,.14,.112),slate)
 block('Wash',(0,2.27,.119),(12,.01,.014),glow)
 block('Lip',(0,2.26,.022),(12,.05,.044),trim)
 for loc,energy,size in [((-2,-3,4),320,1.6),((2,1,3),115,2)]:
  b.ops.object.light_add(type='AREA',location=loc)
  o=b.context.object;o.data.energy=energy;o.data.shape='DISK';o.data.size=size
  o.rotation_euler=(-Vector(loc)).to_track_quat('-Z','Y').to_euler()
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
 return c

def contact(f,root,ground,feet):
 for key in ['Core','L','R']:
  ob=b.data.objects['Penumbra '+key]
  if key=='Core':
   h=min(ground['L'][0],ground['R'][0])
   ob.location=(root.x*.01+.065,.07+root.y*.01,h*.00085);ob.scale=(.78,.44,.046)
  else:
   h,_,x,y,z,knee=ground[key];i=0 if key=='L' else 5
   a=radians(feet[i+3]);d=.046+.068*min(1,feet[i+4]/50)
   from math import sin,cos
   ob.location=(x*.01+d*sin(a),y*.01-d*cos(a),.002+h*.0036)
   ob.rotation_euler.z=a;ob.scale=(.13,.235,.042)
  for field in ['location','rotation_euler','scale']:ob.keyframe_insert(field,frame=f)


