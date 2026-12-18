"""Curved corneas, independent occluding lids, expression-linked brows and raised brooch."""

import math
import bpy
from sculpt_tripo import orbital_y


def build_features(material, register, tex_dir):
    ink = material("Mat_EyeLash", base_srgb=(0.125, 0.083, 0.098), unlit=True)
    crease = material("Mat_Crease", base_srgb=(0.69, 0.48, 0.46), unlit=True)
    brow = material("Mat_EyeBrow", base_srgb=(0.259, 0.225, 0.265), unlit=True)
    eye = material("Mat_Iris", tex_path=tex_dir / "tripo_iris.png", unlit=True)
    lid = material("Mat_Lid", base_srgb=(1, 0.9294, 0.8863), unlit=True)
    fold = material("Mat_Fold", base_srgb=(0.95, 0.797, 0.75), unlit=True)

    def surface(name, mat, nu, nv, fn, keys=(), flip=False):
        params = [(i / nu, j / nv) for j in range(nv + 1) for i in range(nu + 1)]
        faces = []
        for j in range(nv):
            for i in range(nu):
                a = j * (nu + 1) + i
                quad = (a, a + 1, a + nu + 2, a + nu + 1)
                faces.append(quad[::-1] if flip else quad)
        mesh = bpy.data.meshes.new(name + "_Mesh")
        mesh.from_pydata([fn(u, v, "") for u, v in params], [], faces)
        uv = mesh.uv_layers.new()
        for loop in mesh.loops:
            u, v = params[loop.vertex_index]
            if mat == eye:
                # Project in physical space, independent of slide or lash shape.
                x, _, z = mesh.vertices[loop.vertex_index].co
                u = 0.5 + (sg * (x + 0.0015) - 0.0437) / 0.054
                v = 0.5 + (z - 1.3705) / 0.030
            uv.data[loop.index].uv = (1 - u if flip else u, v)
        obj = bpy.data.objects.new(name, mesh)
        bpy.context.collection.objects.link(obj)
        mesh.materials.append(mat)
        if keys:
            obj.shape_key_add(name="Basis")
            for key in keys:
                sk = obj.shape_key_add(name=key)
                for pt, (u, v) in zip(sk.data, params):
                    pt.co = fn(u, v, key)
                if mat in (lid, fold, ink, crease) and "wing" not in name:
                    # A linear morph travels on a chord. Restore its missing
                    # sagittal depth with a second, midpoint-only shape.
                    arc = obj.shape_key_add(name="arc_" + key)
                    for vertex, closed, correction in zip(mesh.vertices, sk.data, arc.data):
                        x, y, z = vertex.co
                        mid = 1.3706 + 0.0022 * ((sg * (x + 0.0015) - 0.045) / 0.0235)

                        def depth(height):
                            return math.sqrt(0.061**2 - (height - mid) ** 2)

                        sag = depth((z + closed.co.z) / 2) - (depth(z) + depth(closed.co.z)) / 2
                        correction.co = (x, y - sag, z)
        register(obj)

    # Recess a thin curved bridge behind each slit where the source side-lock
    # meets the cheek. It only shows through the gap at grazing angles.
    backing = material("Mat_Cheek", base_srgb=(0.985, 0.855, 0.81), unlit=True)
    for side, sg in [("L", 1), ("R", -1)]:

        def cheek_pt(u, v, key):
            x = sg * (0.0645 + 0.0057 * (2 * u - 1) * (1 - 0.72 * (2 * v - 1) ** 2))
            z = 1.333 + 0.019 * v
            return x, -0.1022 + 0.0016 * u + 0.005 * (v - 0.5) ** 2, z

        surface("Azure_Cheek_" + side, backing, 12, 12, cheek_pt, flip=sg < 0)
        keys = ("blink_" + side, "happy_" + side)

        def eye_pt(u, v, key, part):
            t = 2 * u - 1
            x = -0.0015 + sg * (0.045 + 0.0235 * t)
            bell = max(0, 1 - t * t)
            mid = 1.3706 + 0.0022 * t
            high = mid + 0.0093 * bell**0.57
            base = mid - 0.0119 * bell**0.70
            shut = 1.3706 + 0.0022 * t + (0.0068 if key == keys[1] else -0.0056) * bell**0.85
            top = shut if key else high
            low = shut if key else base
            # A stationary corneal cap. The two opaque lids move along concentric
            # arcs. Their offset exceeds the chord sagitta at half closure.
            z = top
            extra = 0
            if part == "iris":
                z = base + (high - base) * v
            elif part in ("upper", "under"):
                start, end = (high + 0.0006 * bell, top) if part == "upper" else (base - 0.00055 * bell, low)
                z = start + (end - start) * v
                extra = 0.00124 + 0.00014 * math.sin(math.pi * v)
            elif part == "lash":
                width = (0.0037 if key else 0.00465) * bell**0.50 * (1 + 0.58 * t)
                z = top + (v - 0.44) * width
                extra = 0.00198
            elif part == "wing":
                x = -0.0015 + sg * (0.0634 + 0.0114 * u)
                z = 1.37502 + (0.0027 if not key else 0.0009) * u + (v - 0.49) * 0.00325 * (1 - u) ** 1.4
                if key:
                    z += (0.0005 if key == keys[1] else -0.00405) * (1 - u)
                extra = 0.00286
            elif part == "crease":
                z = top + ((0.0036 if key else 0.00525) + (v - 0.5) * 0.00061) * bell**0.68
                extra = 0.00209
            elif part == "fold":
                z = top + (0.001 + v * 0.0029) * bell**0.62
                extra = 0.00148
            else:
                z = low + (v - 0.5) * 0.00065 * bell**0.55 * (0.32 + 0.68 * abs(t))
                extra = 0.00151
            # Radius in the vertical meridian is 61 mm. Horizontal curvature
            # blends into the original orbital surface near the canthi.
            arc = math.sqrt(0.061**2 - (z - mid) ** 2) - 0.061
            push = 0.00082 + 0.00125 * bell + arc + extra
            return x, orbital_y(x, z) - push, z

        for part, mat, nu, nv in [
            ("iris", eye, 64, 24),
            ("upper", lid, 64, 10),
            ("under", lid, 64, 10),
            ("fold", fold, 64, 3),
            ("lash", ink, 64, 4),
            ("lower", crease, 64, 2),
            ("crease", crease, 64, 2),
            ("wing", ink, 16, 2),
        ]:
            surface(
                "Azure_" + part + "_" + side,
                mat,
                nu,
                nv,
                lambda u, v, k: eye_pt(u, v, k, part),
                () if part == "iris" else keys,
                sg < 0,
            )

        def brow_pt(u, v, key):
            x = -0.0015 + sg * (0.016 + 0.053 * u)
            z = 1.3930 + 0.0032 * math.sin(math.pi * u) + 0.0034 * u
            z += (v - 0.5) * 0.00245 * math.sin(math.pi * u) ** 0.48 * (1.25 - 0.58 * u)
            if key == keys[0]:
                z -= 0.0019 * math.sin(math.pi * u)
            elif key == keys[1]:
                z += 0.0038 * (1 - u) + 0.0014
            elif key == "browUp":
                z += 0.0044 * (1 - 0.4 * u)
            elif key == "browAngry":
                z += 0.006 * (u - 0.72)
            return x, orbital_y(x, z) - 0.00265, z

        surface("Azure_brow_" + side, brow, 48, 3, brow_pt, keys + ("browUp", "browAngry"), sg < 0)

    build_brooch(material, register)


