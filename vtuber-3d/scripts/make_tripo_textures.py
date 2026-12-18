"""Bake the two 2K outfit atlases and the expression surface maps."""

from surface_paint import paint_surface, face_maps
import json
from pathlib import Path
import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

ROOT = Path(r"D:\my-vtuber\vtuber-3d")
RAW_ALBEDO = ROOT / "tripo" / "albedo_ivory_raw.png"
SEMANTIC_JSON = ROOT / "tripo" / "semantic_uv_masks.json"
TEX_DIR = ROOT / "textures"
TEX_DIR.mkdir(parents=True, exist_ok=True)


def smoothstep(x: np.ndarray, e0: float, e1: float) -> np.ndarray:
    t = np.clip((x - e0) / (e1 - e0 + 1e-6), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def rasterize_tris(tris, size: int, dilate_px: int = 3, blur_px: float = 1.5) -> np.ndarray:
    im = Image.new("L", (size, size), 0)
    draw = ImageDraw.Draw(im)
    for tri in tris:
        pts = [(u * (size - 1), (1.0 - v) * (size - 1)) for u, v in tri]
        draw.polygon(pts, fill=255)
    if dilate_px >= 3:
        im = im.filter(ImageFilter.MaxFilter(dilate_px))
    if blur_px > 0:
        im = im.filter(ImageFilter.GaussianBlur(blur_px))
    return np.array(im, dtype=np.float32) / 255.0


def make_expression_patches(skin_rgb: np.ndarray, size: int = 512):
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32)
    u = (xx / (size - 1)) * 2.0 - 1.0
    v = (yy / (size - 1)) * 2.0 - 1.0

    # Superellipse coverage (`p=3.2`) keeps upper-left & upper-right corners 100% opaque -> ZERO upper-eyelash / crease bleed-through!
    r_super = (np.abs(u / 0.96) ** 3.2 + np.abs(v / 0.94) ** 3.2) ** (1.0 / 3.2)
    r_ell = np.sqrt((u / 0.96) ** 2 + (v / 0.94) ** 2)

    blush_tint = np.array([251.0, 212.0, 210.0], dtype=np.float32)

    # 1) Full-coverage seamless porcelain eyelid patch: 100% opaque across full eye+lower-rim+upper-lash+crease core, velvety feather 0.85..0.99!
    rgb_eye = np.broadcast_to(skin_rgb, (size, size, 3)).copy()
    blush_w = smoothstep(v, 0.58, 0.98) * 0.05
    rgb_eye = rgb_eye * (1.0 - blush_w[..., None]) + blush_tint * blush_w[..., None]
    alpha_eye = (1.0 - smoothstep(r_super, 0.85, 0.99)) * 255.0
    rgba_eye = np.dstack([np.clip(rgb_eye, 0, 255), np.clip(alpha_eye, 0, 255)]).astype(np.uint8)
    Image.fromarray(rgba_eye, mode="RGBA").save(TEX_DIR / "tripo_eyelid_patch.png")

    # 2) Mouth cover patch matched to exact spotless porcelain skin!
    rgb_m = np.broadcast_to(skin_rgb, (size, size, 3)).copy()
    alpha_m = (1.0 - smoothstep(r_ell, 0.74, 0.99)) * 255.0
    rgba_m = np.dstack([np.clip(rgb_m, 0, 255), np.clip(alpha_m, 0, 255)]).astype(np.uint8)
    Image.fromarray(rgba_m, mode="RGBA").save(TEX_DIR / "tripo_mouth_patch.png")
    print(f"SAVED_EXPRESSION_PATCHES matched to skin_rgb={tuple(round(float(x),1) for x in skin_rgb)}")


