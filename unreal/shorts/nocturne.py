"""Neon Guard / 拳芯. Render an independent vertical short on top of the baked motion."""
import sys, math, random, argparse
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
import bpy as b
from math import pi, sin, cos, radians as rad, exp
from mathutils import Vector as V, Quaternion as Q
from alloy import WORK,alloy
p=argparse.ArgumentParser()
p.add_argument('--width',type=int,default=360)
p.add_argument('--samples',type=int,default=3)
p.add_argument('--frames',default='1,15,32,50,72,74,85,110,135,154,165,184,204')
p.add_argument('--folder',default='board')
p.add_argument('--eevee',action='store_true')
p.add_argument('--resume',action='store_true')
p.add_argument('--save',action='store_true')
args=p.parse_args(sys.argv[sys.argv.index('--')+1:])
s=b.context.scene
s.frame_start=1;s.frame_end=204;s.render.fps=24
s.render.resolution_x=args.width;s.render.resolution_y=round(args.width*16/9)
s.render.resolution_percentage=100
s.render.image_settings.file_format='PNG';s.render.image_settings.color_mode='RGB'
s.render.image_settings.compression=15
s.view_settings.view_transform='AgX';s.view_settings.look='AgX - Medium High Contrast'
s.view_settings.exposure=.1
s.world=b.data.worlds.new('Indigo')
s.world.color=(.045,.077,.115)
s.render.use_persistent_data=True
if args.eevee:
    s.render.engine='BLENDER_EEVEE'
    s.eevee.taa_render_samples=args.samples
else:
    pref=b.context.preferences.addons['cycles'].preferences
    pref.compute_device_type='CUDA';pref.refresh_devices()
    for dev in pref.devices: dev.use=dev.type=='CUDA'
    s.render.engine='CYCLES'
    s.cycles.device='GPU';s.cycles.samples=args.samples
    s.cycles.max_bounces=3;s.cycles.diffuse_bounces=1;s.cycles.glossy_bounces=2
    s.cycles.transparent_max_bounces=90;s.cycles.use_denoising=True
    s.cycles.sample_clamp_indirect=5;s.cycles.use_adaptive_sampling=False
    s.cycles.denoiser='OPENIMAGEDENOISE'
    s.cycles.use_preview_denoising=True
    s.cycles.use_light_tree=True
human=[o for o in s.objects if o.type=='MESH' and o.parent==b.data.objects['Armature']]
robot=alloy()
for o in list(s.objects):
    if o.type in ('LIGHT','CAMERA') or o.name.startswith('Practice hall') or o.name=='Icosphere': b.data.objects.remove(o,do_unlink=True)
# Line up the lower edge of the visor and the chin for the cover shot.
rig=b.data.objects['root']
for f,delta in [(1,-.066),(9,-.066),(27,0),(68,-.041),(72,-.04),(77,0),(174,0),(178,-.034),(181,-.034),(196,-.066),(204,-.066)]:
    rig.delta_location=(0,delta*.95 if f<10 or f>195 else 0,delta)
    rig.keyframe_insert('delta_location',frame=f)
for o in human+robot:
    for frame,active in [(1,None),(10,False),(69,None),(74,True),(176,None),(181,False),(198,None)]:
        o.hide_render=False if active is None else (active if o in human else not active)
        o.hide_viewport=o.hide_render
        o.keyframe_insert('hide_render',frame=frame)
        o.keyframe_insert('hide_viewport',frame=frame)

