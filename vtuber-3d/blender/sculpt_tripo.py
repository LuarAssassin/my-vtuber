"""Surface corrections for the locked UniRig source. Coordinates in metres, -Y front."""

import numpy as np
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def ramp(x, lo, hi):
    u = np.clip((x - lo) / (hi - lo), 0, 1)
    return u * u * (3 - 2 * u)


def orbital_y(x, z):
    return -0.128 + 4.95 * (x + 0.0015) ** 2 - 0.14 * (z - 1.375)


def lip_y(x, z):
    dz = z - 1.310
    return -0.1285 + 6.4 * (x + 0.0025) ** 2 - 0.605 * dz + 10.5 * dz**2


def refinish(obj):
    mesh = obj.data
    xyz = np.array([v.co[:] for v in mesh.vertices])
    tri = np.array([p.vertices[:] for p in mesh.polygons])
    uv = np.array([l.uv[:] for l in mesh.uv_layers.active.data]).reshape(-1, 3, 2)
    # Connected charts are stable on the immutable source, even at overlapping fringe tips.
    islands = np.arange(len(xyz))
    for _ in range(32):
        old = islands.copy()
        low = islands[tri].min(1)
        for col in tri.T:
            np.minimum.at(islands, col, low)
        islands = islands[islands]
        if np.array_equal(islands, old):
            break
    face_ids = [
        19,
        5908,
        19177,
        17565,
        21134,
        17892,
        18552,
        21283,
        20893,
        18100,
        18737,
        18777,
        17893,
        17792,
        17791,
        18920,
        18921,
        16334,
        18989,
    ]
    face = np.isin(islands, face_ids)
    if not face.any() or len(tri) != 98633:
        raise ValueError("The source UV topology changed. Recheck the face charts.")
    # Share adjacency across UV seams, but preserve the original UVs and skin groups.
    _, idx, inv = np.unique(xyz.round(6), axis=0, return_index=True, return_inverse=True)
    inv = inv.ravel()
    p = xyz[idx].copy()
    on_face = np.zeros(len(p), dtype=bool)
    np.logical_or.at(on_face, inv, face)
    edges = inv[tri[:, [0, 1, 1, 2, 2, 0]].reshape(-1, 2)]
    a, b = np.unique(np.sort(edges, axis=1), axis=0).T
    a, b = np.r_[a, b], np.r_[b, a]
    degree = np.maximum(np.bincount(a, minlength=len(p)), 1)
    x, y, z = p.T.copy()
    # Preserve braid ridges, shirt trim, pleat edges, hands, shoes and curls.
    legs = (z > 0.36) & (z < 0.58) & (abs(x) < 0.14)
    cloth = ((z > 0.92) & (z < 1.19) & (abs(x) > 0.13)) | ((z > 0.97) & (z < 1.078) & (abs(x) < 0.112))
    skirt = (z > 0.59) & (z < 0.922)
    neck = (z > 1.22) & (z < 1.297) & (abs(x) < 0.051) & (y < 0.009)
    weight = np.select([on_face, neck, legs, cloth, skirt], [0.84, 0.68, 0.72, 0.51, 0.24], 0.0)

    def avg(v):
        return np.column_stack([np.bincount(a, c[b], minlength=len(p)) / degree for c in v.T])

    rough = np.linalg.norm(avg(p) - p, axis=1)
    weight *= 1 - 0.85 * ramp(rough, 0.0018, 0.0045)
    for _ in range(5):
        for k in (0.51, -0.36):
            p += (avg(p) - p) * (k * weight[:, None])
    # Relax X/Z over the folded socket lining before projecting onto the orbital arc.
    region = on_face & (abs(x) < 0.071) & (z > 1.341) & (z < 1.398) & (y < -0.085)
    src, dst = a[region[a]], b[region[a]]
    active = np.where(region)[0]

    def folded_area():
        q = p[inv[tri]]
        mask = region[inv[tri]].all(1)
        n = np.cross(q[:, 1] - q[:, 0], q[:, 2] - q[:, 0])[:, 1]
        return round(5e5 * np.maximum(n[mask], 0).sum(), 2)

    before = folded_area()
    for _ in range(42):
        for dim in (0, 2):
            target = np.bincount(src, p[dst, dim], minlength=len(p))[active] / degree[active]
            p[active, dim] += 0.70 * (target - p[active, dim])
    print("ORBITAL projected fold area mm2", before, "->", folded_area())
    # Fill the irregular scan sockets; the eyelid & sclera share this continuous surface.
    orbit = (
        on_face
        * ramp(z, 1.334, 1.356)
        * (1 - ramp(z, 1.395, 1.420))
        * (1 - ramp(abs(x + 0.0015), 0.068, 0.081))
    )
    lip = on_face * (1 - ramp(abs(x + 0.0025), 0.016, 0.032)) * (1 - ramp(abs(z - 1.310), 0.011, 0.021))
    p[:, 1] += orbit * (orbital_y(p[:, 0], p[:, 2]) - p[:, 1])
    p[:, 1] += lip * (lip_y(p[:, 0], p[:, 2]) - p[:, 1])
    # Round the scan crease below the nose and taper the jaw without
    # propagating the projection onto the back of the neck.
    xx, yy, zz = p.T.copy()
    dx = abs(xx + 0.0025)
    cheek = np.exp(-(((dx - 0.043) / 0.021) ** 2) - ((zz - 1.338) / 0.016) ** 2)
    p[:, 1] -= 0.0019 * cheek * on_face * ramp(-yy, 0.073, 0.094) * (1 - ramp(zz, 1.349, 1.357))
    nose = (
        on_face
        * ramp(-yy, 0.11, 0.122)
        * (1 - ramp(dx, 0.003, 0.015))
        * ramp(zz, 1.320, 1.329)
        * (1 - ramp(zz, 1.337, 1.346))
    )
    depth = np.interp(
        zz,
        [1.320, 1.324, 1.329, 1.332, 1.3355, 1.338, 1.342, 1.346],
        [0.132, 0.133, 0.135, 0.138, 0.141, 0.139, 0.132, 0.129],
    )
    p[:, 1] += nose * (-depth + 48 * dx**2 - p[:, 1])
    # Relax isolated points on the upper rear cap, leaving the ahoge intact.
    cap = ramp(y, 0.048, 0.087) * ramp(z, 1.403, 1.465) * (1 - ramp(z, 1.515, 1.535))
    for _ in range(4):
        p += 0.42 * (avg(p) - p) * cap[:, None]
    # Pull the old square-ended fringe back under the sculpted locks.
    old = np.isin(islands, [21728, 23810, 24314, 25732, 25653, 27221, 24964, 23720, 23760, 26901, 23407])
    under = np.zeros(len(p), bool)
    np.logical_or.at(under, inv, old)
    trim = under * (~on_face) * (1 - ramp(z, 1.381, 1.423)) * ramp(-y, 0.119, 0.130)
    p[:, 2] += 0.018 * trim
    p[:, 1] += 0.003 * trim
    # Retire the short scanned tufts below the part. Keep the forehead intact.
    old_front = under * (~on_face) * ramp(-y, 0.125, 0.139) * (1 - ramp(z, 1.399, 1.433))
    p[:, 2] += 0.010 * old_front
    p[:, 1] += 0.006 * old_front
    # Hide the remaining original scalloped ends behind the long tapered fringe.
    corner = np.zeros(len(p), bool)
    np.logical_or.at(corner, inv, np.isin(islands, [21728, 23810, 24314, 24964, 26901, 27221]))
    bury = corner * (~on_face) * ramp(-y, 0.121, 0.134) * (1 - ramp(z, 1.401, 1.429))
    p[:, 2] += 0.013 * bury
    p[:, 1] += 0.005 * bury
    # Roll the terminal section of the original right temple tuft into the
    # side-lock. Its blunt edge otherwise interrupts the outer lash.
    temple = np.zeros(len(p), bool)
    np.logical_or.at(temple, inv, islands == 21728)
    tip = temple * (~on_face) * (1 - ramp(p[:, 2], 1.386, 1.416))
    p[:, 0] += 0.006 * tip
    p[:, 2] += 0.013 * tip
    # Pinch the silk into the setting. Use the same displacement on both
    # sides of each fabric chart so the rolled edge keeps its thickness.
    tails = np.zeros(len(p), bool)
    np.logical_or.at(tails, inv, np.isin(islands, [30989, 31154, 31531, 31541]))
    radius = np.maximum(0.006, 1.112 - z)
    phase = abs(x + 0.001) / radius
    relief = ramp(z, 1.048, 1.081) * (1 - ramp(z, 1.095, 1.105)) * tails
    p[:, 1] -= 0.00135 * relief * np.sin(phase * 14 + radius * 40)
    p[:, 0] -= 0.0011 * relief * np.sign(x + 0.001)
    # Soften the central underside of the original cap into the part.
    central = np.zeros(len(p), bool)
    np.logical_or.at(central, inv, islands == 19419)
    feather = central * (1 - ramp(z, 1.410, 1.438)) * ramp(-y, 0.138, 0.155)
    p[:, 1] += 0.008 * feather
    p[:, 2] += 0.005 * feather
    # Tuck small caps of the underlying scanned fringe behind the part.
    under_tips = np.zeros(len(p), bool)
    np.logical_or.at(under_tips, inv, np.isin(islands, [23720, 25732, 25653, 23407, 23760, 24964]))
    tuck = under_tips * (~on_face) * (1 - ramp(p[:, 2], 1.413, 1.432)) * ramp(-p[:, 1], 0.114, 0.126)
    p[:, 2] += 0.010 * tuck
    p[:, 1] += 0.006 * tuck
    moved = np.linalg.norm(p - xyz[idx], axis=1)
    print("SCULPT vertices", (moved > 0.00001).sum(), "max_mm", round(moved.max() * 1000, 3))
    mesh.vertices.foreach_set("co", p[inv].astype("f").ravel())
    mesh.update()
    # Welded area normals for the suit. Blend into ellipsoidal normals over the face.
    t = p[inv[tri]]
    cross = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0])
    normals = np.zeros_like(p)
    for col in inv[tri].T:
        np.add.at(normals, col, cross)

    def unit(v):
        return v / np.maximum(np.linalg.norm(v, axis=1, keepdims=True), 1e-10)

    normals = unit(normals)
    skin_norm = unit(np.column_stack(((x + 0.002) / 0.132, -np.ones_like(x), (z - 1.37) / 0.148)))
    fac = (on_face * ramp(z, 1.267, 1.302) * (1 - ramp(abs(x), 0.068, 0.085)) * (1 - ramp(y, -0.085, -0.04)))[
        :, None
    ]
    normals = unit(normals * (1 - fac) + skin_norm * fac)
    mesh.normals_split_custom_set_from_vertices(normals[inv].tolist())
    flags = face[tri[:, 0]]
    # The lowest two central-fringe charts share a sliver of forehead at the
    # orbital surface. Classify by depth before painting, including the UV gutter.
    cx, cy, cz = t.mean(1).T
    bridge = np.isin(islands[tri[:, 0]], [23810, 24314])
    flags |= bridge & (cz < 1.385) & (cy > -0.136) & (abs(cx) < 0.019)
    # Store UV triangles and their 3D coordinates for seam-independent texel painting.
    out = ROOT / "qa" / "_tmp"
    out.mkdir(parents=True, exist_ok=True)
    np.savez(
        out / "surface.npz", points=t.astype("f"), uv=uv.astype("f"), face=flags, charts=islands[tri[:, 0]]
    )
    centers = t.mean(1)
    cx, cy, cz = centers.T
    side = np.isin(islands[tri[:, 0]], [16331, 14899, 18100, 18989, 16334])
    inner = (
        (flags | side) & (cz > 1.321) & (abs(cx) < 0.079) & (cy < -0.070) & ((abs(cx) > 0.013) | (cz > 1.348))
    )
    inner |= flags & (abs(cx + 0.0025) < 0.038) & (cz > 1.292) & (cz < 1.327) & (cy < -0.110)
    return flags, inner