def process_textures(size: int = 2048):
    im = Image.open(RAW_ALBEDO).convert("RGB").resize((size, size), Image.Resampling.LANCZOS)
    arr = np.array(im, dtype=np.float32)

    masks = json.loads(SEMANTIC_JSON.read_text(encoding="utf-8")) if SEMANTIC_JSON.exists() else {}

    # -------------------------------------------------------------------------
    skin_median = np.float32([255, 237, 226])
    x, y, z, charts, piping = paint_surface(arr)
    face_maps()

    # 3) FULL 360-DEGREE LEG SEAM & IVORY SLEEVE/SHOULDER SEAM CLEANUP
    # -------------------------------------------------------------------------
    if masks.get("legs_skin"):
        leg_m = rasterize_tris(masks["legs_skin"], size, dilate_px=5, blur_px=1.8)
        r, g, b = arr[:, :, 0], arr[:, :, 1], arr[:, :, 2]
        lum = 0.299 * r + 0.587 * g + 0.114 * b
        # Exclude ONLY dark navy socks/skirt (`b > r + 4 & lum < 105`) so harsh dark reddish-brown side thigh seams ARE lifted!
        is_not_sock = 1.0 - smoothstep(b - r, 2.0, 10.0) * (1.0 - smoothstep(lum, 85.0, 125.0))
        leg_skin_px = smoothstep(lum, 78.0, 118.0) * is_not_sock * leg_m
        valid_leg = arr[(leg_skin_px > 0.75) & (lum > 185.0)]
        leg_target = np.array([247.0, 227.0, 218.0], dtype=np.float32)
        if len(valid_leg) > 200:
            leg_target = np.percentile(valid_leg, 75, axis=0).astype(np.float32) * 0.45 + leg_target * 0.55

        bgr_u8 = cv2.cvtColor(np.clip(arr, 0, 255).astype(np.uint8), cv2.COLOR_RGB2BGR)
        leg_sm = cv2.cvtColor(
            cv2.bilateralFilter(bgr_u8, d=35, sigmaColor=65, sigmaSpace=45), cv2.COLOR_BGR2RGB
        ).astype(np.float32)
        # Equalize dark reddish-brown 90-deg side-profile stripes smoothly toward luminous anime leg porcelain!
        leg_clean = leg_sm * 0.35 + leg_target[None, None, :] * 0.65
        arr = arr * (1.0 - leg_skin_px[..., None] * 0.88) + leg_clean * (leg_skin_px[..., None] * 0.88)

    if masks.get("ivory_sleeves_shoulders"):
        slv_m = rasterize_tris(masks["ivory_sleeves_shoulders"], size, dilate_px=5, blur_px=1.5)
        r, g, b = arr[:, :, 0], arr[:, :, 1], arr[:, :, 2]
        lum = 0.299 * r + 0.587 * g + 0.114 * b
        is_nav_or_hair = ((b > r + 12.0) & (lum < 115.0)) | ((b > r + 18.0) & (b > 115.0))
        med_slv = cv2.medianBlur(np.clip(arr, 0, 255).astype(np.uint8), 25).astype(np.float32)
        med_slv_lum = 0.299 * med_slv[:, :, 0] + 0.587 * med_slv[:, :, 1] + 0.114 * med_slv[:, :, 2]
        # Erase vertical dark side-profile sleeve line & scratchy black shoulder ink marks!
        is_seam_or_ink = (
            (slv_m > 0.5) & (~is_nav_or_hair) & (med_slv_lum > 170.0) & (lum < med_slv_lum - 13.0)
        )
        if np.any(is_seam_or_ink):
            seam_dil = cv2.dilate(
                is_seam_or_ink.astype(np.uint8), np.ones((7, 7), np.uint8), iterations=1
            ).astype(np.float32)
            seam_w = (
                cv2.GaussianBlur(seam_dil, (7, 7), 1.5) * slv_m * (1.0 - is_nav_or_hair.astype(np.float32))
            )
            arr = arr * (1.0 - seam_w[..., None]) + med_slv * seam_w[..., None]

    # Suppress striping in the bodice without lifting the seam on the collar.
    cloth = (charts > 0) & (abs(x) < 0.115) & (z > 0.952) & (z < 1.126) & (y < -0.098) & (arr[:, :, 0] > 148)
    arr[cloth] = 0.54 * arr[cloth] + 0.46 * np.float32([248, 244, 241])
    # Clean the gilt scan beneath the new brooch. Paint radial gathered folds
    # and a displaced contact shadow on the actual underlying cloth.
    d = abs(x + 0.003) / 0.0132 + abs(z - 1.110) / 0.017
    knot = (charts > 0) & (y < -0.148) & (d < 1.72)
    X, Z = x[knot] + 0.003, z[knot] - 1.112
    a = np.arctan2(Z, X)
    value = 7 * np.cos(10 * a + 120 * Z) + 4 * np.sin(17 * a) - 22 * (1 - smoothstep(d[knot], 1.02, 1.30))
    arr[knot] = np.float32([46, 56, 89]) + value[:, None]
    # Save spotless 2K Ivory Albedo!
    ivory_out = TEX_DIR / "tripo_albedo_ivory.png"
    Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), mode="RGB").save(ivory_out, optimize=True)
    print(f"SAVED_POLISHED_IVORY_ALBEDO: {ivory_out}")

    make_expression_patches(skin_median)

    # -------------------------------------------------------------------------
    # 4) AUTHORED WINTER NAVY SAILOR UNIFORM (ZERO under-collar white fringe, ZERO speckles, GLEAMING brooch, PURE white collar stripes!)
    # -------------------------------------------------------------------------
    if not masks.get("blouse_navy"):
        print("WARN: semantic_uv_masks.json missing blouse_navy; skipping navy.")
        return

    blouse_m = rasterize_tris(masks["blouse_navy"], size, dilate_px=9, blur_px=1.2)
    collar_cuff_m = (
        rasterize_tris(masks.get("collar_cuff", []), size, dilate_px=5, blur_px=1.2)
        if masks.get("collar_cuff")
        else np.zeros((size, size), dtype=np.float32)
    )
    brooch_m = (
        rasterize_tris(masks.get("brooch", []), size, dilate_px=5, blur_px=1.0)
        if masks.get("brooch")
        else np.zeros((size, size), dtype=np.float32)
    )

    r, g, b = arr[:, :, 0], arr[:, :, 1], arr[:, :, 2]
    lum = 0.299 * r + 0.587 * g + 0.114 * b

    # Detect TRUE deep dark navy collar/cuffs/neckerchief (strictly lum < 108 & b > r + 13)
    is_existing_navy = (b > r + 13.0) & (lum < 108.0)
    # CRITICAL FIX: Use MORPH_CLOSE (dilate THEN erode!) instead of raw dilate!
    # MORPH_CLOSE fills ONLY thin white stripes SANDWICHED INSIDE the dark navy collar/cuffs,
    # and erodes cleanly back to ZERO along the outer collar edge -> ZERO white fringe leaking onto the chest below the collar!!
    navy_in_cc = (is_existing_navy & (collar_cuff_m > 0.30)).astype(np.uint8)
    navy_enclosed = cv2.morphologyEx(navy_in_cc, cv2.MORPH_CLOSE, np.ones((25, 25), np.uint8)).astype(
        np.float32
    )
    is_collar_stripe = (
        smoothstep(lum, 150.0, 195.0)
        * navy_enclosed
        * (1.0 - is_existing_navy.astype(np.float32))
        * collar_cuff_m
    )

    # Protect ONLY genuine sky-blue hair overhanging shoulders (`b > r + 22 & b > 130`) and warm hand/wrist skin (`r > b + 22`)
    is_blue_hair = smoothstep(b - r, 22.0, 34.0) * smoothstep(b, 128.0, 158.0)
    is_warm_skin = smoothstep(r - b, 20.0, 34.0) * smoothstep(r, 175.0, 210.0)

    # Recolor 100% of ivory blouse/sleeve cloth & recessed under-collar seams cleanly!
    is_blouse_cloth = (
        (1.0 - is_existing_navy.astype(np.float32)) * (1.0 - is_blue_hair) * (1.0 - is_warm_skin)
    )
    w = np.clip(blouse_m * is_blouse_cloth * (1.0 - is_collar_stripe) * (1.0 - brooch_m), 0.0, 1.0)

    # Morphological close fills any 1-4px seam/pintuck gaps cleanly up to the exact dark-navy collar edge!
    w_u8 = (w * 255.0).astype(np.uint8)
    w_closed = cv2.morphologyEx(w_u8, cv2.MORPH_CLOSE, np.ones((9, 9), np.uint8))
    w_clean = (
        (cv2.GaussianBlur(w_closed, (3, 3), 0.8).astype(np.float32) / 255.0)
        * blouse_m
        * (1.0 - is_collar_stripe)
        * (1.0 - brooch_m)
        * (1.0 - is_existing_navy.astype(np.float32))
        * (1.0 - is_blue_hair)
    )

    # Silky smooth fold luminance (bilateral-smoothed so zero harsh white/grey pintuck speckles survive on navy wool!)
    lum_sm = cv2.bilateralFilter(
        np.clip(lum, 0, 255).astype(np.uint8), d=13, sigmaColor=28, sigmaSpace=14
    ).astype(np.float32)
    fold_shade = np.clip((lum_sm / 238.0), 0.48, 1.04)
    navy_bodice = np.array([55.0, 64.0, 94.0], dtype=np.float32)
    navy_rgb = navy_bodice[None, None, :] * (fold_shade[..., None] ** 1.05)

    out_navy = arr * (1.0 - w_clean[..., None]) + navy_rgb * w_clean[..., None]

    # Boost Silver Diamond Brooch gleam & crisp pure-white enclosed collar/cuff stripes on Winter Navy!
    if masks.get("brooch"):
        br_l = 0.299 * out_navy[:, :, 0] + 0.587 * out_navy[:, :, 1] + 0.114 * out_navy[:, :, 2]
        br_metal = smoothstep(br_l, 85.0, 145.0) * brooch_m
        silver_col = np.array([228.0, 236.0, 248.0], dtype=np.float32)
        out_navy = out_navy * (1.0 - br_metal[..., None] * 0.65) + silver_col[None, None, :] * (
            br_metal[..., None] * 0.65
        )

    stripe_boost = is_collar_stripe * smoothstep(lum, 165.0, 205.0)
    out_navy = out_navy * (1.0 - stripe_boost[..., None] * 0.55) + 250.0 * (stripe_boost[..., None] * 0.55)

    knot = (charts > 0) & (abs(x + 0.003) < 0.050) & (z > 1.071) & (z < 1.139) & (y < -0.146)
    metal = abs(x + 0.003) / 0.012 + abs(z - 1.112) / 0.016 < 1.04
    gaps = knot & ~metal & (lum > 80) & (z < 1.126)
    gaps &= (b - r < 14) & (lum > 96)
    out_navy[gaps] = navy_rgb[gaps]
    scarf = knot & (b - r >= 14)
    out_navy[scarf] = arr[scarf]
    out_navy[knot & metal] = np.float32([37, 42, 65])
    out_navy[piping] = arr[piping]
    collar = (
        (charts > 0) & (y < -0.045) & (z > 1.139) & (z < 1.247) & (abs(x) < 0.139) & (b - r > 12) & (b < 119)
    )
    out_navy[collar] *= [0.77, 0.78, 0.83]
    tail = np.isin(charts, [30989, 31154, 31531, 31541])
    X, Z = abs(x[tail] + 0.0008) * 1000, z[tail] * 1000
    edge = np.interp(Z, [989, 1005, 1025, 1042, 1055, 1070, 1085, 1106], [39, 46, 51, 54, 54, 48, 39, 19])
    distance = abs(edge - X - np.interp(Z, [989, 1000, 1030, 1050, 1068], [2, 5, 7, 5, 0]))
    line = (1 - smoothstep(distance, 1.15, 2.55)) * smoothstep(Z, 994, 998) * (1 - smoothstep(Z, 1058, 1065))
    value = np.clip(arr[tail][:, 1] - 51, -27, 39)
    # Replace the scan's pale inner-edge fragments with the folded navy dye.
    inner = np.interp(Z, [990, 1010, 1030, 1050, 1080, 1106], [38, 25, 14, 7, 4, 5])
    value = np.minimum(value, -14 + 53 * smoothstep(X - inner, 1, 9))
    value = np.minimum(value, -12 + 51 * smoothstep(edge - X, 0, 6))
    fabric = np.float32([49, 62, 103]) + value[:, None] * [0.74, 0.84, 0.97]
    fabric += (smoothstep(Z, 1052, 1097) * np.sin(X * 0.48 + Z * 0.17) * 8)[:, None]
    out_navy[tail] = fabric * (1 - line[:, None]) + np.float32([225, 231, 248]) * line[:, None]
    out_navy[(charts > 0) & (y < -0.148) & (d < 1.72)] = arr[(charts > 0) & (y < -0.148) & (d < 1.72)]
    # Cover residual bright scan seams that run down from the old clasp.
    seam = (charts > 0) & ~tail & (abs(x + 0.002) < 0.008) & (z > 1.067) & (z < 1.096) & (y < -0.145)
    out_navy[seam] = np.float32([47, 54, 80])
    gather = tail & (z > 1.062)
    X, Z = abs(x[gather] + 0.001) * 1000, 1112 - z[gather] * 1000
    spread = X / (Z + 3)
    pleat = (
        (9 * np.sin(14 * spread + 0.04 * Z) + 5 * np.cos(21 * spread))
        * smoothstep(Z, 11, 26)
        * (1 - smoothstep(Z, 28, 49))
    )
    out_navy[gather] += pleat[:, None]
    # Recessed shadow underneath the metal, softer toward the lower corners.
    contact = (charts > 0) & (y < -0.15) & (d < 1.36)
    out_navy[contact] *= (0.56 + 0.44 * smoothstep(d[contact], 1.01, 1.36))[:, None]
    # Boundary pixels on the scarf wings belong to a mixed scan chart.
    # Reconstruct the fabric edge from the curve through the front fold.
    scarf_edge = (charts > 0) & (y < -0.135) & (abs(x + 0.003) < 0.084) & (z > 1.102) & (z < 1.16)
    X, Z = abs(x[scarf_edge] + 0.003) * 1000, z[scarf_edge] * 1000
    hem = np.interp(X, [0, 15, 30, 45, 59, 68, 78, 84], [1110, 1111, 1114, 1118, 1124, 1130, 1139, 1147])
    offset = Z - hem
    stain = np.clip((out_navy[scarf_edge][:, 0] - 34) / 28, 0, 1)
    seam = (1 - smoothstep(abs(offset), 2.2, 5.1)) * smoothstep(X, 13, 19) * stain
    out_navy[scarf_edge] += seam[:, None] * (np.float32([33, 40, 66]) - out_navy[scarf_edge])
    navy_out = TEX_DIR / "tripo_albedo_navy.png"
    Image.fromarray(np.clip(out_navy, 0, 255).astype(np.uint8), mode="RGB").save(navy_out, optimize=True)
    print(f"SAVED_AUTHORED_NAVY_ALBEDO: {navy_out} (bodice_px={int((w_clean > 0.5).sum())})")


if __name__ == "__main__":
    process_textures()
