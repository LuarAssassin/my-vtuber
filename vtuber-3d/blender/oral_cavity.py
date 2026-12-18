"""Cut a seam-matched mouth opening and loft lip, mucosa, roof, teeth and tongue.
All dimensions are in metres. Jaw travel and commissure offsets are additive.
"""

import math
import bmesh
import bpy
import numpy as np


# half-width, aperture, centre, corner rise, pucker, jaw drop (mm)
POSES = {
    "": (12, 0.16, 0, 0.15, 0, 0),
    "aa": (12.5, 17.8, -2.6, 1.6, 0.2, 5.0),
    "ih": (16.4, 5.5, -0.1, 2.3, -0.25, 1.2),
    "ou": (6.6, 7.5, -0.55, -0.25, 2.5, 1.8),
    "ee": (14, 10, -1.1, 1.45, 0, 2.9),
    "oh": (8.7, 16.1, -2.2, 0.15, 1.65, 4.0),
    "happy": (14.7, 8, -0.2, 2.4, 0.1, 2.1),
}
KEYS = [*list(POSES)[1:], "blink_L", "blink_R", "happy_L", "happy_R"]


def tissue(points, key):
    x, y, z = points.T * 1000
    x = x + 2.5
    delta = np.zeros_like(points)
    if key in POSES:
        jaw = POSES[key][-1]
        weight = np.clip((1320 - z) / 24, 0, 1) * np.clip((-y - 45) / 58, 0, 1)
        weight *= np.clip((75 - abs(x)) / 48, 0, 1) * np.clip((z - 1255) / 16, 0, 1)
        delta[:, 2] = -jaw * weight
        delta[:, 1] = 0.32 * jaw * weight
    else:
        side = 1 if key.endswith("L") else -1
        strength = 1 if key.startswith("happy") else 0.39
        cheek = np.exp(-(((x - side * 42) / 22) ** 2) - ((z - 1341) / 16) ** 2)
        cheek *= np.clip((1359 - z) / 9, 0, 1) * np.clip((-y - 78) / 25, 0, 1)
        delta[:, 1] = -1.85 * cheek * strength
        delta[:, 2] = 3.4 * cheek * strength
        delta[:, 0] = side * 0.8 * cheek * strength
    return delta * 0.001


def open_face(body, face_flags):
    mesh = body.data
    p = np.array([v.co[:] for v in mesh.vertices])
    tri = np.array([f.vertices[:] for f in mesh.polygons])
    x, y, z = p.T
    cut = (((x + 0.0025) / 0.020) ** 2 + ((z - 1.310) / 0.014) ** 2 < 1) & (y < -0.1)
    selected = face_flags & cut[tri].any(1)
    # Weld only for finding the boundary. Preserve chart seams and original skin.
    _, first, inv = np.unique(p.round(7), axis=0, return_inverse=True, return_index=True)
    pts = p[first]
    t = inv.ravel()[tri[selected]]
    edges, count = np.unique(
        np.sort(t[:, [0, 1, 1, 2, 2, 0]].reshape(-1, 2), axis=1), axis=0, return_counts=True
    )
    border = edges[count == 1]
    ids = np.unique(border)
    angles = np.arctan2((pts[ids, 2] - 1.310) / 0.014, (pts[ids, 0] + 0.0025) / 0.020)
    order = np.argsort(angles)
    ids, angles = ids[order], angles[order]
    assert {tuple(sorted((i, j))) for i, j in zip(ids, np.roll(ids, -1))} == set(map(tuple, border))
    facial_points = np.unique(tri[face_flags])
    skin = np.zeros(len(p), bool)
    skin[facial_points] = True
    front = skin & (abs(x + 0.0025) < 0.065) & (y < -0.072) & (z > 1.266) & (z < 1.36)
    # Taper into the existing neck weights outside the incision, preserving
    # the jaw contour instead of introducing a hard change at the chin.
    w = np.clip((0.065 - abs(x + 0.0025)) / 0.031, 0, 1) * np.clip((-y - 0.072) / 0.032, 0, 1)
    w *= np.clip((z - 1.266) / 0.019, 0, 1) * np.clip((1.36 - z) / 0.025, 0, 1)
    head = body.vertex_groups["J_Bip_C_Head"]
    for i in np.where(front)[0]:
        amount = float(w[i] ** 2 * (3 - 2 * w[i]))
        groups = [(g.group, g.weight) for g in mesh.vertices[int(i)].groups]
        extra = amount
        for index, weight in groups:
            if index == head.index:
                extra += (1 - amount) * weight
            else:
                body.vertex_groups[index].add([int(i)], (1 - amount) * weight, "REPLACE")
        head.add([int(i)], extra, "REPLACE")
    bm = bmesh.new()
    bm.from_mesh(mesh)
    bm.faces.ensure_lookup_table()
    bmesh.ops.delete(bm, geom=[bm.faces[int(i)] for i in np.where(selected)[0]], context="FACES")
    bm.to_mesh(mesh)
    bm.free()
    mesh.update()
    p = np.array([v.co[:] for v in mesh.vertices])
    body.shape_key_add(name="Basis")
    for key in KEYS:
        delta = tissue(p, key)
        body.shape_key_add(name=key).data.foreach_set("co", (p + delta).astype("f").ravel())
    return pts[ids], angles


