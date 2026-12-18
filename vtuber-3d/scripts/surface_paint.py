"""Generate UV-space paint from triangle barycentrics, plus the facial mesh textures."""

from pathlib import Path
import numpy as np
import cv2
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]


def soft(x, a, b):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def project(size):
    src = np.load(ROOT / "qa" / "_tmp" / "surface.npz")
    tri = src["points"]
    uv = src["uv"] * size - 0.5
    uv[:, :, 1] = size - 1 - uv[:, :, 1]
    pos = np.zeros((size, size, 3), np.float32)
    ids = np.full((size, size), -1, np.int32)
    picks = np.where(tri[:, :, 2].max(1) > 0.945)[0]
    for block in np.array_split(picks, 50):
        points = uv[block]
        mn = points.min(1).astype(int).clip(0, size - 1)
        dx, dy = (np.ceil(points.max(1)).astype(int).clip(0, size - 1) - mn + 1).T
        counts = dx * dy
        i = np.repeat(np.arange(len(block)), counts)
        j = np.arange(len(i)) - np.repeat(counts.cumsum() - counts, counts)
        x, y = mn[i].T
        x = x + j % dx[i]
        y = y + j // dx[i]
        a, b, c = points.transpose(1, 0, 2)
        bx, by = (b - a).T
        cx, cy = (c - a).T
        det = bx * cy - by * cx
        det[abs(det) < 1e-8] = 1e-8
        tx, ty = x - a[i, 0], y - a[i, 1]
        v = (tx * cy[i] - ty * cx[i]) / det[i]
        w = (ty * bx[i] - tx * by[i]) / det[i]
        keep = (v >= 0) & (w >= 0) & (v + w <= 1)
        t = block[i[keep]]
        v, w = v[keep, None], w[keep, None]
        pos[y[keep], x[keep]] = tri[t, 0] * (1 - v - w) + tri[t, 1] * v + tri[t, 2] * w
        ids[y[keep], x[keep]] = t
    # Fill texture gutters from the nearest triangle, never across another chart.
    dist, idx = cv2.distanceTransformWithLabels(
        (ids < 0).astype("uint8"), cv2.DIST_L2, 5, labelType=cv2.DIST_LABEL_PIXEL
    )
    k = idx - 1
    xyz = pos[ids >= 0][k]
    t = ids[ids >= 0][k]
    valid = dist < 4
    return xyz.transpose(2, 0, 1), src["face"][t] & valid, src["charts"][t] * valid