# A moving cut plane reveals real geometry from both skinned meshes.
def shade(m,is_robot):
    tree=m.node_tree
    new=tree.nodes.new;link=tree.links.new
    out=next(n for n in tree.nodes if n.type=='OUTPUT_MATERIAL')
    geo=new('ShaderNodeNewGeometry')
    def calc(op,a,b):
        n=new('ShaderNodeMath');n.operation=op
        link(a,n.inputs[0])
        if type(b) in [float,int]:n.inputs[1].default_value=b
        else:link(b,n.inputs[1])
        return n.outputs[0]
    if not is_robot:
        # Native toon colours with split-colour grazing light from the set.
        normal=new('ShaderNodeSeparateXYZ');link(geo.outputs['Normal'],normal.inputs[0])
        edge=new('ShaderNodeLayerWeight');edge.inputs[0].default_value=.5
        glint=calc('POWER',edge.outputs['Facing'],3)
        side=new('ShaderNodeMixRGB')
        link(calc('ADD',normal.outputs[0],.5),side.inputs[0])
        side.inputs[1].default_value=(1.6,.34,.083,1);side.inputs[2].default_value=(.064,.83,1.3,1)
        for emission in [n for n in tree.nodes if n.type=='EMISSION']:
            sock=emission.inputs[0]
            mix=new('ShaderNodeMixRGB');mix.blend_type='ADD'
            link(glint,mix.inputs[0])
            if sock.is_linked: link(sock.links[0].from_socket,mix.inputs[1])
            else:mix.inputs[1].default_value=sock.default_value
            link(side.outputs[0],mix.inputs[2]);link(mix.outputs[0],sock)
    dot=new('ShaderNodeVectorMath');dot.operation='DOT_PRODUCT'
    link(new('ShaderNodeTexCoord').outputs['Window'],dot.inputs[0]);dot.inputs[1].default_value=(1,.164,0)
    threshold=new('ShaderNodeValue')
    for frame,value in [(1,.582),(3,.607),(6,.89),(9,1.4),(68,1.4),(69,1.17),(70,1.0),(71,.794),(72,.547),(73,-.05),(74,-.3),(175,-.3),(176,-.15),(177,-.12),(178,-.08),(179,1.265),(180,1.4),(198,1.4),(200,1.05),(202,.735),(204,.582)]:
        threshold.outputs[0].default_value=value
        threshold.outputs[0].keyframe_insert('default_value',frame=frame)
    dist=calc('SUBTRACT',dot.outputs[1],threshold.outputs[0])
    discard=calc('LESS_THAN' if is_robot else 'GREATER_THAN',dist,0)
    seam=new('ShaderNodeMixShader')
    link(calc('LESS_THAN',calc('ABSOLUTE',dist,0),.0047),seam.inputs[0])
    link(out.inputs[0].links[0].from_socket,seam.inputs[1])
    plasma=new('ShaderNodeEmission');plasma.inputs[0].default_value=(.16,.74,1,1);plasma.inputs[1].default_value=8
    link(plasma.outputs[0],seam.inputs[2])
    mx=new('ShaderNodeMixShader')
    link(discard,mx.inputs[0]);link(seam.outputs[0],mx.inputs[1]);link(new('ShaderNodeBsdfTransparent').outputs[0],mx.inputs[2])
    link(mx.outputs[0],out.inputs[0])
for objs,flag in [(robot,True),(human,False)]:
    for m in sorted({m for ob in objs for m in ob.data.materials if m},key=lambda m:m.name):shade(m,flag)

def material(name,color,emit=0,metal=.0,rough=.45):
    m=b.data.materials.new(name);m.use_nodes=True
    tree=m.node_tree
    if emit:
        sh=tree.nodes.new('ShaderNodeEmission')
        sh.inputs[0].default_value=(*color,1)
        sh.inputs[1].default_value=emit
        tree.links.new(sh.outputs[0],tree.nodes.get('Material Output').inputs['Surface'])
        if hasattr(m,'cycles'):m.cycles.emission_sampling='NONE'
    else:
        sh=tree.nodes.get('Principled BSDF')
        sh.inputs[0].default_value=(*color,1)
        sh.inputs['Metallic'].default_value=metal;sh.inputs['Roughness'].default_value=rough
    return m
def mesh(name,vs,fs,mat,parent=None,bevel=0):
    data=b.data.meshes.new(name);data.from_pydata(vs,[],fs);data.materials.append(mat);data.update()
    obj=b.data.objects.new(name,data);s.collection.objects.link(obj)
    if parent: obj.parent=parent
    if bevel:
        m=obj.modifiers.new('Milled edge','BEVEL');m.width=bevel;m.segments=3
    return obj
def box(c,whd,m,parent=None,bevel=0):
    x,y,z=c;w,d,h=whd
    return mesh(m.name,[(x+i*w/2,y+j*d/2,z+k*h/2) for k in [-1,1] for i,j in [(-1,-1),(1,-1),(1,1),(-1,1)]],
    [(3,2,1,0),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)],m,parent,bevel)
def ring(r,w,z,m,parent=None,arc=(0,2*pi),vertical=False,cy=0):
    n=max(6,round(288*(arc[1]-arc[0])/(2*pi)))
    vs=[];fs=[]
    for i in range(n+1):
        a=arc[0]+(arc[1]-arc[0])*i/n
        for rr in [r-w/2,r+w/2]:
            vs.append((rr*cos(a),cy,rr*sin(a)+z) if vertical else (rr*cos(a),rr*sin(a)+cy,z))
        if i: fs.append((i*2-2,i*2-1,i*2+1,i*2))
    return mesh(m.name,vs,fs,m,parent)