def add_mouth(material, register, boundary):
    border, angles = boundary
    mats = [
        material("Mat_" + name, base_srgb=rgb, unlit=True)
        for name, rgb in [
            ("LipSkin", (1, 0.9294, 0.8863)),
            ("Lip", (0.48, 0.235, 0.254)),
            ("Mucosa", (0.385, 0.125, 0.18)),
            ("Throat", (0.226, 0.064, 0.121)),
            ("Teeth", (1, 0.944, 0.899)),
            ("Tongue", (0.892, 0.424, 0.48)),
            ("LipLight", (1, 0.871, 0.823)),
        ]
    ]
    outline = material("Mat_ProfileInk", base_srgb=(0.255, 0.155, 0.189), unlit=True)
    outline.use_backface_culling = True
    mats.append(outline)
    # Include every scan edge endpoint along with uniform samples on the lip.
    theta = np.unique(np.r_[angles, np.linspace(-math.pi, math.pi, 97)[:-1]])
    n = len(theta)
    a = np.r_[angles[-1] - math.tau, angles, angles[0] + math.tau]
    faces, colors = [], []
    # Resampling a coarse boundary leaves T-junctions (single-pixel cracks
    # after skinning). Only the original edge endpoints may touch the body.
    anchors = np.searchsorted(theta, angles)
    nearest = anchors[np.cos(theta[:, None] - angles[None, :]).argmax(axis=1)]

    def generate(key):
        width, height, center, smile, pucker, jaw = POSES.get(key, POSES[""])
        x, s = np.cos(theta), np.sin(theta)
        rise = smile * x * x
        if key.endswith(("_L", "_R")):
            side = 1 if key.endswith("L") else -1
            rise += (1.65 if key.startswith("happy") else 1.07) * np.maximum(side * x, 0) ** 2
        bx = width * x
        bz = center + rise + 0.5 * height * s
        by = -129.25 - 0.30 * bz + 0.015 * bx**2 + 0.009 * bz**2 - pucker * (1 - 0.48 * x * x)
        by += 0.112 * height * x * x
        edge = np.column_stack([bx - 2.5, by, bz + 1310])
        outer = (border + tissue(border, key)) * 1000
        outer = np.column_stack([np.interp(theta, a, np.r_[c[-1], c, c[0]]) for c in outer.T])
        vertices = []

        def join(points, color=None):
            k = len(vertices)
            if not key and color is not None:
                for i in range(n):
                    j = (i + 1) % n
                    if k == n:
                        a0, a1 = int(nearest[i]), int(nearest[j])
                        face = (a0, k + j, k + i) if a0 == a1 else (a0, a1, k + j, k + i)
                    else:
                        face = (k - n + i, k - n + j, k + j, k + i)
                    faces.append(face)
                    colors.append(color if isinstance(color, int) else int(color[i]))
            vertices.extend(points)

        join(outer)
        for f, bulge in [
            (0.13, -0.55),
            (0.27, -1.37),
            (0.42, -1.47),
            (0.56, -0.52),
            (0.72, 0.86),
            (0.83, 1.35),
            (0.93, 1.18),
        ]:
            q = outer * (1 - f) + edge * f
            q[:, 1] -= (bulge + (s < 0) * 0.32) * abs(s) ** 1.2
            # Preserve a rounded, slightly tucked philtrum instead of a straight
            # segment to the nose, even under a narrow rounded vowel.
            q[:, 1] += 0.58 * np.maximum(s, 0) ** 3 * math.sin(f * math.pi)
            join(q, 0)
        rim = edge.copy()
        rim[:, 1] -= 0.74 * abs(s)
        rim[:, 2] += 0.42 * s
        join(rim, np.where(s < -0.42, 6, 0))
        join(edge, 1)
        for depth, scale, col in [(1.3, 0.99, 2), (4.1, 0.94, 2), (9, 0.77, 3), (12, 0.4, 3)]:
            q = edge.copy()
            q[:, 0] = bx * scale - 2.5
            q[:, 1] += depth
            q[:, 2] = 1310 + center + (bz - center) * scale
            join(q, col)
        if not key:
            faces.append(tuple(range(len(vertices) - n, len(vertices))))
            colors.append(3)
        # Two convex shelves set inside the cavity, in front of the rear wall.
        for teeth in [True, False]:
            k = len(vertices)
            for j in range(7):
                v = j / 6
                for i in range(41):
                    t = (i / 20 - 1) * (0.81 if teeth else 0.90)
                    bell = math.sqrt(1 - t * t)
                    lift = smile * t * t
                    if key.endswith(("_L", "_R")):
                        lift += (1.65 if key.startswith("happy") else 1.07) * max(0, t * side) ** 2
                    h = (0.52 - v * 0.19 * (1 - t * t)) if teeth else (-0.52 + v * 0.42 * (1 - t * t))
                    z = center + lift + height * bell * h
                    depth = (1.45 + 0.5 * v) if teeth else (3.8 + 1.75 * v - 1.25 * math.sin(v * math.pi))
                    y = (
                        -129.25
                        - 0.32 * z
                        + 0.015 * (width * t) ** 2
                        + 0.009 * z * z
                        - pucker * (1 - 0.48 * t * t)
                        + depth
                    )
                    vertices.append([width * t - 2.5, y, z + 1310])
                    if not key and j and i:
                        m = k + j * 41 + i
                        faces.append((m - 42, m - 41, m, m - 1))
                        colors.append(4 if teeth else 5)
        # A back-facing hull just on the outer lip continues the facial ink
        # at grazing angles. Never add an outline to the oral interior.
        k = len(vertices)
        shell = np.array(vertices[: 11 * n])
        shell[:, 1] -= 0.58 * np.tile(0.84 + 0.16 * np.abs(s), 11)
        vertices.extend(shell)
        if not key:
            for f in faces[: 10 * n]:
                faces.append(tuple(k + i for i in reversed(f)))
                colors.append(7)
        return (np.asarray(vertices) * 0.001).astype("f")

    mesh = bpy.data.meshes.new("OralCavity")
    basis = generate("")
    used = np.unique([i for face in faces for i in face])
    compact = {old: i for i, old in enumerate(used)}
    mesh.from_pydata(basis[used].tolist(), [], [tuple(compact[i] for i in f) for f in faces])
    for mat in mats:
        mesh.materials.append(mat)
    for f, c in zip(mesh.polygons, colors):
        f.material_index = c
        f.use_smooth = True
    obj = bpy.data.objects.new("Azure_OralCavity", mesh)
    bpy.context.collection.objects.link(obj)
    obj.shape_key_add(name="Basis")
    for key in KEYS:
        obj.shape_key_add(name=key).data.foreach_set("co", generate(key)[used].ravel())
    register(obj)
