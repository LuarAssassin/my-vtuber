"""
v2 High-Resolution TYPE-MOON Anime UV Textures for 3D VTuber:
- eye_iris_l/r.png: Crisp UPPER-LEFT main catchlight + lower-right accent sparkle + luminous lower crescent (matches master_ivory.jpg!)
- face_skin.png: Porcelain skin + rosy below-eye cheek blush + subtle anime nose shadow dot + delicate peach lip tint
- hair_cerulean.png: Clean painterly misty-cerulean gradient with ultra-soft subtle strand brushwork (NO harsh metallic stripes or per-lock zigzags!)
- sailor_collar.png / blouse_ivory.png / blouse_navy.png / cuff_navy.png: Crisp deep midnight navy & warm ivory tailoring
"""
import math
from pathlib import Path
import numpy as np
from PIL import Image

ROOT = Path(r"D:\my-vtuber")
TEX_DIR = ROOT / "vtuber-3d" / "textures"
TEX_DIR.mkdir(parents=True, exist_ok=True)


def smoothstep(x: np.ndarray, e0: float, e1: float) -> np.ndarray:
    t = np.clip((x - e0) / (e1 - e0 + 1e-6), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def make_eye_iris_texture(size: int = 1024):
    """
    TYPE-MOON Obsidian Iris (PIL y=0 TOP -> v=-1 TOP, v=+1 BOTTOM):
    - Deep pure-black upper iris hood & crisp limbal ring
    - Luminous cool slate-silver lower crescent
    - Large crisp white catchlight at UPPER-LEFT (u=-0.36, v=-0.34)!
    - Tiny pinpoint sparkle at LOWER-RIGHT (u=+0.42, v=+0.36)!
    """
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32)
    u = (xx / (size - 1)) * 2.0 - 1.0  # -1 left .. +1 right
    v = (yy / (size - 1)) * 2.0 - 1.0  # -1 TOP  .. +1 BOTTOM
    r = np.sqrt(u * u + v * v)
    theta = np.arctan2(v, u)

    top_dark = np.array([18.0, 20.0, 26.0], dtype=np.float32)
    mid_obsidian = np.array([38.0, 42.0, 50.0], dtype=np.float32)
    lower_glow = np.array([138.0, 148.0, 164.0], dtype=np.float32)

    # Luminous lower crescent (v > 0.05)
    r_cres = np.sqrt((u / 0.70) ** 2 + ((v - 0.42) / 0.40) ** 2)
    cres_w = (1.0 - smoothstep(r_cres, 0.30, 0.98)) * (1.0 - smoothstep(r, 0.74, 0.88)) * smoothstep(v, -0.02, 0.25)

    # Subtle radial iris depth fibers
    fibers = 0.5 + 0.5 * np.sin(theta * 32.0 + np.sin(theta * 5.0) * 1.1)
    fiber_mod = 1.0 + (fibers - 0.5) * 0.12 * smoothstep(r, 0.28, 0.65) * (1.0 - smoothstep(r, 0.72, 0.88))

    # Upper lash cast shadow darkening top 35% of iris
    top_shade = smoothstep(v, -0.55, 0.15)
    base = top_dark * (1.0 - top_shade[..., None]) + mid_obsidian * top_shade[..., None]
    rgb = base * fiber_mod[..., None]
    rgb = rgb * (1.0 - cres_w[..., None] * 0.88) + lower_glow * (cres_w[..., None] * 0.88)

    # Deep vertically-oval pure obsidian pupil
    r_pupil = np.sqrt((u / 0.27) ** 2 + ((v - 0.03) / 0.35) ** 2)
    pupil_m = 1.0 - smoothstep(r_pupil, 0.82, 1.05)
    rgb = rgb * (1.0 - pupil_m[..., None]) + np.array([11.0, 12.0, 16.0], dtype=np.float32) * pupil_m[..., None]

    # Crisp dark limbal outer ring
    limbal = smoothstep(r, 0.78, 0.88)
    rgb = rgb * (1.0 - limbal[..., None] * 0.88) + np.array([14.0, 15.0, 20.0], dtype=np.float32) * (limbal[..., None] * 0.88)

    for side in ("l", "r"):
        col = rgb.copy()
        # Main large luminous white catchlight at UPPER-LEFT (v = -0.34 -> TOP!)
        c1 = np.sqrt(((u + 0.38) / 0.21) ** 2 + ((v + 0.34) / 0.19) ** 2)
        h1 = 1.0 - smoothstep(c1, 0.74, 1.02)
        # Crisp smaller accent sparkle at LOWER-RIGHT (v = +0.36 -> BOTTOM!)
        c2 = np.sqrt(((u - 0.42) / 0.12) ** 2 + ((v - 0.36) / 0.12) ** 2)
        h2 = 1.0 - smoothstep(c2, 0.68, 1.00)
        # Subtle delicate upper-right rim glint
        c3 = np.sqrt(((u - 0.32) / 0.11) ** 2 + ((v + 0.42) / 0.08) ** 2)
        h3 = (1.0 - smoothstep(c3, 0.55, 1.0)) * 0.45

        hl = np.clip(np.maximum.reduce([h1, h2, h3]), 0.0, 1.0)
        col = col * (1.0 - hl[..., None]) + 255.0 * hl[..., None]

        alpha = (1.0 - smoothstep(r, 0.93, 0.98)) * 255.0
        rgba = np.dstack([np.clip(col, 0, 255), np.clip(alpha, 0, 255)]).astype(np.uint8)
        Image.fromarray(rgba, mode="RGBA").save(TEX_DIR / f"eye_iris_{side}.png")
    print("Saved v2 eye_iris_l.png & eye_iris_r.png (upper-left catchlights!)")