def empty(name):
    e=b.data.objects.new(name,None);s.collection.objects.link(e);return e
def light(name,pos,energy,col,w,h,t=(0,-.38,1.0)):
    data=b.data.lights.new(name,'AREA');data.energy=energy*.56;data.shape='RECTANGLE'
    data.size=w;data.size_y=h;data.color=col
    ob=b.data.objects.new(name,data);s.collection.objects.link(ob)
    ob.location=pos;ob.rotation_euler=(V(t)-V(pos)).to_track_quat('-Z','Y').to_euler()
    return ob
light('Porcelain',(-1.5,-2,2.8),160,(.82,.944,1),1.6,1.1)
light('Ice edge',(1.2,.4,1.66),180,(.07,.76,1),.35,2.4)
light('Ember edge',(-1.3,.45,1.56),245,(1,.19,.045),.32,2.1)
light('Crown',(0,-.42,3.5),110,(.9,1,1),1.2,.55)
light('Eye line',(1.7,-2,.78),80,(.56,.73,1),.27,2.3)
light('Horizon',(0,1.85,.55),98,(1,.17,.04),2,.16)
black=material('Graphite',(.013,.024,.045),metal=.58,rough=.23)
gold=material('Anodised gold',(.39,.17,.05),metal=.8,rough=.23)
floor=material('Rain on slate',(.007,.014,.028),metal=.41,rough=.268)
tree=floor.node_tree
noise=tree.nodes.new('ShaderNodeTexNoise');noise.inputs['Scale'].default_value=530;noise.inputs['Detail'].default_value=3
bump=tree.nodes.new('ShaderNodeBump');bump.inputs['Strength'].default_value=.15;bump.inputs['Distance'].default_value=.002
tree.links.new(noise.outputs[0],bump.inputs['Height']);tree.links.new(bump.outputs[0],tree.nodes.get('Principled BSDF').inputs['Normal'])
fire=material('Sunset',(1,.185,.026),3.5)
spark=material('Sparks',(1,.36,.076),8)
ice=material('Glacier',(.075,.72,1),4)
dull=material('Burnished copper',(.95,.14,.038),.6)
box((0,0,-.045),(20,20,.088),floor)
for w,r,m in [(.01,1.03,gold),(.005,1.047,fire),(.008,1.09,gold),(.006,1.82,gold),(.004,1.87,dull)]:
    ring(r,w,.0001,m,cy=-.49)
for i in range(24):
    a=i*pi/12
    ring(1.132,.012,.0002,gold,arc=(a+.006,a+.18),cy=-.49)
    ring(1.795,.055 if i%3==0 else .018,.0002,fire,arc=(a,a+.003),cy=-.49)
# A curved backdrop and freestanding radial set. The camera changes azimuth on cuts.
stage=empty('Solar gates')
for i in range(-23,24):
    x=i*.154
    if abs(i)<6:continue
    box((x,2.58,1.45),(.103,.13,3.8),black,stage,.009)
    if abs(i)%4==2:box((x,2.502,1.65),(.012,.01,2.84),dull if i<0 else ice,stage)
    box((x+.037,2.505,1.5),(.006,.012,3.5),gold,stage)
# Radial warm emission gradient behind the figure
sky=material('Eclipse',(.15,.015,.003),1)
nt=sky.node_tree
tex=nt.nodes.new('ShaderNodeTexCoord');dist=nt.nodes.new('ShaderNodeVectorMath');dist.operation='DISTANCE'
dist.inputs[1].default_value=(.5,0,.5)
nt.links.new(tex.outputs['Generated'],dist.inputs[0])
ramp=nt.nodes.new('ShaderNodeValToRGB');nt.links.new(dist.outputs[1],ramp.inputs[0])
r=ramp.color_ramp;r.elements[0].color=(.025,.002,.001,1);r.elements[1].color=(.002,.005,.014,1)
for loc,col in [(.055,(.039,.006,.007)),(.085,(.56,.046,.01)),(.091,(.23,.019,.004)),(.117,(.028,.006,.008)),(.21,(.004,.011,.023))]:
    r.elements.new(loc).color=(*col,1)
