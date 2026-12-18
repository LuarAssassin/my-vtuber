import math
import bpy
from mathutils import Vector


def add_locks(material, register, tex_dir):
    """Sculpt tapered locks with a lenticular cross section and a continuous painted ridge."""
    mat = material("Mat_Locks", tex_path=tex_dir / "tripo_locks.png", unlit=True)
    paths = [
        # x, forward depth, height, half-width and thickness in mm
        [
            (-14, 139, 1494, 3, 1),
            (-15, 157, 1463, 13, 4),
            (-13, 163, 1426, 16, 4),
            (-6, 157, 1396, 11, 3),
            (4, 147, 1376, 5, 2),
            (10, 140, 1364, 0.05, 0.03),
        ],
        [
            (11, 134, 1498, 3, 1),
            (19, 154, 1460, 11, 3),
            (24, 156, 1427, 13, 3),
            (25, 151, 1401, 10, 3),
            (21, 146, 1385, 5, 2),
            (14, 140, 1375, 0.1, 0.05),
        ],
        [
            (-30, 131, 1490, 3, 1),
            (-37, 151, 1457, 10, 3),
            (-43, 150, 1423, 9, 3),
            (-43, 143, 1399, 5, 2),
            (-39, 136, 1385, 0.1, 0.05),
        ],
        [
            (-26, 149, 1469, 2, 1),
            (-26, 157, 1433, 7, 3),
            (-24, 155, 1400, 6, 2),
            (-20, 145, 1386, 3, 1),
            (-14, 138, 1378, 0.1, 0.05),
        ],
        [
            (34, 129, 1493, 2, 1),
            (34, 150, 1461, 9, 4),
            (37, 153, 1430, 10, 4),
            (36, 148, 1403, 8, 3),
            (34, 142, 1393, 5, 2),
            (30, 137, 1381, 0.1, 0.05),
        ],
        [
            (39, 131, 1492, 2, 1),
            (45, 146, 1459, 8, 3),
            (54, 145, 1421, 9, 3),
            (59, 136, 1398, 5, 2),
            (58, 130, 1384, 0.1, 0.05),
        ],
    ]
    for sg in (-1, 1):
        paths.append(
            [
                (sg * x, y, z, w, h)
                for x, y, z, w, h in [
                    (59, 107, 1486, 3, 1),
                    (71, 130, 1447, 10, 4),
                    (79, 128, 1400, 13, 4),
                    (79, 118, 1370, 10, 7),
                    (74, 113, 1349, 9, 7),
                    (65, 114, 1337, 5, 4),
                    (56, 114, 1330, 0.12, 0.08),
                ]
            ]
        )
        paths.append(
            [
                (sg * x, y, z, w, h)
                for x, y, z, w, h in [
                    (78, 99, 1468, 3, 2),
                    (88, 118, 1427, 8, 3),
                    (91, 116, 1388, 7, 2),
                    (89, 108, 1360, 6, 3),
                    (82, 108, 1339, 4, 2),
                    (71, 111, 1327, 0.12, 0.08),
                ]
            ]
        )
    # Thin crossing hairs do not repeat the spacing or thickness of the main locks.
    paths += [
        [
            (-10, 137, 1492, 2, 1),
            (-9, 164, 1448, 3, 1.4),
            (-4, 167, 1418, 2, 1.1),
            (7, 158, 1391, 1.35, 0.8),
            (16, 144, 1375, 0.035, 0.03),
        ],
        [
            (-40, 132, 1488, 2, 1),
            (-51, 149, 1440, 3, 1.3),
            (-55, 146, 1416, 1.5, 0.7),
            (-54, 134, 1395, 0.035, 0.03),
        ],
        [
            (24, 138, 1487, 1.5, 1),
            (35, 158, 1446, 2, 1.5),
            (42, 153, 1416, 1.9, 1),
            (48, 138, 1389, 0.035, 0.03),
        ],
    ]
    # Fine temple filaments bridge the hard scan ends into the tapered silhouette.
    for sg in (-1, 1):
        paths.append(
            [
                (sg * 48, 119, 1495, 2, 1),
                (sg * 56, 146, 1445, 3.4, 1.5),
                (sg * 64, 140, 1411, 4.6, 1.4),
                (sg * 67, 129, 1385, 2.8, 1.2),
                (sg * 69, 122, 1370, 0.04, 0.03),
            ]
        )
    verts, faces, uvs = [], [], []
    for index, path in enumerate(paths):
        x0 = path[0][0]
        path = [(x0 * 0.31, 65, 1530, 1, 0.5), (x0 * 0.64, 105, 1513, 4, 1.2)] + path
        points = [Vector(p) for p in path]
        rings = []
        for j in range(len(points) - 1):
            a, b, c, d = points[max(0, j - 1)], points[j], points[j + 1], points[min(j + 2, len(points) - 1)]
            for i in range(9 if j == len(points) - 2 else 8):
                t = i / 8
                x, y, z, w, h = 0.5 * (
                    2 * b
                    + (-a + c) * t
                    + (2 * a - 5 * b + 4 * c - d) * t * t
                    + (-a + 3 * b - 3 * c + d) * t**3
                )
                # Sink the root into the cap and feather the entry into the highlight.
                root = min(1, max(0, (z - 1450) / 51))
                y -= root * root * 9
                if index < 6:
                    # Bring the forelocks through the cap tangentially, then taper
                    # and bend the free tips to open up the brow windows.
                    y += [2.9, 3, 2.2, 3.3, 1.4, 1.8][index] * min(1, max(0, (z - 1390) / 32)) * (1 - root)
                    airy = min(1, max(0, (1428 - z) / 37))
                    w *= 1 - [0.07, 0.24, 0.37, 0.42, 0.41, 0.45][index] * airy
                    h *= 1 - 0.45 * airy
                    x += [0, -2, -3, 1, -2, 3][index] * airy
                    if index in (2, 5):
                        w *= 1 - 0.17 * airy
                if index in (6, 8):
                    x += math.copysign(2.7 * max(0, 1 - abs(z - 1375) / 42), x)
                w, h = max(0.034, w), max(0.025, h)
                ring = []
                for k in range(16):
                    theta = k * math.pi / 8
                    rx = math.cos(theta)
                    ring.append(len(verts))
                    verts.append(
                        (
                            (x + w * rx) * 0.001,
                            (-y - h * math.sin(theta) + 0.0065 * x * w * rx) * 0.001,
                            z * 0.001,
                        )
                    )
                    uvs.append((0.5 + rx * 0.496, max(0.002, min(0.998, (z - 1325) / 180))))
                if rings:
                    prev = rings[-1]
                    for k in range(16):
                        l = (k + 1) % 16
                        faces.append((prev[k], prev[l], ring[l], ring[k]))
                rings.append(ring)
        faces.extend([tuple(reversed(rings[0])), tuple(rings[-1])])
    mesh = bpy.data.meshes.new("SculptedLocks")
    mesh.from_pydata(verts, [], faces)
    uv = mesh.uv_layers.new()
    for loop in mesh.loops:
        uv.data[loop.index].uv = uvs[loop.vertex_index]
    for f in mesh.polygons:
        f.use_smooth = True
    obj = bpy.data.objects.new("Azure_Fringe", mesh)
    bpy.context.collection.objects.link(obj)
    mesh.materials.append(mat)
    register(obj)
