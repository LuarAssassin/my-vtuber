"""Two skinned, self-contained compass roses. All lofts are closed solids in mm."""
from math import pi, tau, cos, sin
import json
from pathlib import Path
import bpy
import bmesh
from mathutils import Vector

FINISHES = {
    'Champagne': ('f5c772', .78,.238),
    'Platinum': ('fffcf3', .68,.21),
    'Palladium': ('98b6d7', .72,.256),
    'Enamel': ('172957', .19,.33),
    'Sapphire': ('2279d1', .24,.158),
}


def materials():
    result={}
    for name,(hexcode,metal,roughness) in FINISHES.items():
        material=bpy.data.materials.new(name)
        if not material.node_tree:
            material.use_nodes=True
        shader=material.node_tree.nodes.get('Principled BSDF')
        rgba=[(a/255)**2.2 for a in bytes.fromhex(hexcode)]+[1]
        material.diffuse_color=rgba
        shader.inputs['Base Color'].default_value=rgba
        shader.inputs['Roughness'].default_value=roughness
        shader.inputs['Metallic'].default_value=metal
        if name in ('Enamel','Sapphire'):
            shader.inputs['Coat Weight'].default_value=.65
            shader.inputs['Coat Roughness'].default_value=.124
        result[name]=material
    return result