nt.links.new(ramp.outputs[0],next(n for n in nt.nodes if n.type=='EMISSION').inputs[0])
box((0,2.92,1.39),(10,.001,10),sky,stage)
for r,w,m in [(.829,.01,fire),(.849,.007,gold),(.865,.002,fire),(.953,.023,gold),(.997,.003,dull)]:
    ring(r,w,1.39,m,stage,vertical=True,cy=2.49)
for i in range(40):
    a=i*pi/20
    ring(.91,.044 if i%5==0 else .021,1.39,fire if i%5==0 else gold,stage,arc=(a-.004,a+.004),vertical=True,cy=2.49)
for z in [.118,.171]:
    box((0,2.25,z),(10,.015,.012 if z<.12 else .004),fire,stage)
random.seed(491)
vs=[];fs=[]
for _ in range(480):
    c=V((random.uniform(-2.2,2.2),random.uniform(-1.48,2.18),random.uniform(-.3,2.9)))
    if abs(c.x)<.31 and c.y<.38:continue
    size=random.uniform(.0007,.0032)
    k=len(vs);vs.extend([c+V(shift)*size for shift in [(-.75,0,0),(.75,0,0),(.1,.77,0),(.6,0,random.uniform(1.1,3.8))]])
    fs.extend([(k,k+1,k+3),(k,k+2,k+3),(k+1,k+2,k+3)])
dust=mesh('Fireflies',vs,fs,spark)
dust.location=(0,0,0);dust.keyframe_insert('location',frame=1)
dust.location=(.29,0,.54);dust.keyframe_insert('location',frame=204)


# Focal height, subject distance and camera orbit planned from the foot and wrist tracks.
camdata=b.data.cameras.new('Prime');cam=b.data.objects.new('Nocturne',camdata)
s.collection.objects.link(cam);s.camera=cam
camdata.sensor_fit='VERTICAL';camdata.sensor_height=36
camdata.dof.use_dof=True;camdata.dof.aperture_fstop=6.4;camdata.dof.aperture_blades=8
# first, last, (angle, target x, advance, height, vertical span, lift, focal length, roll)
cuts=[
(1,21,(-3,0,.06,1.395,.455,.018,65,-2),(4,0,.125,1.254,.83,.12,58,0)),
(22,37,(24,0,.09,.856,1.99,.02,53,1),(31,0,.07,.798,1.91,-.17,53,0)),
(38,68,(34,0,.195,1.145,1.15,.118,61,1),(10,0,.155,1.17,1.045,-.03,58,-3)),
(69,94,(6,0,.212,1.162,.99,.034,48,-3),(-18,0,.412,1.09,1.31,-.145,48,2)),
(95,120,(-41,0,.557,1.041,1.58,-.27,57,3),(-56,.03,.724,1.04,1.59,-.19,54,0)),
(121,146,(55,.055,.849,.78,2.11,-.19,51,1),(40,.058,1.01,.78,2.08,-.36,50,-2)),
(147,163,(-35,0,.827,1.177,1.098,.016,57,2),(-21,0,.857,1.18,.978,-.067,52,-1)),
(164,178,(-13,0,.922,1.132,1.121,-.11,45,-4),(-25,0,.855,1.098,1.29,-.135,51,0)),
(179,204,(24,.032,.831,1.123,1.23,.105,60,1),(-3,0,.649,1.395,.455,.018,65,-2))]
beats=(73,80,87,94,101,108,116,135,164,179)
def camera(f):
    start,end,A,B=next(c for c in cuts if c[0]<=f<=c[1])
    t=(f-start)/(end-start);t=t*.65+.35*t*t*(3-2*t)
    a,x,d,z,h,lift,lens,roll=[u+(v-u)*t for u,v in zip(A,B)]
    k=sum((1 if hit in (73,135,164,179) else .4)*exp(-.65*(f-hit))*cos(1.75*(f-hit)) for hit in beats if f>=hit)
    h*=1-.033*k
    t=V((x,-d,z+.019*k))
    dist=h*lens/36
    cam.location=t+V((-sin(rad(a))*dist,-cos(rad(a))*dist,lift))
    cam.rotation_euler=((t-cam.location).to_track_quat('-Z','Y')@Q((0,0,1),rad(roll+1.6*k))).to_euler()
    camdata.dof.focus_distance=(t-cam.location).length
    camdata.lens=lens
    stage.rotation_euler.z=-rad(a if start in (1,179) else (A[0]+B[0])/2)
    stage.location=(0,-d,0)
    for obj,attr in [(cam,'location'),(cam,'rotation_euler'),(camdata,'lens'),(camdata.dof,'focus_distance'),(stage,'rotation_euler'),(stage,'location')]:
        obj.keyframe_insert(attr,frame=f)
