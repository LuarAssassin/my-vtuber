"""Geometry and rig for the star-rose edition. Run from model.py -- --atelier."""
from math import pi, sin, cos, exp, sqrt
import bmesh
import numpy as np
from mathutils import Vector
from atelier_design import CHAINS

HEAD = 'J_Bip_C_Head'


def sat(t):
    return max(0., min(1., t))


def smooth(t):
    x = sat(t)
    return x*x*(3-2*x)


def refine_face(face):
    """Keep the original 56 absolute targets. Fair skin, never the moving lip/eyelid seams.

    The same bind-space offset is applied to all absolute keys. Edge midpoint
    displacements are the exact midpoint of the adjacent native displacements.
    """
    mesh = face.data
    keys = mesh.shape_keys.key_blocks
    bm = bmesh.new()
    bm.from_mesh(mesh)
    bm.verts.ensure_lookup_table()
    count = len(bm.verts)
    original = np.empty((len(keys),count,3),'f')
    for k, a in zip(keys, original):
        k.data.foreach_get('co',a.ravel())
    skin = {v for f in bm.faces if f.material_index == 7 for v in f.verts}
    # A restrained tangential relaxation underneath the cheek. Never smooth
    # through a crease, across the ear, over a socket, or over an open seam.
    for _ in range(3):
        moves = {}
        for v in skin:
            x, d, z = v.co.x*1000, -v.co.y*1000, v.co.z*1000
            if not v.is_manifold or z > 1385 or d < 2:
                continue
            weight = smooth((1381-z)/27)*smooth((d-2)/18)*smooth((92-d)/17)
            weight *= smooth((76-abs(x))/25)*smooth((abs(x)+max(0,1340-z)-10)/20)
            if weight:
                avg = sum((e.other_vert(v).co for e in v.link_edges),Vector())/len(v.link_edges)
                delta = avg-v.co
                moves[v] = (delta*.29 + v.normal*(delta.dot(v.normal)*.71))*weight*.38
        for v,delta in moves.items():
            v.co += delta
        bm.normal_update()
    # Subtle relaxed corners and a gentler slope below the nose in every preset.
    for v in bm.verts:
        x, d, z = abs(v.co.x*1000), -v.co.y*1000, v.co.z*1000
        v.co.z += .00095*smooth(x/14)*exp(-((x-13)/8)**2-((z-1352)/6)**2)*smooth((d-87)/8)
        v.co.y += .00138*exp(-((z-1372)/5.2)**2-(x/6)**2)*smooth((d-103)/7)
        v.co.z += .00127*exp(-((z-1318)/6)**2-(x/10)**2)*smooth((d-43)/19)
    bm.normal_update()
    rest = np.array([v.co[:] for v in bm.verts],'f')
    # A Hermite midpoint with projected end tangents on smooth skin triangles.
    # Indexed by the linear midpoint, before the displacement is added.
    edges = {e for f in bm.faces if f.material_index == 7 for e in f.edges}
    midpoints = {}
    for e in edges:
        a,b = e.verts
        i,j = a.index,b.index
        d = b.co-a.co
        mid = (a.co+b.co)/2
        offset = (b.normal*d.dot(b.normal)-a.normal*d.dot(a.normal))/8
        confidence = smooth((a.normal.dot(b.normal)-.46)/.42) if e.is_manifold else 0
        confidence *= smooth((d.length-.0025)/.006)
        # Avoid the lip seam and any tangential overshoot into the eyeball.
        if -mid.y > .084 and .001 < abs(mid.x) < .026 and 1.343 < mid.z < 1.361:
            confidence = 0
        key = tuple(round(c,6) for c in mid)
        midpoints.setdefault(key,[]).append((i,j,mid+offset*confidence*.88))
    bmesh.ops.subdivide_edges(bm,edges=list(edges),cuts=1,use_grid_fill=True,smooth=0)
    bm.verts.index_update()
    bm.verts.ensure_lookup_table()
    assert len(bm.verts)==count+len(edges)
    assert max((v.co-Vector(rest[v.index])).length for v in list(bm.verts)[:count])<1e-6
    coords = np.empty((len(keys),len(bm.verts),3),'f')
    coords[:,:count,:]=rest+(original-original[0])
    for v in list(bm.verts)[count:]:
        candidates=midpoints.get(tuple(round(c,6) for c in v.co))
        if not candidates:
            # Blender stores a slightly different float32 mix on a few edges.
            nearest=min(midpoints, key=lambda k:(Vector(k)-v.co).length_squared)
            assert (Vector(nearest)-v.co).length<.000003
            candidates=midpoints[nearest]
        i,j,mid = candidates.pop()
        displacement = original[:,i]-original[0,i]+original[:,j]-original[0,j]
        coords[:,v.index] = np.array(mid[:])+.5*displacement
    # Write explicit coordinates so Blender version-dependent interpolation
    # of shape layers cannot replace a key with the bind pose.
    bm.to_mesh(mesh)
    bm.free()
    assert np.isfinite(coords).all() and len(keys)==57
    for k,a in zip(keys,coords):
        k.data.foreach_set('co',a.ravel())
    mesh.vertices.foreach_set('co',coords[0].ravel())
    mesh.update()
    residual = abs((coords[1:,:count]-coords[0,:count])-(original[1:]-original[0])).max()
    print('Atelier facial topology:',count,len(mesh.vertices),'triangles:',len(mesh.polygons),'native residual:',residual)
    assert residual < 3e-7