def paint_surface(arr):
    (x, y, z), face, charts = project(len(arr))
    # Several ear-side charts contain both skin and hair; use the curved parting,
    # not the average colour of that chart, on these seam-crossing triangles.
    mixed = np.isin(charts, [16331, 14899, 18100, 18989, 7554, 1100, 16334])
    parting = 0.077 - 0.008 * soft(1.365 - z, 0, 0.03)
    cheek = mixed & (abs(x) < parting) & (z < 1.384) & (z > 1.320) & (y < -0.08)
    face = (face | cheek) & ~(mixed & (abs(x) >= parting) & (z < 1.384))
    face |= np.isin(charts, [24314, 23810]) & (z < 1.382) & (y > -0.135) & (abs(x) < 0.017)
    # Wrap the skin around each temple underneath the modeled locks. The old
    # horizontal texture cut was visible through the strands during a wink.
    temple = np.isin(charts, [16331, 14899]) & (z >= 1.384) & (y < -0.083)
    limit = 0.077 - 0.010 * soft(z, 1.384, 1.415)
    face |= temple & (abs(x) < limit)
    selected = face & (z > 1.267) & (abs(x) < 0.080) & (y < -0.062)
    X, Z = x[selected] + 0.002, z[selected]
    blush = np.exp(-(((abs(X) - 0.053) / 0.022) ** 2) - ((Z - 1.348) / 0.011) ** 2)
    blush *= 1 - soft(Z, 1.349, 1.360)
    fringe = soft(Z, 1.384, 1.416)
    jaw = soft(abs(X), 0.05, 0.078) + soft(1.286 - Z, 0, 0.017)
    tone = np.broadcast_to(np.float32([255, 237, 226]), (len(X), 3)).copy()
    tone -= blush[:, None] * [0, 15, 11] + fringe[:, None] * [11, 25, 25] + jaw[:, None] * [8, 20, 18]
    nose = np.exp(-(((X + 0.0006) / 0.00105) ** 2) - ((Z - 1.335) / 0.0032) ** 2)
    nose = np.minimum(nose, 0.72)
    tone -= nose[:, None] * [69, 99, 87]
    # Keep the existing warm shadow below the chin instead of painting across the neck.
    blend = soft(Z, 1.268, 1.285) * soft(-y[selected], 0.066, 0.095)
    arr[selected] += blend[:, None] * (tone - arr[selected])
    r, g, b = arr.transpose(2, 0, 1)
    bang = np.isin(
        charts,
        [
            1100,
            7554,
            23810,
            21728,
            23760,
            24314,
            24964,
            26901,
            25732,
            23407,
            25653,
            27221,
            23720,
            16331,
            14899,
        ],
    )
    tips = (bang | mixed) & ~face & (z > 1.322) & (z < 1.445) & (y < -0.087)
    bx, bz = x[tips], z[tips]
    sh = 9 * np.sin(bx * 415 + bz * 45) + 4 * np.sin(bx * 812 + bz * 55)
    value = sh + np.clip((bz - 1.365) * 480, -9, 24)
    paint = np.float32([77, 104, 144]) + value[:, None]
    a = (1 - soft(b[tips] - r[tips], 30, 64)) * soft(bz, 1.322, 1.336)
    arr[tips] += a[:, None] * (paint - arr[tips])
    # Restore a clean sweep of double piping across the front collar UV seams.
    collar = (
        (abs(x + 0.002) < 0.130)
        & (abs(x + 0.002) > 0.012)
        & (z > 1.133)
        & (z < 1.245)
        & (y < -0.048)
        & (charts > 0)
    )
    d = abs(x[collar] + 0.002) * 1000
    slope = np.interp(
        d,
        [12, 20, 32, 48, 60, 72, 84, 96, 108, 120, 130],
        [1145, 1149.6, 1154.2, 1161.4, 1167.3, 1173.3, 1180.3, 1189, 1200, 1213, 1226],
    )
    slope += (x[collar] > 0) * np.interp(d, [12, 60, 110], [0.8, 2.5, 4])
    offset = z[collar] * 1000 - slope
    separation = np.interp(d, [12, 36, 72, 105, 130], [8.4, 10.5, 12.7, 15.3, 17.4])
    width = np.interp(d, [12, 60, 92, 130], [1.65, 1.92, 2.25, 3.2])
    distance = np.minimum(abs(offset), abs(offset - separation))
    fade = soft(d, 12, 21) * (1 - soft(d, 98, 114)) * (1 - soft(distance, width + 1.7, width + 3.5))
    trim = np.float32([49, 56, 81]) + (1 - soft(distance, width - 0.65, width + 0.62))[:, None] * [
        181,
        176,
        158,
    ]
    arr[collar] += fade[:, None] * (trim - arr[collar])
    hair = (charts > 0) & (z > 1.398) & (b - r > 29) & (b > 111) & ~face
    X, Y, Z = x[hair], y[hair], z[hair]
    phi = np.arctan2(X, -Y - 0.026)
    strand = np.sin(46 * phi + Z * 24) + 0.5 * np.sin(93 * phi - Z * 15)
    band = Z - 1.454 - 0.009 * np.sin(phi * 2 + 0.5) - 0.003 * strand
    sheen = (1 - soft(abs(band), 0.002, 0.011)) * (0.2 + 0.8 * soft(strand, -0.9, 0.45))
    arr[hair] = arr[hair] * [0.96, 0.99, 1.025] + sheen[:, None] * [20, 22, 20]
    # A single elevation-based sheen runs across the crown, braid and locks.
    hair = (charts > 0) & (z > 1.390) & (b - r > 24) & (b > 91) & ~face
    X, Y, Z = x[hair], y[hair], z[hair]
    phi = np.arctan2(X, -Y - 0.025)
    streak = np.sin(phi * 55 + Z * 23) + 0.36 * np.sin(phi * 109)
    value = np.interp(Z, [1.39, 1.43, 1.46, 1.51, 1.55], [0, 16, 21, 13, 7])
    value += 5 * streak + (1 - soft(abs(Z - 1.455 - 0.002 * streak), 0.002, 0.011)) * (25 + 11 * streak)
    cap = np.float32([91, 122, 159]) + value[:, None]
    mix = 0.32 + 0.48 * soft(-Y, 0.085, 0.145)
    arr[hair] += mix[:, None] * (cap - arr[hair])
    neck = (
        np.isin(charts, [19, 20, 373, 349])
        & (z > 1.222)
        & (z < 1.292)
        & (abs(x + 0.002) < 0.051)
        & (y > -0.086)
    )
    X, Y, Z = x[neck] + 0.002, y[neck], z[neck]
    limit = np.interp(Z, [1.222, 1.240, 1.267, 1.292], [0.036, 0.040, 0.042, 0.044])
    curve = soft(abs(X), limit - 0.0008, limit + 0.001)
    skin = np.float32([254, 224, 211]) - soft(Z, 1.222, 1.27)[:, None] * [24, 45, 44]
    skin -= soft(abs(X), 0.019, 0.042)[:, None] * [8, 15, 13]
    cloth = np.float32([39, 45, 68])
    blend = soft(Z, 1.222, 1.234) * (1 - soft(Z, 1.274, 1.292))
    arr[neck] += blend[:, None] * (skin * (1 - curve[:, None]) + cloth * curve[:, None] - arr[neck])
    # Continue the neck gradient all the way into the sailor V.
    hollow = (
        np.isin(charts, [19, 20, 373, 349])
        & (z > 1.196)
        & (z < 1.241)
        & (y < -0.032)
        & (y > -0.115)
        & (abs(x + 0.002) < 0.046)
    )
    X, Z = abs(x[hollow] + 0.002), z[hollow]
    seam = np.interp(Z, [1.196, 1.211, 1.223, 1.241], [0.027, 0.033, 0.036, 0.040])
    c = soft(X, seam - 0.0012, seam + 0.0012)
    col = np.float32([254, 229, 217]) - soft(Z, 1.215, 1.27)[:, None] * [23, 48, 45]
    col -= soft(X, 0.019, 0.042)[:, None] * [8, 15, 13]
    w = soft(Z, 1.196, 1.218) * (1 - soft(Z, 1.232, 1.241))
    arr[hollow] += w[:, None] * (col * (1 - c[:, None]) + cloth * c[:, None] - arr[hollow])
    # Behind the rolled collar the same UV island folds back on itself.
    # A depth cutoff separates the neck from the forward-facing fabric.
    throat = (
        np.isin(charts, [19, 20, 373, 349])
        & (z > 1.214)
        & (z < 1.280)
        & (abs(x + 0.002) < 0.046)
        & (y > -0.080)
    )
    X, Y, Z = abs(x[throat] + 0.002), y[throat], z[throat]
    cutoff = np.interp(
        Z, [1.214, 1.226, 1.236, 1.245, 1.255, 1.269], [-0.079, -0.069, -0.055, -0.044, -0.034, -0.017]
    )
    w = (
        soft(Y, cutoff - 0.004, cutoff + 0.001)
        * (1 - soft(X, 0.044, 0.046))
        * soft(Z, 1.214, 1.224)
        * (1 - soft(Z, 1.266, 1.28))
    )
    skin = np.float32([254, 227, 215]) - soft(Z, 1.214, 1.27)[:, None] * [22, 47, 46]
    skin -= soft(X, 0.019, 0.042)[:, None] * [8, 15, 13]
    arr[throat] += w[:, None] * (skin - arr[throat])
    clavicle = (charts > 0) & (abs(x + 0.002) < 0.034) & (z > 1.206) & (z < 1.226) & (y < -0.062) & (r > b)
    X, Z = abs(x[clavicle] + 0.002), z[clavicle]
    arc = 1.211 + 0.010 * (1 - np.exp(-np.maximum(X - 0.009, 0) / 0.011))
    line = np.exp(-(((Z - arc) / 0.0014) ** 2)) * soft(X, 0.007, 0.013) * (1 - soft(X, 0.026, 0.034))
    arr[clavicle] -= line[:, None] * [23, 39, 36]
    piping = np.zeros_like(face)
    piping[collar] = (distance < width + 1.2) & (d < 119)
    return x, y, z, charts, piping