for f in range(1,205):camera(f)
# Angular bursts in world space. Place each burst at the evaluated strike.
for beat,side,power in [(73,'l',1),(80,'r',.32),(87,'l',.34),(94,'r',.4),(101,'l',.4),(108,'r',.46),(116,'r',.7),(135,'kick',1.24),(164,'r',1.28)]:
    s.frame_set(beat)
    kick=side=='kick'
    origin=rig.matrix_world@rig.pose.bones['ball_r' if kick else 'middle_01_'+side].head
    origin.y-=.049
    # A short-lived point light to catch the chamber and the knuckles.
    lamp=b.data.lights.new('Discharge','POINT');lamp.color=(.053,.63,1.0);lamp.shadow_soft_size=.086
    flash=b.data.objects.new('Discharge',lamp);s.collection.objects.link(flash);flash.location=origin+V((.05,-.04,.04))
    for offset,energy in [(-2,0),(-1,.27),(0,1),(1,.31),(3,0)]:
        lamp.energy=energy*power*4
        lamp.keyframe_insert('energy',frame=beat+offset)
    for i in [0,1]:
        vs=[];fs=[]
        for _ in range(round(power*(60 if i else 17))):
            a=random.random()*2*pi
            d=V((cos(a),random.uniform(-.88,.59),sin(a))).normalized()
            lat=V((-sin(a),0,cos(a)))
            w=random.uniform(.00032,.00185);l=random.uniform(.015,.135)
            c=d*random.uniform(.101,.42)
            k=len(vs);vs.extend([c-d*l*.32,c+lat*w,c+d*l,c-lat*w,c+V((0,-w,0))])
            fs.extend([(k,k+1,k+4),(k+1,k+2,k+4),(k+2,k+3,k+4),(k+3,k,k+4)])
        flecks=mesh('Flux',vs,fs,ice if i else spark)
        flecks.visible_shadow=False
        for off,r in [(-1,.01),(0,.55),(1,.9),(2,1.18),(4,1.72),(6,2.03)]:
            flecks.location=origin+V((0,-.021*off,-.0012*off**2));flecks.scale=(r,r,r)
            flecks.keyframe_insert('location',frame=beat+off);flecks.keyframe_insert('scale',frame=beat+off)
        for off,v in [(-1,True),(0,False),(5 if power>.65 else 3,True)]:
            flecks.hide_viewport=v;flecks.hide_render=v
            flecks.keyframe_insert('hide_render',frame=beat+off);flecks.keyframe_insert('hide_viewport',frame=beat+off)
# Soft contact under the cloth shoes, which are unlit in the source asset.
nt=floor.node_tree
for side in ('L','R'):
    tc=nt.nodes.new('ShaderNodeTexCoord');tc.object=b.data.objects['Penumbra '+side]
    d=nt.nodes.new('ShaderNodeVectorMath');d.operation='LENGTH';nt.links.new(tc.outputs['Object'],d.inputs[0])
    ramp=nt.nodes.new('ShaderNodeValToRGB');nt.links.new(d.outputs[1],ramp.inputs[0])
    ramp.color_ramp.elements[0].position=.18;ramp.color_ramp.elements[0].color=(.025,.025,.025,1)
    ramp.color_ramp.elements[1].position=.91
    mx=nt.nodes.new('ShaderNodeMixShader');nt.links.new(ramp.outputs[0],mx.inputs[0])
    surf=nt.nodes.get('Material Output').inputs[0]
    nt.links.new(surf.links[0].from_socket,mx.inputs[2]);nt.links.new(mx.outputs[0],surf)
s.frame_set(1)
if args.save:
    b.context.preferences.filepaths.save_version=0
    b.ops.wm.save_as_mainfile(filepath=str(WORK/'Nocturne.blend'))
out=WORK/args.folder;out.mkdir(exist_ok=True,parents=True)
for seq in args.frames.split(','):
    bounds=[int(v) for v in seq.split('-')]
    for f in range(bounds[0],bounds[-1]+1):
        s.frame_set(f)
        s.render.filepath=str(out/f'{f:04d}.png')
        if not args.resume or not Path(s.render.filepath).exists():
            b.ops.render.render(write_still=True)