def add_controls(edit, head, pos):
    for name,points in CHAINS.items():
        parent=edit[head]
        for i,(a,b) in enumerate(zip(points,points[1:])):
            bone=edit.new(f'{name}_{i}')
            bone.head,bone.tail,bone.parent = pos(a),pos(b),parent
            parent=bone


def cascade_weights(x,d,z):
    # Blend neighbouring chains across wide locks to avoid a hinge at x=23.5 mm.
    h=sat((1460-z)/120)
    q=max(0,min(2.999,(1340-z)/120))
    i=int(q)
    left=max(0.,min(3.999,x/58+2))
    k=int(left)
    w={}
    for j,f in [(k,1-(left-k)),(k+1,left-k)]:
        if z>1340:
            w[HEAD]=1-h
            w[f'Cascade_{j}_0']=h*f
        else:
            w[f'Cascade_{j}_{i}']=f*(1-q+i)
            w[f'Cascade_{j}_{i+1}']=f*(q-i)
    # Long hair brushes the fabric at shoulder level. Let the upper back
    # carry this section, while the ends remain free to swing under gravity.
    anchor=smooth((1380-z)/117)*(.29+.26*smooth((z-1070)/153))
    if anchor>0:
        major=sorted(w.items(),key=lambda pair:-pair[1])[:3]
        total=sum(q for _,q in major)
        w={joint:q*(1-anchor)/total for joint,q in major}
        w['J_Bip_C_UpperChest']=anchor
    return w


def lock_weight(name, a,b):
    def weights(x,d,z):
        t=sat((z-a)/(b-a))*2.9999
        i=int(t)
        return {HEAD if i==0 else f'{name}_{i-1}':1-t+i, f'{name}_{i}':t-i}
    return weights