def make_face_skin_texture(size: int = 1024):
    """
    Porcelain TYPE-MOON anime face texture (cylindrical projection: u=0.5 front, v=0 crown, v=1 chin):
    - Warm luminous porcelain base (#FDECE1)
    - Soft rosy sakura cheek blush positioned right below the eyes (v=0.61)
    - Subtle warm anime nose-tip/bridge shadow accent at (u=0.502, v=0.635)
    - Delicate peach lower-lip tint (u=0.5, v=0.775)
    """
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32)
    u = xx / (size - 1)
    v = yy / (size - 1)  # 0 = crown, 1 = chin

    rgb = np.zeros((size, size, 3), dtype=np.float32)
    rgb[:, :, 0] = 253.0
    rgb[:, :, 1] = 236.0
    rgb[:, :, 2] = 224.0

    # Soft rosy cheek blush directly under the eyes (aligned to Z_CHIN=1.344, Z_TOP=1.568, ecz=1.428 -> v=0.69)
    for cx in (0.418, 0.582):
        d = np.sqrt(((u - cx) / 0.056) ** 2 + ((v - 0.688) / 0.038) ** 2)
        b = (1.0 - smoothstep(d, 0.0, 1.0)) ** 1.35 * 0.40
        blush_col = np.array([252.0, 156.0, 160.0], dtype=np.float32)
        rgb = rgb * (1.0 - b[..., None]) + blush_col * b[..., None]

    # Delicate anime nose shadow tick right at z=1.400 (v=0.750)
    d_nose = np.sqrt(((u - 0.5025) / 0.0038) ** 2 + ((v - 0.750) / 0.012) ** 2)
    nose_w = (1.0 - smoothstep(d_nose, 0.15, 1.0)) * 0.46
    rgb = rgb * (1.0 - nose_w[..., None]) + np.array([186.0, 138.0, 130.0], dtype=np.float32) * nose_w[..., None]

    # Subtle lower-lip peach tint right below mz=1.377 (v=0.858)
    d_lip = np.sqrt(((u - 0.5) / 0.024) ** 2 + ((v - 0.862) / 0.010) ** 2)
    lip_w = (1.0 - smoothstep(d_lip, 0.0, 1.0)) * 0.30
    rgb = rgb * (1.0 - lip_w[..., None]) + np.array([242.0, 174.0, 168.0], dtype=np.float32) * lip_w[..., None]

    # Soft warm forehead hairline shadow
    fore_sh = (1.0 - smoothstep(v, 0.25, 0.44)) * 0.06
    rgb[:, :, 0] *= (1.0 - fore_sh * 0.5)
    rgb[:, :, 1] *= (1.0 - fore_sh * 0.75)
    rgb[:, :, 2] *= (1.0 - fore_sh * 0.45)

    Image.fromarray(np.clip(rgb, 0, 255).astype(np.uint8), mode="RGB").save(TEX_DIR / "face_skin.png")
    print("Saved v2 face_skin.png")