def build_brooch(material, register):
    # Raised diamond with bevelled silver flanks and an inset four-point compass.
    colors = [
        (0.14, 0.14, 0.19),
        (0.43, 0.46, 0.53),
        (0.93, 0.94, 0.95),
        (0.66, 0.70, 0.76),
        (1, 0.99, 0.96),
        (0.23, 0.25, 0.31),
    ]
    mats = [material("Mat_Silver" + str(i), base_srgb=c, unlit=True) for i, c in enumerate(colors)]
    verts, faces, indices = [], [], []

    def ring(scale, depth, star=False):
        ids = []
        for i in range(8):
            a = i * math.pi / 4
            radius = scale * (1 if i % 2 == 0 else (0.25 if star else 0.707107))
            ids.append(len(verts))
            verts.append(
                (-0.003 + math.sin(a) * radius * 0.0132, -depth, 1.112 + math.cos(a) * radius * 0.017)
            )
        return ids

    def join(a, b, colors):
        for i in range(8):
            j = (i + 1) % 8
            faces.append((a[i], b[i], b[j], a[j]))
            indices.append(colors[i % len(colors)])

    r0 = ring(1.04, 0.161)
    r1 = ring(1.04, 0.176)
    r2 = ring(0.955, 0.177)
    r3 = ring(0.84, 0.178)
    r4 = ring(0.75, 0.177)
    r5 = ring(0.72, 0.1772, True)
    r6 = ring(0.19, 0.1795)
    join(r0, r1, [0])
    join(r1, r2, [0])
    join(r2, r3, [2, 4, 3, 2, 1, 2, 4, 3])
    join(r3, r4, [1, 1, 2, 2, 3, 3, 1, 1])
    join(r4, r5, [5, 0])
    join(r5, r6, [4, 3, 2, 1, 3, 2, 1, 4])
    faces.append(tuple(reversed(r6)))
    indices.append(0)
    mesh = bpy.data.meshes.new("Silver_Locket")
    mesh.from_pydata(verts, [], faces)
    obj = bpy.data.objects.new("Azure_Diamond", mesh)
    bpy.context.collection.objects.link(obj)
    for mat in mats:
        mesh.materials.append(mat)
    for poly, i in zip(mesh.polygons, indices):
        poly.material_index = i
    register(obj)