def dress(data,colors,rig,grid,ribbon,tube,spline,torso,hair):
    from atelier_hair import cut
    from atelier_jewels import set_jewels
    colors.update(Crown='344e81',RibbonEdge='cda969',Clavicle='f0c4b5')
    cut(grid,tube,spline,hair)
    for name in ('Silk','Under'):
        for p in data[name][0]:
            if p.y<.032 or p.z>1.36:
                continue
            depth=.105-.041*smooth((abs(p.x)-.094)/.05)
            fade=smooth((1.36-p.z)/.091)*smooth((p.z-1.019)/.093)
            p.y+=max(0.,depth-p.y)*fade*(.89+.11*smooth((p.y-.036)/.025))
    set_jewels(rig)
    # Begin inside the original neck, then round the shoulders down through
    # the collar. A flat vertical bib would leave a visible raw edge in profile.
    def neckline(u,v):
        q=2*u-1
        w,d,z=spline([(27,5,1290),(51,34,1275),(66,61,1263),
                      (70,75,1245),(65,86,1226),(54,93,1214)],v)
        return q*w,d-(12+9*v)*q*q,z-(3*(1-v)+3.7)*q*q
    grid('Neck',32,32,neckline,torso,flip=True)
    def insert(u,v):
        q=u*2-1
        width,depth,height=spline([(50,95,1233),(52,108,1212),(42,122,1184),
                                   (23,132,1152),(9,131,1137)],v)
        return q*width,depth-(14-10*v)*q*q,height-(6-5*v)*q*q
    grid('Trim',32,28,insert,torso,flip=True)
    for v0 in (.075,.156):
        grid('BlouseShade',40,3,lambda u,v:tuple(a+b for a,b in
             zip(insert(.064+.872*u,v0+v*.027),(0,.74,0))),torso,flip=True)
    for s in (-1,1):
        # The V is a folded, lined edge. Carry its inner edge back under
        # the fabric so that a side or low camera cannot see through it.
        def backing(u,v):
            x,d,z=spline([(3,132,1138),(20,126,1170),(37,102,1212),
                          (50,69,1264),(46,-5,1293),(34,-62,1284)],v)
            return s*(x+u*22),d-u*(24+16*sin(pi*v))-1.3,z-u*22-1.15
        grid('Cravat',12,48,backing,torso,flip=s<0)
        def bib_side(u,v):
            x,d,z=insert(.997,v)
            return s*(x+u*8),d-u*38,z-u*10
        grid('Cravat',8,28,bib_side,torso,flip=s<0)
        tube('Clavicle',[(s*4,74.1,1245,.075),(s*14,70,1248,.415),
                         (s*27,66.2,1250,.46),(s*38,60.7,1252,.071)],torso,18,6)
        ribbon('Tie',[(s*x,d,z,r,s*a) for x,d,z,r,a in [
            (97,75,1216,2,.65),(74,113,1176,13,.58),(47,130,1147,18,.35),
            (17,137,1135,12,.21),(1,134,1129,6,.15)]],torso,cols=15,
            uv=lambda u,v:(1-u if s>0 else u,1-v))
        # Cut on the bias. Unequal lengths and a folded-back hem break
        # the symmetry, and the short central tuck catches the clasp shadow.
        def silk_end(u,v):
            q=2*u-1
            x,d,z,w,a=spline([(1,139,1132,6,.12),(11,137,1111,13,.25),
                (21+s*3,126,1084,18,.39),(29+s*3,113,1052,18,.23),
                (34+s*4,103,1020+7*s,14,-.13),(31+s*6,100,997+8*s,10,-.2)],v)
            f=1.83*(1-abs(q+.26))-.74*sin(3.42*pi*u+v*.5)
            f+=2.15*exp(-((q-.45-.26*v)/.32)**2)
            tip=v**4*(13.5*(1-abs(q-.06))+s*q*4.2)
            return (s*(x+q*w*cos(a)+f*sin(a)),d-q*w*sin(a)+f+3.1*v**5,
                    z+tip-2.63*q*sin(v*pi))
        grid('Tie',22,38,silk_end,torso,lambda u,v:(1-u,v),s==1)
        grid('RibbonEdge',22,2,lambda u,v:tuple(a+b for a,b in
             zip(silk_end(u,.963+v*.008),(0,.34,0))),torso,flip=s==1)
    # A sculpted gathered knot makes physical contact with both folded tails
    # and fills the space under the pierced metal setting in profile.
    def knot(u,v):
        a=2*pi*u
        r,d,z=spline([(7,6,1146),(17,12,1135),(17,15,1126),(11,10,1112),(5,6,1107)],v)
        return r*sin(a),134+d*cos(a),z
    grid('Velvet',36,16,knot,torso,flip=True)
