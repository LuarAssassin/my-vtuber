"""Build the small, rigid star clasp for the live avatar. Run with Blender 5 in background."""
from math import cos, sin, tau, pi
from pathlib import Path
import bpy
import bmesh


OUT = Path(__file__).resolve().parents[1] / 'studio/public/model/astrolabe.glb'
bpy.ops.wm.read_factory_settings(use_empty=True)
mesh = bpy.data.meshes.new('Astrolabe')
bm = bmesh.new()


def alloy(name, rgb, metallic, rough):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    p = m.node_tree.nodes.get('Principled BSDF')
    p.inputs['Base Color'].default_value = (*rgb, 1)
    p.inputs['Metallic'].default_value = metallic
    p.inputs['Roughness'].default_value = rough
    mesh.materials.append(m)
    return len(mesh.materials)-1


gold = alloy('Champagne', (.98, .61, .22), .78, .24)
white = alloy('Platinum', (.88, .93, 1), .64, .21)
blue = alloy('Sapphire', (.016, .25, .72), .22, .15)
night = alloy('Enamel', (.009, .024, .088), .2, .32)


def shell(loops, mat, closed=False):
    """Loft closed cross sections, in mm in the plane of the clasp."""
    rings = [[bm.verts.new((x, -z, y)) for x,y,z in section] for section in loops]
    def face(points):
        bm.faces.new(points).material_index = mat
    n = len(rings[0])
    for a,c in zip(rings, rings[1:] + (rings[:1] if closed else [])):
        for j in range(n):
            face([a[j-1], a[j], c[j], c[j-1]])
    if not closed:
        face(rings[0][::-1])
        face(rings[-1])


def profile(x, y, rings, mat, n=32, stretch=1):
    shell([[(x+cos(i*tau/n)*r, y+sin(i*tau/n)*r*stretch, z) for i in range(n)]
           for z,r in rings], mat)


def orbit(r, width, z, mat):
    shell([[(cos(a)*(r+width*cos(t)), sin(a)*(r+width*cos(t)), z+width*sin(t))
            for t in [i*tau/8 for i in range(8)]] for a in [j*tau/72 for j in range(72)]],
          mat, closed=True)


# Recessed comb mount, a dark enamel bezel, two concentric wire rings.
profile(0, 0, [(-7,4.7),(-1,5.2),(.6,5)], night)
profile(0, 0, [(-.65,8.55),(-.28,9.9),(.71,9.85),(1.0,8.85)], night, 48)
orbit(10.25, .74, .45, gold)
orbit(8.25, .32, 1.03, white)
for i in range(8):
    a = (i+.5)*pi/4
    profile(9.22*cos(a),9.22*sin(a),[(.58,.43),(1.13,.45),(1.38,.19)],gold,8)
# Stepped facets form a compass rose with a blue central stone.
for i in range(8):
    a=i*pi/4
    length,half = ((13.8 if i%4==0 else 16.5),2.77) if i%2==0 else (8.15,1.29)
    def blade(z, taper):
        return [(x*cos(a)-y*sin(a),x*sin(a)+y*cos(a),z)
                for x,y in [(1,0),(4,-half*taper),(length,0),(4,half*taper)]]
    z=1.95 if i%2==0 else 1.1
    shell([blade(z-.39,1),blade(z,1),blade(z+1.14,.07)],white if i%2==0 else gold)
orbit(3.77,.61,3.12,gold)
profile(0,0,[(2.35,3.45),(3.65,3.48),(5.07,2.11),(5.38,.92)],blue,8)
for sign in [-1,1]:
    profile(sign*14.95,0,[(-1.8,.9),(1.6,1.78),(2.32,1.52),(2.92,.66)],gold,12)

bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
assert all(e.is_manifold for e in bm.edges)
assert all(f.calc_area() > 1e-6 for f in bm.faces)
assert bm.calc_volume(signed=True) > 0
bmesh.ops.triangulate(bm,faces=list(bm.faces))
assert all(f.calc_area() > 1e-6 for f in bm.faces)
print('Clasp', len(bm.faces), 'triangles', len(bm.verts), 'vertices')
for v in bm.verts:
    v.co *= .001
bm.to_mesh(mesh)
bm.free()
obj = bpy.data.objects.new('Astrolabe', mesh)
bpy.context.scene.collection.objects.link(obj)
bpy.ops.export_scene.gltf(filepath=str(OUT),export_format='GLB',export_animations=False)