def face_maps():
    v, u = np.mgrid[0:768, 0:384].astype("f")
    x = u / 383 * 2 - 1
    z = 1505 - v / 767 * 180
    level = np.interp(z, [1325, 1360, 1395, 1445, 1460, 1505], [-19, -10, 0, 22, 24, 10])
    level += 8 * np.cos(3 * x + 0.35) + 2 * np.sin(13 * x + z * 0.06) - 15 * soft(abs(x), 0.77, 0.98)
    level -= 56 * soft(abs(x), 0.948, 0.998) * (1 - soft(z, 1418, 1468))
    level += (1 - soft(z, 1375, 1430)) * 3
    level -= 9 * soft(abs(x), 0.90, 0.99) * (1 - soft(z, 1445, 1477))
    glint = 1 - soft(abs(z - 1455 - 2.4 * np.sin(9 * x) - 1.3 * np.cos(24 * x)), 2.25, 6.75)
    glint += 0.33 * (1 - soft(abs(z - 1451 + 3 * np.sin(6 * x)), 1.1, 3.8)) * soft(np.cos(19 * x), 0, 0.6)
    level += glint * (20 + 30 * soft(np.cos(10 * x), -0.6, 0.35)) * (1 - soft(abs(x), 0.65, 0.94))
    color = np.float32([91, 122, 159]) + level[..., None]
    Image.fromarray(color.clip(0, 255).astype("uint8")).save(ROOT / "textures/tripo_locks.png")
    # Orthographic coordinates on the fixed corneal cap, in mm.
    v, u = np.mgrid[0:512, 0:1024].astype("f")
    x = ((u + 0.5) / 1024 - 0.5) * 54
    z = (0.5 - (v + 0.5) / 512) * 30

    def paint(rgb, col, mask):
        return rgb + (np.asarray(col, dtype="f") - rgb) * mask[..., None]

    rgb = np.full((*u.shape, 3), [255, 252, 251], dtype="f")
    shade = np.maximum(soft(z + abs(x) * 0.20, 2, 10), 0.42 * soft(abs(x), 16, 24))
    rgb = paint(rgb, [173, 165, 183], shade)
    radius = np.hypot(x, z - 0.25) / 13.6
    iris = np.zeros_like(rgb) + [18, 17, 23]
    iris += soft(-z, -1, 12)[..., None] * [67, 74, 77]
    ring = np.exp(-(((radius - 0.77) / 0.105) ** 2)) * soft(-z, 2, 10)
    grain = np.sin(17 * np.arctan2(z, x) + radius * 6)
    iris += (ring * (1 + 0.11 * grain))[..., None] * [48, 50, 52]
    iris = paint(iris, [19, 16, 22], soft(radius, 0.84, 0.99))
    pupil = np.hypot(x / 4.3, (z - 0.3) / 5.7)
    iris = paint(iris, [7, 7, 11], 1 - soft(pupil, 0.79, 1.07))
    rgb = paint(rgb, iris, 1 - soft(radius, 0.982, 1.012))
    for cx, cz, r, w in [(-10.4, 0.35, 1.47, 0.97), (-9.25, 0.84, 0.87, 0.89), (8.2, -6.1, 0.72, 0.53)]:
        d = np.hypot(x - cx + 0.22 * (z - cz), 1.17 * (z - cz))
        rgb = paint(rgb, [255, 255, 252], w * (1 - soft(d, r - 0.17, r + 0.21)))
    Image.fromarray(rgb.clip(0, 255).astype("uint8")).save(ROOT / "textures/tripo_iris.png")
