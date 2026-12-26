"""Low-frequency, bind-space contact for VRM, Blender and the web avatar.

Bake only short local occlusion distances. The live key, fill and rim are not
baked. Long moving locks never project a permanent shadow onto the chest.
"""
from math import cos, sin, sqrt, pi
from mathutils import Vector
from mathutils.bvhtree import BVHTree
import bpy

HAIR=('Fringe','Starlight','Silk','Under','Crown','Braid','Bandeau','Rib','Velvet')
CLOTH=('Collar','Tie','BlouseShade','Trim','Cravat','Midnight','Ivory','Cuff')


def tree(scene,names):
    coords,polys=[],[]
    for obj in scene:
        if obj.type!='MESH' or obj.name.removeprefix('Atelier_') not in names:
            continue
        offset=len(coords)
        coords.extend(v.co[:] for v in obj.data.vertices)
        polys.extend(tuple(i+offset for i in p.vertices) for p in obj.data.polygons)
    return BVHTree.FromPolygons(coords,polys,epsilon=.000015)


def cone(n):
    samples=[]
    for i in range(n):
        phi=pi*(3-sqrt(5))*i
        y=(i+.5)/n*.91
        s=sqrt(y)
        samples.append((cos(phi)*s,sin(phi)*s,sqrt(1-y)))
    return samples


def bake(scene):
    mane=tree(scene,HAIR+('Compass_Clasp',))
    collar=tree(scene,CLOTH+('Compass_Brooch',))
    hands=tree(scene,('Body','Cuff','Midnight'))
    count=0
    for ob in scene:
        if ob.type!='MESH':
            continue
        name=ob.name.removeprefix('Atelier_')
        skin=name in ('Face','Neck','Body')
        hair=name in HAIR
        if not (hair or skin or name in ('Ivory','Tie','Collar','Cravat','Trim')):
            continue
        mesh=ob.data
        mesh.update()
        relevant=None
        if name in ('Face','Body'):
            relevant={i for f in mesh.polygons
                      if mesh.materials[f.material_index].name in ('Porcelain','Nape','Skin')
                      for i in f.vertices}
        rays=cone(30 if skin else 13)
        values=[0.]*len(mesh.vertices)
        bvh=mane if hair or name=='Face' else collar
        reach=.033 if skin else (.014 if hair else .023)
        for v in mesh.vertices:
            if relevant is not None and v.index not in relevant:
                continue
            p=v.co
            hand=name=='Body' and abs(p.x)>.49
            if name=='Body':
                bvh=hands if hand else collar
                reach=.015 if hand else .033
            if name=='Ivory' and (p.z<1.003 or abs(p.x)>.172):
                continue
            if hair:
                # Hair cards point either way. Use the hemisphere outside the
                # head, not winding order, to measure contact between layers.
                axis=Vector((p.x,(p.y-.014)*.79,max(0.,p.z-1.434)))
                if p.z<1.36:
                    axis.x*=.56
                axis.normalize()
                n=v.normal.copy()
                if n.dot(axis)<0:
                    n.negate()
                n=(.58*n+.42*axis).normalized()
            elif hand:
                n=v.normal.copy()
            elif name in ('Face','Body'):
                n=(v.normal+Vector((0,-.16,.52))).normalized()
            else:
                n=v.normal.copy()
                if n.y>0:
                    n.negate()
            if n.length_squared<.01:
                continue
            t=n.orthogonal().normalized()
            w=n.cross(t)
            origin=p+.00043*n
            total=0
            for x,y,z in rays:
                d=x*t+y*w+z*n
                distance=bvh.ray_cast(origin,d,reach)[3]
                if distance is not None:
                    total+=(1-distance/reach)**1.33
            values[v.index]=total/len(rays)
            count+=1
        # Blur over mesh neighbours only. The separation between independent
        # locks is precisely the information that needs to survive filtering.
        adjacency=[[] for _ in values]
        for e in mesh.edges:
            a,b=e.vertices
            adjacency[a].append(b)
            adjacency[b].append(a)
        for _ in range(1 if skin else 2):
            values=[value*.52+.48*sum(values[j] for j in nb)/max(1,len(nb))
                    for value,nb in zip(values,adjacency)]
        colors=mesh.color_attributes.new(name='Contact',type='BYTE_COLOR',domain='POINT')
        mesh.color_attributes.active_color=colors
        absorption=(.166,.421,.39) if skin else (.576,.607,.45) if hair else (.675,.66,.572)
        for i,f in enumerate(values):
            occlusion=min(.96,f*(1.357 if skin else 1.29))
            colors.data[i].color=(*(1-occlusion*k for k in absorption),1.)
        # Give the packed Blender project the same contact multiplier. The glTF
        # exporter reads the active colour attribute directly.
        for material in mesh.materials:
            if not material or not (material.name in ('Nape','Porcelain','Skin') or name not in ('Face','Body')):
                continue
            if any(n.name=='ContactTint' for n in material.node_tree.nodes):
                continue
            nodes=material.node_tree.nodes
            links=material.node_tree.links
            pin=nodes.get('Principled BSDF').inputs['Base Color']
            if not pin.is_linked:
                # The glTF exporter cannot recover a uniform baseColorFactor
                # from a MixRGB constant. Export these swatches directly.
                continue
            multiply=nodes.new('ShaderNodeMixRGB')
            multiply.name='ContactTint'
            multiply.blend_type='MULTIPLY'
            multiply.inputs[0].default_value=1
            multiply.location=(-96,291)
            links.new(pin.links[0].from_socket,multiply.inputs[1])
            col=nodes.new('ShaderNodeVertexColor')
            col.layer_name='Contact'
            col.location=(-382,-56)
            links.new(col.outputs['Color'],multiply.inputs[2])
            links.new(multiply.outputs[0],pin)
    print('Contact: shaded',count,'vertices')