def make_hair_texture(size: int = 1024):
    """
    Clean painterly TYPE-MOON misty cerulean anime hair texture:
    - Smooth soft cerulean gradient from deep root -> luminous mist-blue mid -> slightly deeper tip
    - Very subtle painterly brush variation (NO harsh metallic stripes or baked per-lock zigzags!)
    (Unified angel-ring halo is driven in 3D head-local Z space inside the shader!)
    """
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32)
    u = xx / (size - 1)  # across lock width
    v = yy / (size - 1)  # 0 = root, 1 = tip

    c_root = np.array([112.0, 140.0, 174.0], dtype=np.float32)
    c_mid = np.array([138.0, 168.0, 202.0], dtype=np.float32)
    c_tip = np.array([102.0, 130.0, 166.0], dtype=np.float32)

    t1 = smoothstep(v, 0.0, 0.35)
    t2 = smoothstep(v, 0.60, 1.0)
    rgb = c_root * (1.0 - t1[..., None]) + c_mid * t1[..., None]
    rgb = rgb * (1.0 - t2[..., None]) + c_tip * t2[..., None]

    # Gentle, subtle low-contrast painterly strand brushwork (ZERO wet-plastic tinsel!)
    s1 = np.sin(u * math.pi * 4.0) * 0.5 + np.sin(u * math.pi * 10.0 + 0.8) * 0.35 + np.sin(u * math.pi * 22.0 + 1.9) * 0.15
    rgb += s1[..., None] * np.array([6.0, 7.0, 8.5], dtype=np.float32)

    # Soft dark edge crease along u=0 and u=1 for delicate anime lock separation
    edge = smoothstep(np.abs(u - 0.5), 0.40, 0.50)
    rgb = rgb * (1.0 - edge[..., None] * 0.28) + np.array([56.0, 74.0, 106.0], dtype=np.float32) * (edge[..., None] * 0.28)

    Image.fromarray(np.clip(rgb, 0, 255).astype(np.uint8), mode="RGB").save(TEX_DIR / "hair_cerulean.png")
    print("Saved v2 painterly hair_cerulean.png")


def make_sailor_textures(size: int = 1024):
    """Deep midnight navy sailor collar + crisp double white stripes, tailored ivory & navy blouses, cuffs."""
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32)
    u = xx / (size - 1)
    v = yy / (size - 1)  # 0 = inner neckline, 1 = outer border

    # 1) Sailor Collar: deep midnight navy + crisp uniform double white stripes near outer edge (v=0.80..0.92)!
    collar = np.zeros((size, size, 3), dtype=np.float32)
    collar[:, :, 0] = 30.0
    collar[:, :, 1] = 38.0
    collar[:, :, 2] = 62.0
    collar += (1.0 - v[..., None]) * np.array([8.0, 10.0, 15.0], dtype=np.float32)
    stripe1 = 1.0 - smoothstep(np.abs(v - 0.81), 0.015, 0.022)
    stripe2 = 1.0 - smoothstep(np.abs(v - 0.90), 0.015, 0.022)
    stripes = np.clip(stripe1 + stripe2, 0.0, 1.0)
    white_trim = np.array([244.0, 246.0, 250.0], dtype=np.float32)
    collar = collar * (1.0 - stripes[..., None]) + white_trim * stripes[..., None]
    Image.fromarray(np.clip(collar, 0, 255).astype(np.uint8), mode="RGB").save(TEX_DIR / "sailor_collar.png")

    # 2) Ivory Blouse (warm luminous cream-ivory + delicate vertical pintucks)
    ivory = np.zeros((size, size, 3), dtype=np.float32)
    ivory[:, :, 0] = 252.0
    ivory[:, :, 1] = 247.0
    ivory[:, :, 2] = 236.0
    for px in (0.37, 0.40, 0.60, 0.63):
        g = np.exp(-((u - px) / 0.004) ** 2) * 0.10
        ivory[:, :, 0] *= (1.0 - g)
        ivory[:, :, 1] *= (1.0 - g * 1.04)
        ivory[:, :, 2] *= (1.0 - g * 0.96)
    Image.fromarray(np.clip(ivory, 0, 255).astype(np.uint8), mode="RGB").save(TEX_DIR / "blouse_ivory.png")

    # 3) Winter Navy Tunic Blouse
    navy = np.zeros((size, size, 3), dtype=np.float32)
    navy[:, :, 0] = 34.0
    navy[:, :, 1] = 42.0
    navy[:, :, 2] = 66.0
    for px in (0.37, 0.40, 0.60, 0.63):
        g = np.exp(-((u - px) / 0.004) ** 2) * 0.16
        navy *= (1.0 - g[..., None])
    Image.fromarray(np.clip(navy, 0, 255).astype(np.uint8), mode="RGB").save(TEX_DIR / "blouse_navy.png")

    # 4) Cuffs with crisp double white stripes
    cuff = np.zeros((size, size, 3), dtype=np.float32)
    cuff[:, :, 0] = 30.0
    cuff[:, :, 1] = 38.0
    cuff[:, :, 2] = 62.0
    cs1 = 1.0 - smoothstep(np.abs(v - 0.34), 0.036, 0.048)
    cs2 = 1.0 - smoothstep(np.abs(v - 0.58), 0.036, 0.048)
    cs = np.clip(cs1 + cs2, 0.0, 1.0)
    cuff = cuff * (1.0 - cs[..., None]) + white_trim * cs[..., None]
    Image.fromarray(np.clip(cuff, 0, 255).astype(np.uint8), mode="RGB").save(TEX_DIR / "cuff_navy.png")

    print("Saved v2 sailor textures")


if __name__ == "__main__":
    make_eye_iris_texture()
    make_face_skin_texture()
    make_hair_texture()
    make_sailor_textures()
    print("ALL_V2_3D_TEXTURES_DONE")