def make(rig,name,mats,bone,center,yaw,up,tilt,lapel=False):
    mesh=bpy.data.meshes.new(name)
    for m in mats.values():
        mesh.materials.append(m)
    bm=bmesh.new()
    # Work in a tangent frame. The shallow negative sag conforms to the lock.
    normal=Vector((sin(yaw)*cos(up),-cos(yaw)*cos(up),sin(up)))
    right=Vector((cos(yaw),sin(yaw),0))
    vertical=normal.cross(right)
    origin=Vector((center[0],-center[1],center[2]))
    def vertex(x,y,z):
        a=x*cos(tilt)-y*sin(tilt)
        h=x*sin(tilt)+y*cos(tilt)
        if not lapel:
            z-=.011*a*a+.0029*h*h
        return bm.verts.new(origin+right*a+vertical*h+normal*z)

    def loft(sections,material,ring=False,smooth=False):
        rings=[[vertex(*p) for p in row] for row in sections]
        def polygon(verts,polish):
            f=bm.faces.new(verts)
            f.material_index=list(mats).index(material)
            f.smooth=polish
        for a,b in zip(rings,rings[1:]+(rings[:1] if ring else [])):
            for j in range(len(a)):
                polygon([a[j-1],a[j],b[j],b[j-1]],smooth)
        if not ring:
            polygon(rings[0][::-1],False)
            polygon(rings[-1],False)

    def oval(x,y,profile,mat,n=32,aspect=1,smooth=True):
        loft([[(x+r*cos(tau*j/n),y+r*aspect*sin(tau*j/n),z) for j in range(n)]
             for z,r in profile],mat,smooth=smooth)

    def wire(radius,z,r,mat,n=56,aspect=1,phase=0):
        loft([[((radius+r*cos(tau*i/8))*cos(tau*j/n+phase),
                (radius+r*cos(tau*i/8))*sin(tau*j/n+phase)*aspect,
                z+r*sin(tau*i/8)) for i in range(8)] for j in range(n)],mat,True,n>8)

    if lapel:
        # Pierced platinum diamond, inner line of champagne gold, enamel field.
        wire(18.9,1.45,1.95,'Palladium',4,1.178)
        wire(18.42,2.91,1.16,'Platinum',4,1.178)
        wire(16.4,2.14,.76,'Champagne',4,1.178)
        oval(0,0,[(-3.5,15),(-.75,17),(.58,16.05)],'Enamel',4,1.178,False)
        wire(9.45,1.13,.62,'Champagne')
        for sign in (-1,1):
            oval(sign*18.75,0,[(.26,1.27),(2.43,2.54),(3.39,1.63)],'Champagne',12)
            oval(sign*18.75,0,[(3.18,1.41),(4.05,.92)],'Sapphire',8,smooth=False)
    else:
        # Recess the backing in the braid. There is no external peg.
        oval(0,0,[(-2.51,7.26),(-.81,10.47),(.33,10.59),(.62,9.92)],'Enamel',48)
        wire(10.65,.31,.93,'Champagne')
        wire(8.82,.76,.32,'Platinum')
        for i in range(8):
            a=pi/8+i*pi/4
            oval(9.58*cos(a),9.58*sin(a),[(.33,.29),(.85,.52),(1.32,.24)],'Champagne',8)
    # Alternating rhodium and champagne facets rise to individually bevelled ridges.
    for i in range(8):
        a=pi*i/4
        if i%2==0:
            half=3.36 if lapel else 3.73
            length=(15.93 if lapel else 15.14) if i%4==0 else (18.73 if lapel else 18.67)
            mat='Platinum'
        else:
            length,half,mat=(8.78,1.95,'Champagne')
        base=(2.87 if lapel else 1.46) if i%2==0 else (1.89 if lapel else .94)
        def blade(z, taper):
            return [(x*cos(a)-y*sin(a),x*sin(a)+y*cos(a),z)
                    for x,y in [(1.2,0),(4.21,-half*taper),(length,0),(4.21,half*taper)]]
        loft([blade(base-.61,1),blade(base,1),blade(base+1.37,.055)],mat)
    z=4.18 if lapel else 2.82
    wire(4.42,z,.76,'Champagne',40)
    oval(0,0,[(z-1.08,4.02),(z+.4,4.06),(z+1.77,2.86),(z+2.06,1.69)],'Sapphire',10,1.055,False)
    oval(-1.66,1.66,[(z+1.16,.29),(z+1.85,.53),(z+2.15,.26)],'Platinum',8)
    bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces))
    bmesh.ops.triangulate(bm,faces=list(bm.faces))
    bm.normal_update()
    assert all(e.is_manifold and e.is_contiguous for e in bm.edges)
    assert all(f.calc_area()>1e-6 for f in bm.faces)
    # Verify each disconnected piece. A positive total can conceal flipped parts.
    open_faces=set(bm.faces)
    volumes=[]
    while open_faces:
        todo=[open_faces.pop()]
        part=[]
        while todo:
            f=todo.pop()
            part.append(f)
            for e in f.edges:
                for neighbor in e.link_faces:
                    if neighbor in open_faces:
                        open_faces.remove(neighbor)
                        todo.append(neighbor)
        ref=part[0].verts[0].co
        volume=0
        for f in part:
            a,b,c=[v.co-ref for v in f.verts]
            volume+=a.dot(b.cross(c))/6
        if volume<0:
            bmesh.ops.reverse_faces(bm,faces=part)
            volume=-volume
        assert volume>1.e-5
        volumes.append(volume)
    result=dict(triangles=len(bm.faces),solids=len(volumes),minVolumeMm3=min(volumes),
                minAreaMm2=min(f.calc_area() for f in bm.faces),boundary=0,nonmanifold=0)
    print(name, result)
    for v in bm.verts:
        v.co*=.001
    bm.to_mesh(mesh)
    bm.free()
    mesh.update()
    obj=bpy.data.objects.new(name,mesh)
    bpy.context.collection.objects.link(obj)
    obj.parent=rig
    obj.vertex_groups.new(name=bone).add(list(range(len(mesh.vertices))),1,'REPLACE')
    obj.modifiers.new('Humanoid','ARMATURE').object=rig
    return result


def set_jewels(rig):
    mats=materials()
    stats={
        'Clasp':make(rig,'Compass_Clasp',mats,'J_Bip_C_Head',(76,89.7,1464),.73,-.078,-.18),
        'Brooch':make(rig,'Compass_Brooch',mats,'J_Bip_C_Chest',(0,148.6,1127),0,-.02,0,True),
    }
    Path('work/jewels.json').write_text(json.dumps(stats,indent=2))
