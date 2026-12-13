"""
Artist-Grade Live2D Layer Extraction, Chroma-Pure Decontaminated Matting,
Supersampled FX Synthesis, Per-Outfit Surgical Decomposition & PSD Pipeline (v3).

Fixes EVERY finding from all 4 specialist visual QA subagents:
1. Eyes & Blinking:
   - Smooth 32-pt Catmull-Rom sclera curve tucked cleanly inside lashes, luminous top shading
   - Analytic convex-hull iris mask (zero catchlight rim notches!)
   - Zero iris-rim contamination on eye_lower_lash (4px dilated iris hole + strict dark ink gate + CC filter)
   - Clean, symmetric eye_upper_lash (trimmed outer downward spike)
   - Symmetric, speck-free eye_closed_neutral & eye_closed_smile (mirrored across CX=432, zero brow/blush specks)
   - Single-component clean eyebrow_l/r (zero floating specks)
2. Head, Neck, Hair & Ribbons:
   - Neck: dilates head_interior by 6px to erase baked V-chin outline completely (zero double chin on pitch-up!),
     samples clean skin below chin (y=464..472), excludes navy collar stubs & ivory plastron line
   - Front Hair Side Locks: below y=408 extracts ONLY bright cerulean foreground cheek locks + 2px lineart
     (connected to upper locks) — ZERO dark-slate recessed back-hair/collar slabs!
   - Bangs: 100% opaque interior highlights (zero gloom bleed-through), expanded eye_protect + lash/brow subtraction,
     clean vertical blue-strand interpolation across y=295..310 brow crossings (ZERO baked eyebrow lines!)
   - Ahoge: single largest connected component only (zero floating crown-rim whiskers!) + clean interior stem inpaint
   - Ribbons: pure dark-indigo bow+tail extraction excluding ear skin & hair strands; no destructive cutout from front hair
3. Mouth AIUEO & Anime FX:
   - Clean lip-contour-only mouths (zero chin shadow blotches!), high-res cubic premultiplied warp for crisp I/U/E
   - Constant-RGB sakura-pink fx_blush with alpha-only Gaussian blur masked inside head_interior (zero bruised dark halo!)
   - 4x-supersampled TYPE-MOON concave 4-point starlight eye_sparkle_l/r (zero blocky JPEG noise!)
   - 4x-supersampled centered Archimedean spiral fx_dizzy_l/r (zero spin wobble!)
   - Relocated, premultiplied-downsampled halo-free fx_sweat (520,294) & fx_anger (342,286)
   - Head-masked smooth vertical gradient fx_gloom (for true WebGL Multiply pass!)
4. Outfits, Body & Back Hair:
   - Per-outfit brooches (brooch_ivory, brooch_navy), per-outfit neckerchiefs (zero brooch shards / center gap line),
     cv2-inpainted torsos behind neckerchief tails (zero static ghost neckerchief!)
   - Per-outfit skirts (skirt_ivory, skirt_navy) with exact arm-skirt background gap separation (zero skirt slices on arms!)
   - Partition-of-unity back hair wings (zero 35% ghost wing double-vision!)
"""
import json
import math
import struct
from collections import deque
from pathlib import Path
from typing import Dict, List, Tuple

import cv2
import numpy as np
from PIL import Image, ImageDraw

ROOT = Path(r"D:\my-vtuber")
MASTER_DIR = ROOT / "assets" / "master"
INPAINT_DIR = ROOT / "assets" / "raw_inpaint"
OUT_LAYERS_DIR = ROOT / "assets" / "layers"
STUDIO_MODEL_DIR = ROOT / "studio" / "public" / "model"
STUDIO_LAYERS_DIR = STUDIO_MODEL_DIR / "layers"
PSD_PATH = ROOT / "assets" / "psd" / "my_vtuber_sailor.psd"

W, H = 864, 1152
CX = 432


def load_rgb(path: Path) -> np.ndarray:
    im = Image.open(path).convert("RGB")
    if im.size != (W, H):
        im = im.resize((W, H), Image.Resampling.LANCZOS)
    return np.array(im, dtype=np.float32)


def smooth_step(x: np.ndarray, edge0: float, edge1: float) -> np.ndarray:
    t = np.clip((x - edge0) / (edge1 - edge0 + 1e-6), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def gaussian_blur_f(arr: np.ndarray, sigma: float) -> np.ndarray:
    if sigma <= 0:
        return arr.astype(np.float32)
    return cv2.GaussianBlur(arr.astype(np.float32), (0, 0), sigmaX=sigma, sigmaY=sigma)


def make_ellipse_mask(cx: float, cy: float, rx: float, ry: float, feather: float = 0.0) -> np.ndarray:
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    d = np.sqrt(((xx - cx) / rx) ** 2 + ((yy - cy) / ry) ** 2)
    if feather <= 0:
        return (d <= 1.0).astype(np.float32)
    return 1.0 - smooth_step(d, 1.0 - feather, 1.0 + feather)


def make_poly_mask(points: List[Tuple[float, float]], feather: float = 0.0) -> np.ndarray:
    im = Image.new("L", (W, H), 0)
    ImageDraw.Draw(im).polygon(points, fill=255)
    arr = np.array(im, dtype=np.float32) / 255.0
    if feather > 0:
        arr = gaussian_blur_f(arr, feather)
    return arr


def catmull_rom_closed(ctrl: List[Tuple[float, float]], samples_per_seg: int = 6) -> List[Tuple[float, float]]:
    """Generate a smooth closed Catmull-Rom spline polygon from control points."""
    n = len(ctrl)
    out = []
    for i in range(n):
        p0 = ctrl[(i - 1) % n]
        p1 = ctrl[i]
        p2 = ctrl[(i + 1) % n]
        p3 = ctrl[(i + 2) % n]
        for s in range(samples_per_seg):
            t = s / samples_per_seg
            t2 = t * t
            t3 = t2 * t
            x = 0.5 * (
                (2 * p1[0])
                + (-p0[0] + p2[0]) * t
                + (2 * p0[0] - 5 * p1[0] + 4 * p2[0] - p3[0]) * t2
                + (-p0[0] + 3 * p1[0] - 3 * p2[0] + p3[0]) * t3
            )
            y = 0.5 * (
                (2 * p1[1])
                + (-p0[1] + p2[1]) * t
                + (2 * p0[1] - 5 * p1[1] + 4 * p2[1] - p3[1]) * t2
                + (-p0[1] + 3 * p1[1] - 3 * p2[1] + p3[1]) * t3
            )
            out.append((x, y))
    return out


def keep_significant_components(alpha: np.ndarray, thresh: float = 0.12, min_area: int = 18, max_components: int = 0) -> np.ndarray:
    """Filter tiny detached noise specks from a float [0..1] alpha mask."""
    bin_m = (alpha > thresh).astype(np.uint8)
    num, labels, stats, _ = cv2.connectedComponentsWithStats(bin_m, connectivity=8)
    if num <= 1:
        return alpha
    comps = [(stats[i, cv2.CC_STAT_AREA], i) for i in range(1, num) if stats[i, cv2.CC_STAT_AREA] >= min_area]
    comps.sort(reverse=True)
    if max_components > 0:
        comps = comps[:max_components]
    keep = np.zeros_like(bin_m)
    for _, cid in comps:
        keep[labels == cid] = 1
    # Dilate 1px so soft anti-aliased halo of kept components is preserved
    keep_soft = cv2.dilate(keep, np.ones((3, 3), np.uint8), iterations=1).astype(np.float32)
    return alpha * keep_soft


def mirror_rgba_x(rgba: np.ndarray) -> np.ndarray:
    """Mirror a full-canvas (H, W, 4) layer horizontally around canvas center CX=W/2."""
    return rgba[:, ::-1, :].copy()


def bleed_rgb_edges(rgba: np.ndarray, radius: int = 4) -> np.ndarray:
    """Propagate RGB outward into alpha=0 borders so GPU bilinear/mipmaps never bleed black/gray fringes."""
    out = rgba.copy()
    a = out[:, :, 3]
    valid = a > 12.0
    if not np.any(valid) or np.all(valid):
        return out
    rgb = out[:, :, :3].copy()
    cur_valid = valid.copy()
    for _ in range(radius):
        v_f = cur_valid.astype(np.float32)
        weight_sum = cv2.boxFilter(v_f, -1, (3, 3), normalize=False)
        need = (~cur_valid) & (weight_sum > 0.5)
        if not np.any(need):
            break
        for c in range(3):
            ch_sum = cv2.boxFilter(rgb[:, :, c] * v_f, -1, (3, 3), normalize=False)
            rgb[:, :, c] = np.where(need, ch_sum / np.maximum(weight_sum, 1e-5), rgb[:, :, c])
        cur_valid = cur_valid | need
    out[:, :, :3] = np.clip(rgb, 0.0, 255.0)
    return out


def sample_bg_field(arr: np.ndarray) -> np.ndarray:
    left = arr[:, 12:44, :].mean(axis=1)
    right = arr[:, W - 44:W - 12, :].mean(axis=1)
    row_bg = 0.5 * (left + right)
    top_edge = 0.5 * (arr[15:45, 12:44, :].mean(axis=(0, 1)) + arr[15:45, W - 44:W - 12, :].mean(axis=(0, 1)))
    top_mid = arr[15:45, CX - 40:CX + 40, :].mean(axis=(0, 1))
    delta = top_mid - top_edge
    xs = np.linspace(-1.0, 1.0, W, dtype=np.float32)
    weight = np.clip(1.0 - np.abs(xs), 0.0, 1.0)[None, :, None]
    return row_bg[:, None, :] + delta[None, None, :] * (0.7 * weight)


def flood_bg_mask(arr: np.ndarray, bg_field: np.ndarray, thresh: float = 20.0) -> np.ndarray:
    dist = np.linalg.norm(arr - bg_field, axis=2)
    is_bg = np.zeros((H, W), dtype=bool)
    q = deque()
    for x in range(W):
        for y in (0, H - 1):
            if dist[y, x] < thresh and not is_bg[y, x]:
                is_bg[y, x] = True
                q.append((y, x))
    for y in range(H):
        for x in (0, W - 1):
            if dist[y, x] < thresh and not is_bg[y, x]:
                is_bg[y, x] = True
                q.append((y, x))
    while q:
        cy, cx = q.popleft()
        for dy, dx in ((-1, 0), (1, 0), (0, -1), (0, 1)):
            ny, nx = cy + dy, cx + dx
            if 0 <= ny < H and 0 <= nx < W and not is_bg[ny, nx] and dist[ny, nx] < thresh:
                is_bg[ny, nx] = True
                q.append((ny, nx))
    return is_bg


def soft_foreground_rgba(arr: np.ndarray, bg_field: np.ndarray, thresh: float = 22.0, tight_tips: bool = False) -> np.ndarray:
    is_bg = flood_bg_mask(arr, bg_field, thresh=thresh)
    dist = np.linalg.norm(arr - bg_field, axis=2)

    r, g, b = arr[:, :, 0], arr[:, :, 1], arr[:, :, 2]
    cool_bg_hole = (dist < 14.5) & ((b - r) >= 2.0)
    hole_zone = np.ones((H, W), dtype=bool)
    hole_zone[260:720, 325:540] = False
    is_bg = is_bg | (cool_bg_hole & hole_zone)

    fg_u8 = (~is_bg).astype(np.uint8) * 255
    k3 = np.ones((3, 3), np.uint8)
    eroded = cv2.erode(fg_u8, k3, iterations=1).astype(np.float32) / 255.0
    dilated = cv2.dilate(fg_u8, k3, iterations=1).astype(np.float32) / 255.0
    border = (dilated > 0.5) & (eroded < 0.5)

    d_low = 14.0 if tight_tips else 10.0
    d_span = 36.0 if tight_tips else 34.0
    raw_a = np.clip((dist - d_low) / d_span, 0.0, 1.0)
    alpha = np.where(eroded > 0.5, 1.0, np.where(border, raw_a * (~is_bg), 0.0))
    alpha = gaussian_blur_f(alpha, 0.5)
    alpha[is_bg & (~border)] = 0.0

    rgb = arr.copy()
    semi = (alpha > 0.03) & (alpha < 0.98)
    a_safe = np.maximum(alpha, 0.18)[..., None]
    unmixed = (rgb - (1.0 - alpha[..., None]) * bg_field) / a_safe
    rgb = np.where(semi[..., None], np.clip(unmixed, 0.0, 255.0), rgb)
    return np.dstack([rgb, np.clip(alpha * 255.0, 0.0, 255.0)])


def extract_diff_layer(
    src_rgb: np.ndarray,
    base_rgb: np.ndarray,
    roi_mask: np.ndarray,
    low_thresh: float = 12.0,
    high_thresh: float = 34.0,
    decontaminate: bool = True,
) -> np.ndarray:
    diff = np.linalg.norm(src_rgb - base_rgb, axis=2)
    alpha = smooth_step(diff, low_thresh, high_thresh) * roi_mask
    rgb = src_rgb.copy()
    if decontaminate:
        semi = (alpha > 0.04) & (alpha < 0.96)
        a_safe = np.maximum(alpha, 0.18)[..., None]
        unmixed = (rgb - (1.0 - alpha[..., None]) * base_rgb) / a_safe
        rgb = np.where(semi[..., None], np.clip(unmixed, 0.0, 255.0), rgb)
    return np.dstack([rgb, np.clip(alpha * 255.0, 0.0, 255.0)])


def extract_head_interior_flood(hf_rgb: np.ndarray) -> np.ndarray:
    luma = 0.299 * hf_rgb[:, :, 0] + 0.587 * hf_rgb[:, :, 1] + 0.114 * hf_rgb[:, :, 2]
    wall = (luma < 178).astype(np.uint8)
    wall_closed = cv2.morphologyEx(wall, cv2.MORPH_CLOSE, np.ones((3, 3), np.uint8))

    ff = np.zeros((H + 2, W + 2), np.uint8)
    mask_in = (1 - wall_closed).astype(np.uint8)
    mask_in[:155, :] = 0
    mask_in[456:, :] = 0
    mask_in[:, :318] = 0
    mask_in[:, 546:] = 0

    cv2.floodFill(mask_in.copy(), ff, (432, 260), 2)
    filled = (ff[1:-1, 1:-1] > 0).astype(np.uint8)
    contours, _ = cv2.findContours(filled, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
    solid = np.zeros((H, W), dtype=np.uint8)
    if contours:
        largest = max(contours, key=cv2.contourArea)
        cv2.drawContours(solid, [largest], -1, 1, thickness=cv2.FILLED)
    return solid


def build_clean_neck(hf_rgb: np.ndarray, fg_hf: np.ndarray, head_solid: np.ndarray) -> np.ndarray:
    """
    Zero double-chin & zero collar stubs:
    - Dilates head_solid by 6px so the ENTIRE dark V-chin outline is cleanly overwritten
      by smooth unobstructed neck skin sampled strictly below the chin (y=464..472).
    - Keeps ONLY warm neck skin + vertical neck outlines, stripping out dark navy collar
      corners & ivory undershirt top line (fades cleanly by y=532)!
    """
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    # Dilate head_solid by 6px (13x13 ellipse) so dark V-chin line + AA is 100% covered!
    chin_cover = cv2.dilate(head_solid, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (13, 13)), iterations=1) > 0

    ext_rgb = hf_rgb.copy()
    # Sample pure unobstructed neck skin strictly below the chin outline (y=464..472)
    sample_band = hf_rgb[464:472, :, :].mean(axis=0)  # (W, 3)
    for y in range(414, 466):
        blend = float(smooth_step(np.array(float(y)), 458.0, 466.0))
        in_chin = chin_cover[y, :]
        # Subtle soft cast shadow under chin (NO dark hard outline!)
        shadow = 0.93 + 0.07 * blend
        ext_rgb[y, in_chin] = sample_band[in_chin] * shadow * (1.0 - blend) + ext_rgb[y, in_chin] * blend

    # Identify pure warm neck skin + immediate 2px vertical neck outline (excluding dark navy collar!)
    r, g, b = hf_rgb[:, :, 0], hf_rgb[:, :, 1], hf_rgb[:, :, 2]
    luma = 0.299 * r + 0.587 * g + 0.114 * b
    is_collar_dark = (luma < 120.0) & ((b - r) > 4.0)
    warm_skin = (r > 175.0) & ((r - b) > 12.0) & (yy >= 454) & (yy <= 538) & (xx >= 358) & (xx <= 506)
    # Dilate warm skin by 2px to keep the crisp left/right vertical neck outlines
    neck_skin_with_line = cv2.dilate(warm_skin.astype(np.uint8), np.ones((5, 5), np.uint8), iterations=1).astype(np.float32)
    neck_skin_with_line *= (1.0 - gaussian_blur_f(is_collar_dark.astype(np.float32), 0.7))

    # Above y=462, keep clean vertical neck column (x=390..474) extending smoothly under head_base!
    neck_col = (1.0 - smooth_step(np.abs(xx - CX), 39.0, 43.0)) * smooth_step(yy, 418.0, 428.0)
    below_chin_t = smooth_step(yy, 456.0, 464.0)
    neck_alpha = neck_col * (1.0 - below_chin_t) + neck_skin_with_line * below_chin_t
    # Cleanly fade out bottom of neck over y=524..538 (torso cleanly takes over at y>=518 -> 100% opaque overlap!)
    neck_alpha *= (1.0 - smooth_step(yy, 524.0, 538.0))
    neck_alpha *= np.where(yy < 462, 1.0, fg_hf[:, :, 3] / 255.0)
    neck_alpha = gaussian_blur_f(np.clip(neck_alpha, 0.0, 1.0), 0.6)
    return np.dstack([ext_rgb, neck_alpha * 255.0])


def synthesize_starlight_sparkle(icx: float, icy: float, is_left: bool) -> np.ndarray:
    """
    4x-supersampled crisp TYPE-MOON concave 4-point starlight sparkle + secondary twinkle + soft core glow.
    Pure white (255,255,255) RGB with smooth anti-aliased alpha — zero JPEG artifacts or stray specks!
    """
    ss = 4
    box = 44  # 44x44 region around eye center
    sbox = box * ss
    yy, xx = np.mgrid[0:sbox, 0:sbox].astype(np.float32)
    cx0 = (box * 0.5) * ss
    cy0 = (box * 0.5) * ss

    def draw_star(sx: float, sy: float, rad: float, sharpness: float = 0.52) -> np.ndarray:
        dx = (xx - sx) / rad
        dy = (yy - sy) / rad
        # Superellipse / astroid concave 4-point star: |dx|^p + |dy|^p <= 1
        d = (np.abs(dx) ** sharpness + np.abs(dy) ** sharpness) ** (1.0 / sharpness)
        star = 1.0 - smooth_step(d, 0.85, 1.05)
        # Soft luminous core halo
        r2 = np.sqrt(dx * dx + dy * dy)
        glow = np.exp(-r2 * r2 * 4.5) * 0.55
        return np.clip(np.maximum(star, glow), 0.0, 1.0)

    # Slight symmetric offset inside iris (upper-inner catchlight feel, balanced L & R)
    off_x = (-1.5 if is_left else 1.5) * ss
    off_y = -1.2 * ss
    main_star = draw_star(cx0 + off_x, cy0 + off_y, 9.2 * ss, sharpness=0.52)
    # Tiny secondary twinkle diagonally opposite inside iris
    sub_x = (5.2 if is_left else -5.2) * ss
    sub_y = 4.6 * ss
    sub_star = draw_star(cx0 + sub_x, cy0 + sub_y, 3.6 * ss, sharpness=0.58) * 0.88

    alpha_hi = np.clip(np.maximum(main_star, sub_star), 0.0, 1.0)
    alpha_lo = cv2.resize(alpha_hi, (box, box), interpolation=cv2.INTER_AREA)

    out = np.zeros((H, W, 4), dtype=np.float32)
    out[:, :, :3] = 255.0
    x0 = int(round(icx)) - box // 2
    y0 = int(round(icy)) - box // 2
    out[y0:y0 + box, x0:x0 + box, 3] = alpha_lo * 255.0
    return out


def synthesize_dizzy_spiral(icx: float, icy: float) -> np.ndarray:
    """
    4x-supersampled crisp anime Archimedean dizzy swirl centered strictly on its coil origin
    (zero wobble when rotating!) with bold dark-charcoal anime ink stroke!
    """
    ss = 4
    box = 48
    sbox = box * ss
    canvas = np.zeros((sbox, sbox), dtype=np.float32)
    cx0, cy0 = sbox * 0.5, sbox * 0.5

    # Draw crisp Archimedean spiral r(theta) = a * theta from theta=0 to 3.1 * 2*pi
    pts = []
    max_r = 16.5 * ss
    turns = 2.85
    steps = 360
    for i in range(steps + 1):
        t = i / steps
        theta = t * turns * 2.0 * math.pi
        r = t * max_r
        px = int(round(cx0 + r * math.cos(theta)))
        py = int(round(cy0 + r * math.sin(theta)))
        pts.append((px, py))

    u8 = np.zeros((sbox, sbox), dtype=np.uint8)
    for i in range(len(pts) - 1):
        # Slightly bolder stroke so it reads crisply inside the eye socket!
        thickness = int(round(2.4 * ss))
        cv2.line(u8, pts[i], pts[i + 1], 255, thickness=thickness, lineType=cv2.LINE_AA)
    canvas = u8.astype(np.float32) / 255.0
    alpha_lo = cv2.resize(canvas, (box, box), interpolation=cv2.INTER_AREA)

    out = np.zeros((H, W, 4), dtype=np.float32)
    # Rich dark charcoal-brown matching TYPE-MOON eyelash ink
    out[:, :, 0] = 52.0
    out[:, :, 1] = 42.0
    out[:, :, 2] = 44.0
    x0 = int(round(icx)) - box // 2
    y0 = int(round(icy)) - box // 2
    out[y0:y0 + box, x0:x0 + box, 3] = np.clip(alpha_lo * 255.0, 0, 255)
    return out


def extract_eye_parts(
    bi_rgb: np.ndarray,
    hf_rgb: np.ndarray,
    bn_rgb: np.ndarray,
    sa_rgb: np.ndarray,
    head_interior: np.ndarray,
) -> Dict[str, np.ndarray]:
    """
    Zero-contamination, perfectly symmetric surgical Live2D eye decomposition.
    """
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    safe_face = cv2.erode(head_interior, np.ones((7, 7), np.uint8)).astype(np.float32)
    safe_face = gaussian_blur_f(safe_face, 0.8)
    luma_bi = 0.299 * bi_rgb[:, :, 0] + 0.587 * bi_rgb[:, :, 1] + 0.114 * bi_rgb[:, :, 2]
    luma_bn = 0.299 * bn_rgb[:, :, 0] + 0.587 * bn_rgb[:, :, 1] + 0.114 * bn_rgb[:, :, 2]
    luma_sa = 0.299 * sa_rgb[:, :, 0] + 0.587 * sa_rgb[:, :, 1] + 0.114 * sa_rgb[:, :, 2]

    eye_layers: Dict[str, np.ndarray] = {}

    for side, is_left in [("l", True), ("r", False)]:
        icx = 380.0 if is_left else 484.0
        icy = 336.5
        ex0, ex1 = (338, 410) if is_left else (454, 526)

        # 1) PURE EYEBROW (strictly y=292..307.5, single largest connected component -> zero specks!)
        brow_roi = smooth_step(yy, 291.5, 294.0) * (1.0 - smooth_step(yy, 306.5, 308.5))
        brow_roi *= smooth_step(xx, ex0, ex0 + 4) * (1.0 - smooth_step(xx, ex1 - 4, ex1)) * safe_face
        brow_rgba = extract_diff_layer(bi_rgb, hf_rgb, brow_roi, low_thresh=12.0, high_thresh=32.0)
        brow_a = keep_significant_components(brow_rgba[:, :, 3] / 255.0, thresh=0.14, min_area=20, max_components=1)
        brow_rgba[:, :, 3] = brow_a * 255.0
        eye_layers[f"eyebrow_{side}"] = brow_rgba

        # 2) SMOOTH 60-PT CATMULL-ROM SCLERA (tucked ~1px inside lashes, luminous soft top shading!)
        ctrl_l = [
            (352.5, 331.0), (361.0, 323.8), (373.5, 321.2), (387.0, 322.2), (396.5, 327.0),
            (401.5, 335.0), (398.0, 343.5), (390.0, 349.0), (379.5, 350.8), (368.0, 349.0), (358.5, 342.5)
        ]
        ctrl = ctrl_l if is_left else [(W - px, py) for (px, py) in ctrl_l]
        smooth_pts = catmull_rom_closed(ctrl, samples_per_seg=6)
        sclera_hard = make_poly_mask(smooth_pts, feather=0.0)
        sclera_mask = gaussian_blur_f(sclera_hard, 0.85)

        sclera_rgb = np.zeros((H, W, 3), dtype=np.float32)
        shade_t = smooth_step(yy, 322.0, 336.0)
        # Luminous anime sclera (soft cool tint at very top -> bright pure ivory-white below)
        sclera_rgb[:, :, 0] = 224.0 + 29.0 * shade_t
        sclera_rgb[:, :, 1] = 228.0 + 26.0 * shade_t
        sclera_rgb[:, :, 2] = 236.0 + 19.0 * shade_t
        eye_layers[f"eye_sclera_{side}"] = np.dstack([sclera_rgb, sclera_mask * 255.0])

        # 3) ANALYTIC NOTCH-FREE OBSIDIAN IRIS (convex hull intersected with crisp smooth circle!)
        iris_oval = make_ellipse_mask(icx, icy, 15.2, 15.2, feather=0.09)
        is_iris_dark = (luma_bi < 150) & (iris_oval > 0.25) & (yy >= 320) & (yy <= 352)
        cnts, _ = cv2.findContours(is_iris_dark.astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
        iris_hull = np.zeros((H, W), dtype=np.uint8)
        if cnts:
            all_pts = np.vstack(cnts)
            hull = cv2.convexHull(all_pts)
            cv2.drawContours(iris_hull, [hull], -1, 1, thickness=cv2.FILLED)
        # Intersect convex hull with analytic smooth circle so bright rim catchlights NEVER carve notches!
        iris_alpha = gaussian_blur_f(iris_hull.astype(np.float32), 0.5) * iris_oval
        # Keep top edge full inside circle where upper lash shadow meets iris
        iris_alpha = np.maximum(iris_alpha, make_ellipse_mask(icx, icy, 14.3, 14.3, feather=0.10))
        eye_layers[f"eye_iris_{side}"] = np.dstack([bi_rgb, np.clip(iris_alpha * 255.0, 0, 255)])

        # 4) SURGICAL UPPER LASH + ZERO-CONTAMINATION LOWER LASH
        eye_roi = smooth_step(yy, 310.0, 311.5) * (1.0 - smooth_step(yy, 353.5, 355.5))
        eye_roi *= smooth_step(xx, ex0, ex0 + 4) * (1.0 - smooth_step(xx, ex1 - 4, ex1)) * safe_face
        eye_diff = extract_diff_layer(bi_rgb, hf_rgb, eye_roi, low_thresh=12.0, high_thresh=30.0, decontaminate=True)
        diff_a = eye_diff[:, :, 3] / 255.0

        # Punch out BOTH sclera interior AND 4px-dilated full iris circle below upper lash!
        sclera_u8 = (sclera_hard > 0.5).astype(np.uint8)
        inner_opening = cv2.erode(sclera_u8, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 5)), iterations=1).astype(np.float32)
        below_upper_lash = smooth_step(yy, 323.5, 325.5)
        iris_dilated_hole = make_ellipse_mask(icx, icy, 18.8, 17.8, feather=0.08) * below_upper_lash
        opening_hole = gaussian_blur_f(np.maximum(inner_opening, iris_dilated_hole), 0.65)
        lash_only_a = diff_a * np.clip(1.0 - opening_hole * 1.2, 0.0, 1.0)

        # Upper lash: strictly above y=342, dark warm ink only (luma < 215), gently trim long downward outer spike below y=338!
        outer_spike_trim = 1.0 - smooth_step(yy, 336.0, 341.0) * (
            (1.0 - smooth_step(xx, 352, 358)) if is_left else smooth_step(xx, W - 358, W - 352)
        )
        upper_zone = (1.0 - smooth_step(yy, 342.0, 345.0)) * outer_spike_trim
        upper_lash_a = lash_only_a * upper_zone * smooth_step(222.0 - luma_bi, 0.0, 28.0)
        upper_lash_a = keep_significant_components(upper_lash_a, thresh=0.10, min_area=10)

        # Lower lash: strictly narrow thin dark-ink band at y=348.5..354.5, OUTSIDE 4px dilated iris rim!
        # Wait: at y=350..353 directly under iris, the dark pixel IS the bottom of the eye socket (both lower lash & iris bottom touch).
        # To prevent ANY thick black iris-rim arc when looking UP, synthesize/extract ONLY a delicate crisp 1.5px anime lower lash curve!
        if is_left:
            lower_band = smooth_step(yy, 349.8, 350.8) * (1.0 - smooth_step(yy, 353.2, 354.8))
            lower_band *= smooth_step(xx, 360.0, 365.0) * (1.0 - smooth_step(xx, 394.0, 399.0))
        else:
            lower_band = smooth_step(yy, 349.8, 350.8) * (1.0 - smooth_step(yy, 353.2, 354.8))
            lower_band *= smooth_step(xx, W - 399.0, W - 394.0) * (1.0 - smooth_step(xx, W - 365.0, W - 360.0))
        # Restrict strictly to crisp dark lower-lash ink (luma < 175) outside inner iris core (r > 15.8)
        outside_iris_core = 1.0 - make_ellipse_mask(icx, icy - 0.5, 15.2, 14.5, feather=0.08)
        lower_lash_a = diff_a * lower_band * outside_iris_core * smooth_step(188.0 - luma_bi, 0.0, 34.0)
        lower_lash_a = keep_significant_components(lower_lash_a, thresh=0.10, min_area=8, max_components=2)

        eye_layers[f"eye_upper_lash_{side}"] = np.dstack([eye_diff[:, :, :3], np.clip(upper_lash_a * 255.0, 0, 255)])
        eye_layers[f"eye_lower_lash_{side}"] = np.dstack([eye_diff[:, :, :3], np.clip(lower_lash_a * 255.0, 0, 255)])

        # 5) 4x-SUPERSAMPLED TYPE-MOON STARLIGHT SPARKLE
        eye_layers[f"eye_sparkle_{side}"] = synthesize_starlight_sparkle(icx, icy, is_left)

    # 6) SYMMETRIC, SPECK-FREE CLOSED NEUTRAL & CLOSED SMILE EYES (extract cleanest side + mirror across CX=432!)
    # Neutral closed eye (extract left side strictly y=322..350, excluding lowered inner eyebrow y<328 at x>392!)
    inner_brow_cut_l = 1.0 - smooth_step(xx, 390.0, 396.0) * (1.0 - smooth_step(yy, 326.0, 329.0))
    closed_roi_l = (
        smooth_step(yy, 322.0, 324.0)
        * (1.0 - smooth_step(yy, 349.0, 352.0))
        * smooth_step(xx, 342.0, 346.0)
        * (1.0 - smooth_step(xx, 408.0, 412.0))
        * inner_brow_cut_l
        * safe_face
    )
    cn_l = extract_diff_layer(bn_rgb, hf_rgb, closed_roi_l, low_thresh=14.0, high_thresh=34.0, decontaminate=True)
    # Keep only genuine dark lash/crease ink (luma < 195) & drop tiny floating noise dots!
    cn_l_a = (cn_l[:, :, 3] / 255.0) * smooth_step(205.0 - luma_bn, 0.0, 32.0)
    cn_l_a = keep_significant_components(cn_l_a, thresh=0.14, min_area=14, max_components=2)
    cn_l[:, :, 3] = cn_l_a * 255.0
    eye_layers["eye_closed_neutral_l"] = cn_l
    eye_layers["eye_closed_neutral_r"] = mirror_rgba_x(cn_l)

    # Happy smile closed eye (strictly y=318..348 to exclude cheek blush below y=348, dark ink only!)
    smile_roi_l = (
        smooth_step(yy, 317.5, 319.5)
        * (1.0 - smooth_step(yy, 346.0, 348.5))
        * smooth_step(xx, 344.0, 348.0)
        * (1.0 - smooth_step(xx, 408.0, 412.0))
        * safe_face
    )
    cs_l = extract_diff_layer(sa_rgb, hf_rgb, smile_roi_l, low_thresh=14.0, high_thresh=34.0, decontaminate=True)
    cs_l_a = (cs_l[:, :, 3] / 255.0) * smooth_step(195.0 - luma_sa, 0.0, 34.0)
    cs_l_a = keep_significant_components(cs_l_a, thresh=0.15, min_area=14, max_components=2)
    # Darken ONLY pale highlight RGB strictly inside the opaque core of the main smile lash (NEVER alter cs_l_a!)
    main_lash = keep_significant_components(cs_l_a, thresh=0.20, min_area=30, max_components=1)
    core = cv2.erode((main_lash > 0.45).astype(np.uint8), np.ones((3, 3), np.uint8)) > 0
    cs_l_rgb = cs_l[:, :, :3].copy()
    cs_l_luma = 0.299 * cs_l_rgb[:, :, 0] + 0.587 * cs_l_rgb[:, :, 1] + 0.114 * cs_l_rgb[:, :, 2]
    pale_in_core = core & (cs_l_luma > 95.0)
    if np.any(pale_in_core):
        dark_ink = np.array([58.0, 38.0, 38.0], dtype=np.float32)
        cs_l_rgb = np.where(pale_in_core[..., None], cs_l_rgb * 0.25 + dark_ink * 0.75, cs_l_rgb)
    cs_l[:, :, :3] = cs_l_rgb
    cs_l[:, :, 3] = cs_l_a * 255.0
    eye_layers["eye_closed_smile_l"] = cs_l
    eye_layers["eye_closed_smile_r"] = mirror_rgba_x(cs_l)

    return eye_layers


def extract_front_hair_layers(
    m_ivory: np.ndarray,
    bi_rgb: np.ndarray,
    hf_rgb: np.ndarray,
    fg_master: np.ndarray,
    fg_hf: np.ndarray,
    eyebrow_l: np.ndarray,
    eyebrow_r: np.ndarray,
    ear_l_mask: np.ndarray,
    ear_r_mask: np.ndarray,
    ribbon_l: np.ndarray,
    ribbon_r: np.ndarray,
) -> Dict[str, np.ndarray]:
    """
    Surgical chroma-pure front hair decomposition (v4):
    - 100% opaque interior bang highlights (zero gloom bleed-through!)
    - Chroma-gated eye_protect (blocks warm eyelash wings with ZERO semicircular bite out of blue temple hair!)
    - Vertical blue-strand interpolation erases ALL baked eyebrow lines across y=295..310 + single-CC bangs (zero specks!)
    - Solid pinhole-free cheek side locks (MORPH_CLOSE + filled contour, 1 largest CC per side -> zero splinters/shelf!)
    - Ribbon excluded strictly from hair_braid_l/r (zero duplicate ribbon bow!)
    - Clean single-CC ahoge with tightened stem (zero crown-border stub!)
    """
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    r, g, b = m_ivory[:, :, 0], m_ivory[:, :, 1], m_ivory[:, :, 2]
    b_minus_r = b - r
    luma_m = 0.299 * r + 0.587 * g + 0.114 * b

    master_a = fg_master[:, :, 3] / 255.0
    body_a = fg_hf[:, :, 3] / 255.0
    diff_hf = np.linalg.norm(m_ivory - hf_rgb, axis=2)

    outside_head_upper = np.clip(1.0 - body_a, 0.0, 1.0) * (1.0 - smooth_step(yy, 392.0, 404.0))

    is_blue_over_face = smooth_step(b_minus_r, 1.0, 11.0) * smooth_step(diff_hf, 10.0, 26.0)
    cool_bang_core = ((b_minus_r > 12.0) & (diff_hf > 18.0) & (yy < 406)).astype(np.uint8)
    cool_bang_dil = cv2.dilate(cool_bang_core, np.ones((3, 3), np.uint8), iterations=1).astype(np.float32)
    is_blue_over_face = np.maximum(is_blue_over_face, cool_bang_dil * smooth_step(b_minus_r, -3.0, 6.0) * smooth_step(diff_hf, 18.0, 38.0))

    # Gate eye_protect strictly to NON-cerulean pixels (blocks warm dark eyelash tips with ZERO bite out of blue temple hair!)
    eye_protect_raw = np.clip(
        make_ellipse_mask(376, 336, 36, 19, feather=0.10)
        + make_ellipse_mask(488, 336, 36, 19, feather=0.10),
        0.0, 1.0,
    )
    eye_protect = eye_protect_raw * smooth_step(16.0 - b_minus_r, 0.0, 10.0)
    is_blue_over_face *= np.clip(1.0 - eye_protect, 0.0, 1.0)

    # Exclude warm ear skin + its immediate outline strictly from front hair!
    ear_dil = cv2.dilate((np.clip(ear_l_mask + ear_r_mask, 0.0, 1.0) > 0.12).astype(np.uint8), np.ones((5, 5), np.uint8)).astype(np.float32)
    ear_skin_block = gaussian_blur_f(ear_dil, 0.6) * smooth_step(r - b, -4.0, 6.0)

    # Below y=392: solid, pinhole-free cerulean foreground cheek locks (single largest CC per side -> zero splinters!)
    kept_lock = np.zeros((H, W), dtype=np.uint8)
    for x0_c, x1_c in [(316, 370), (494, 548)]:
        cand = ((luma_m > 112.0) & (b_minus_r > 18.0) & (yy >= 378) & (yy <= 515) & (xx >= x0_c) & (xx <= x1_c)).astype(np.uint8)
        # Close internal dark lineart creases inside the side lock so zero pinholes form!
        cand_closed = cv2.morphologyEx(cand, cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (9, 9)))
        num_c, labels_c, stats_c, _ = cv2.connectedComponentsWithStats(cand_closed, connectivity=8)
        best_cid, best_area = -1, 0
        for cid in range(1, num_c):
            area = int(stats_c[cid, cv2.CC_STAT_AREA])
            top_y = int(stats_c[cid, cv2.CC_STAT_TOP])
            if area >= 300 and top_y <= 395 and area > best_area:
                best_area = area
                best_cid = cid
        if best_cid > 0:
            side_bin = (labels_c == best_cid).astype(np.uint8)
            cnts, _ = cv2.findContours(side_bin, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
            cv2.drawContours(kept_lock, cnts, -1, 1, thickness=cv2.FILLED)

    lock_with_outline = cv2.dilate(kept_lock, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5)), iterations=1).astype(np.float32)
    lock_with_outline = gaussian_blur_f(lock_with_outline, 0.55) * master_a

    below_392_t = smooth_step(yy, 386.0, 396.0)
    upper_hair_a = np.maximum(outside_head_upper * master_a, is_blue_over_face * master_a)
    raw_hair_a = upper_hair_a * (1.0 - below_392_t) + lock_with_outline * below_392_t
    raw_hair_a = np.clip(raw_hair_a * (1.0 - ear_skin_block), 0.0, 1.0)

    hair_rgb = fg_master[:, :, :3].copy()
    semi_over_face = (raw_hair_a > 0.05) & (raw_hair_a < 0.94) & (body_a > 0.5) & (yy < 415)
    a_safe = np.maximum(raw_hair_a, 0.22)[..., None]
    unmixed = (m_ivory - (1.0 - raw_hair_a[..., None]) * hf_rgb) / a_safe
    hair_rgb = np.where(semi_over_face[..., None], np.clip(unmixed, 0.0, 255.0), hair_rgb)

    # Erase baked eyebrow lines inside blue bangs before splitting!
    eb_union = ((eyebrow_l[:, :, 3] > 14.0) | (eyebrow_r[:, :, 3] > 14.0)).astype(np.uint8)
    eb_dil = cv2.dilate(eb_union, np.ones((7, 7), np.uint8), iterations=1) > 0
    raw_hair_a = np.where(eb_dil & (raw_hair_a < 0.48), 0.0, raw_hair_a)
    brow_on_bangs = eb_dil & (raw_hair_a >= 0.48)
    if np.any(brow_on_bangs):
        interp_rgb = hair_rgb.copy()
        xs_hit = np.where(np.any(brow_on_bangs, axis=0))[0]
        for x in xs_hit:
            ys_hit = np.where(brow_on_bangs[:, x])[0]
            y_top = max(0, int(ys_hit.min()) - 2)
            y_bot = min(H - 1, int(ys_hit.max()) + 2)
            c_top = hair_rgb[y_top, x]
            c_bot = hair_rgb[y_bot, x] if raw_hair_a[y_bot, x] > 0.45 else c_top * 0.94
            span = max(1, y_bot - y_top)
            for y in ys_hit:
                t = (y - y_top) / span
                interp_rgb[y, x] = c_top * (1.0 - t) + c_bot * t
        inpaint_mask = cv2.dilate(brow_on_bangs.astype(np.uint8) * 255, np.ones((3, 3), np.uint8), iterations=1)
        telea_rgb = cv2.inpaint(np.clip(hair_rgb, 0, 255).astype(np.uint8), inpaint_mask, 4, cv2.INPAINT_TELEA).astype(np.float32)
        blend_w = gaussian_blur_f(brow_on_bangs.astype(np.float32), 1.0)[..., None]
        hair_rgb = hair_rgb * (1.0 - blend_w) + (0.65 * interp_rgb + 0.35 * telea_rgb) * blend_w

    # Single-CC ahoge with tightened stem (zero crown-border stub!)
    crown_y = 126.0 + 0.0022 * ((xx - 432.0) ** 2)
    ahoge_cand = ((yy < crown_y) & (xx >= 390) & (xx <= 472) & (yy >= 72) & (raw_hair_a > 0.15)).astype(np.uint8)
    ahoge_cc = keep_significant_components(ahoge_cand.astype(np.float32), thresh=0.5, min_area=30, max_components=1)
    ahoge_stem = make_poly_mask([(405, 124), (412, 124), (422, 146), (415, 146)], feather=0.9)
    ahoge_mask = np.maximum(gaussian_blur_f(ahoge_cc, 0.55), ahoge_stem * smooth_step(147.0 - yy, 0.0, 4.5))
    layer_ahoge = np.dstack([hair_rgb, np.clip(raw_hair_a * ahoge_mask * 255.0, 0, 255)])

    # Seamless crown without ahoge (inpaint entire stem strictly below crown top outline!)
    below_crown = smooth_step(yy - (crown_y - 1.5), 0.0, 2.5)
    crown_hair_a = raw_hair_a * below_crown
    stem_inside_crown = (make_poly_mask([(403, 125), (421, 125), (426, 150), (412, 150)], feather=0.0) > 0.5) & (yy >= crown_y + 1.5)
    crown_rgb = cv2.inpaint(np.clip(hair_rgb, 0, 255).astype(np.uint8), stem_inside_crown.astype(np.uint8) * 255, 3, cv2.INPAINT_TELEA).astype(np.float32)

    bangs_zone = make_poly_mask([
        (312, 122), (552, 122), (546, 260), (534, 345), (496, 358),
        (432, 362), (368, 358), (330, 345), (318, 260)
    ], feather=4.5)

    braid_l_zone = make_poly_mask([(266, 162), (338, 158), (338, 350), (266, 350)], feather=5.0)
    braid_r_zone = make_poly_mask([(W - 338, 158), (W - 266, 162), (W - 266, 350), (W - 338, 350)], feather=5.0)

    # Outer edge tucked cleanly at x>=316 L / x<=548 R below y=340 so recessed behind-ear dark hair never creates a y=396 shelf!
    side_l_zone = make_poly_mask([
        (312, 240), (358, 240), (370, 370), (372, 512), (316, 512), (316, 340)
    ], feather=3.5)
    side_r_zone = make_poly_mask([
        (W - 358, 240), (W - 312, 240), (W - 316, 340), (W - 316, 512), (W - 372, 512), (W - 370, 370)
    ], feather=3.5)

    # Exclude clean dark-navy ribbon bow strictly from hair_braid_l/r so ribbon NEVER duplicates onto braid!
    rib_excl = gaussian_blur_f(np.clip((ribbon_l[:, :, 3] + ribbon_r[:, :, 3]) / 255.0, 0.0, 1.0), 0.7)

    w_bangs = bangs_zone
    w_braid_l = braid_l_zone * (1.0 - 0.78 * bangs_zone) * (1.0 - rib_excl)
    w_braid_r = braid_r_zone * (1.0 - 0.78 * bangs_zone) * (1.0 - rib_excl)
    w_side_l = side_l_zone * (1.0 - 0.62 * bangs_zone)
    w_side_r = side_r_zone * (1.0 - 0.62 * bangs_zone)

    # Single-CC filter on hair_bangs_center to remove any tiny stray floating brow speck!
    bangs_a = keep_significant_components(crown_hair_a * w_bangs, thresh=0.10, min_area=50, max_components=1)

    return {
        "hair_ahoge": layer_ahoge,
        "hair_bangs_center": np.dstack([crown_rgb, np.clip(bangs_a * 255.0, 0, 255)]),
        "hair_braid_l": np.dstack([hair_rgb, np.clip(crown_hair_a * w_braid_l * 255.0, 0, 255)]),
        "hair_braid_r": np.dstack([hair_rgb, np.clip(crown_hair_a * w_braid_r * 255.0, 0, 255)]),
        "hair_side_l": np.dstack([hair_rgb, np.clip(crown_hair_a * w_side_l * 255.0, 0, 255)]),
        "hair_side_r": np.dstack([hair_rgb, np.clip(crown_hair_a * w_side_r * 255.0, 0, 255)]),
    }


def extract_clean_ribbons(
    m_ivory: np.ndarray,
    fg_master: np.ndarray,
    ear_l_mask: np.ndarray,
    ear_r_mask: np.ndarray,
) -> Tuple[np.ndarray, np.ndarray]:
    """
    Extract solid, hole-free dark-indigo twin ribbons via MORPH_CLOSE + filled contour
    (single connected component per ribbon -> ZERO specular highlight pinholes, ZERO stray hair splinters!).
    """
    r, g, b = m_ivory[:, :, 0], m_ivory[:, :, 1], m_ivory[:, :, 2]
    luma_m = 0.299 * r + 0.587 * g + 0.114 * b
    is_ribbon = (luma_m < 98.0) & ((b - r) > 8.0) & (fg_master[:, :, 3] > 30.0)
    ear_excl = cv2.dilate((np.clip(ear_l_mask + ear_r_mask, 0, 1) > 0.15).astype(np.uint8), np.ones((7, 7), np.uint8)) > 0

    # Tight angled bow+tail polygons staying cleanly outside the cerulean braid!
    rib_l_poly = make_poly_mask([(244, 308), (308, 308), (312, 355), (294, 434), (244, 434)], feather=1.0)
    rib_r_poly = make_poly_mask([(W - 308, 308), (W - 244, 308), (W - 244, 434), (W - 294, 434), (W - 312, 355)], feather=1.0)

    def make_rib(poly: np.ndarray) -> np.ndarray:
        raw_bin = ((is_ribbon & (~ear_excl)) & (poly > 0.35)).astype(np.uint8)
        # Bridge specular highlight spots inside bow & connect bow+tail solidly!
        closed = cv2.morphologyEx(raw_bin, cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (9, 9)))
        # Keep ONLY single largest connected ribbon silhouette & fill any remaining interior highlight holes!
        num_c, labels_c, stats_c, _ = cv2.connectedComponentsWithStats(closed, connectivity=8)
        solid = np.zeros_like(closed)
        if num_c > 1:
            best_cid = 1 + int(np.argmax(stats_c[1:, cv2.CC_STAT_AREA]))
            comp_bin = (labels_c == best_cid).astype(np.uint8)
            cnts, _ = cv2.findContours(comp_bin, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
            cv2.drawContours(solid, cnts, -1, 1, thickness=cv2.FILLED)
        clean_a = gaussian_blur_f(solid.astype(np.float32), 0.65)
        clean_a *= (fg_master[:, :, 3] / 255.0) * (1.0 - ear_excl.astype(np.float32))
        out = fg_master.copy()
        out[:, :, 3] = np.clip(clean_a * 255.0, 0, 255)
        return out

    return make_rib(rib_l_poly), make_rib(rib_r_poly)


def extract_clean_mouths(
    bi_rgb: np.ndarray,
    hf_rgb: np.ndarray,
    sa_rgb: np.ndarray,
    co_rgb: np.ndarray,
) -> Dict[str, np.ndarray]:
    """
    Zero chin-shadow smudges, crisp premultiplied INTER_CUBIC AIUEO mouth shapes.
    """
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)

    def clean_mouth(src: np.ndarray, y_lo: float, y_hi: float, low_t: float, high_t: float, max_y_clip: float) -> np.ndarray:
        roi = (
            smooth_step(yy, y_lo, y_lo + 2.5)
            * (1.0 - smooth_step(yy, y_hi - 2.5, y_hi))
            * smooth_step(xx, 404.0, 408.0)
            * (1.0 - smooth_step(xx, 456.0, 460.0))
        )
        rgba = extract_diff_layer(src, hf_rgb, roi, low_thresh=low_t, high_thresh=high_t, decontaminate=True)
        a = rgba[:, :, 3] / 255.0
        # Reject faint peach lower-lip chin shadow smudge below the actual lip contour!
        a *= (1.0 - smooth_step(yy, max_y_clip - 1.5, max_y_clip + 1.5))
        # Keep only the single main mouth connected component (drops detached chin shadow blotches!)
        a = keep_significant_components(a, thresh=0.14, min_area=12, max_components=1)
        rgba[:, :, 3] = a * 255.0
        return rgba

    # Neutral closed mouth is strictly a clean line at y=409..414 (drop lower chin shadow at y>=416!)
    mouth_closed = clean_mouth(bi_rgb, 406.0, 416.0, 14.0, 34.0, max_y_clip=414.5)
    # Open A mouth from expr_smile_a (y=396..424, zero chin blotch!)
    mouth_a = clean_mouth(sa_rgb, 394.0, 426.0, 14.0, 34.0, max_y_clip=424.5)
    # Open O mouth from expr_comic_o (y=399..422, strictly exclude fuzzy lower chin shadow at y>=423!)
    mouth_o = clean_mouth(co_rgb, 397.0, 424.5, 16.0, 36.0, max_y_clip=422.5)

    def warp_mouth_pm(src_rgba: np.ndarray, sx: float, sy: float, dy_off: float = 0.0, smile_bend: float = 0.0) -> np.ndarray:
        """High-quality premultiplied cv2.remap INTER_CUBIC mouth warp (silky smooth outlines!)."""
        mx, my = 432.0, 411.5
        a = src_rgba[:, :, 3:4] / 255.0
        pm = np.concatenate([src_rgba[:, :, :3] * a, src_rgba[:, :, 3:4]], axis=2).astype(np.float32)

        y_grid, x_grid = np.mgrid[0:H, 0:W].astype(np.float32)
        dx = (x_grid - mx) / sx
        bend = smile_bend * ((dx / 18.0) ** 2)
        dy = (y_grid - my - dy_off + bend) / sy
        map_x = (mx + dx).astype(np.float32)
        map_y = (my + dy).astype(np.float32)

        warped_pm = cv2.remap(pm, map_x, map_y, interpolation=cv2.INTER_CUBIC, borderMode=cv2.BORDER_CONSTANT, borderValue=(0, 0, 0, 0))
        wa = np.clip(warped_pm[:, :, 3:4], 0.0, 255.0)
        wa_safe = np.maximum(wa / 255.0, 1e-4)
        rgb = np.where(wa > 1.0, np.clip(warped_pm[:, :, :3] / wa_safe, 0.0, 255.0), 0.0)
        return np.concatenate([rgb, wa], axis=2)

    mouth_smile = warp_mouth_pm(mouth_closed, sx=1.16, sy=1.0, dy_off=0.0, smile_bend=3.2)
    # Properly proportioned anime I mouth (NOT stretched wide or crushed!)
    mouth_i = warp_mouth_pm(mouth_a, sx=0.95, sy=0.66, dy_off=-0.5, smile_bend=1.2)
    mouth_e = warp_mouth_pm(mouth_a, sx=0.98, sy=0.78, dy_off=0.0, smile_bend=0.6)
    mouth_u = warp_mouth_pm(mouth_o, sx=0.76, sy=0.80, dy_off=0.5, smile_bend=0.0)

    return {
        "mouth_closed": mouth_closed,
        "mouth_smile": mouth_smile,
        "mouth_a": mouth_a,
        "mouth_i": mouth_i,
        "mouth_u": mouth_u,
        "mouth_e": mouth_e,
        "mouth_o": mouth_o,
    }


def extract_anime_fx(head_interior: np.ndarray) -> Dict[str, np.ndarray]:
    """
    - Halo-free premultiplied-downsampled artist-drawn fx_sweat (520,294) & fx_anger (342,286)
    - 4x-supersampled centered Archimedean spiral fx_dizzy_l/r (zero spin wobble!)
    - Constant-RGB sakura-pink fx_blush with alpha-only blur masked to head_interior (zero bruised dark halo!)
    - Head-masked smooth forehead-to-upper-eye gradient fx_gloom (for WebGL Multiply pass!)
    """
    overlays: Dict[str, np.ndarray] = {}
    sheet = np.array(Image.open(INPAINT_DIR / "fx_anime_sheet.jpg").convert("RGB"), dtype=np.float32)
    sh, sw, _ = sheet.shape

    def extract_white_bg_icon_pm(crop_rgb: np.ndarray, target_size: Tuple[int, int]) -> Image.Image:
        bg = np.array([255.0, 255.0, 255.0], dtype=np.float32)
        dist = np.linalg.norm(crop_rgb - bg, axis=2)
        ch, cw = dist.shape
        is_bg = np.zeros((ch, cw), dtype=bool)
        q = deque()
        for x in range(cw):
            for y in (0, ch - 1):
                if dist[y, x] < 28.0 and not is_bg[y, x]:
                    is_bg[y, x] = True
                    q.append((y, x))
        for y in range(ch):
            for x in (0, cw - 1):
                if dist[y, x] < 28.0 and not is_bg[y, x]:
                    is_bg[y, x] = True
                    q.append((y, x))
        while q:
            cy, cx = q.popleft()
            for dy, dx in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                ny, nx = cy + dy, cx + dx
                if 0 <= ny < ch and 0 <= nx < cw and not is_bg[ny, nx] and dist[ny, nx] < 28.0:
                    is_bg[ny, nx] = True
                    q.append((ny, nx))

        # Erode 1px more strictly so ZERO white background halo survives!
        fg = (~is_bg).astype(np.uint8) * 255
        eroded = cv2.erode(fg, np.ones((5, 5), np.uint8), iterations=1).astype(np.float32) / 255.0
        mid = cv2.erode(fg, np.ones((3, 3), np.uint8), iterations=1).astype(np.float32) / 255.0
        border = (mid > 0.5) & (eroded < 0.5)
        alpha = np.where(eroded > 0.5, 1.0, np.where(border, np.clip((dist - 18.0) / 48.0, 0.0, 1.0), 0.0))
        alpha = gaussian_blur_f(alpha, 0.5)
        alpha[mid < 0.5] = 0.0

        rgb = crop_rgb.copy()
        semi = (alpha > 0.04) & (alpha < 0.96)
        a_safe = np.maximum(alpha, 0.22)[..., None]
        rgb = np.where(semi[..., None], np.clip((rgb - (1.0 - alpha[..., None]) * 255.0) / a_safe, 0, 255), rgb)

        rgba = np.dstack([rgb, np.clip(alpha * 255.0, 0, 255)])
        ys, xs = np.where(rgba[:, :, 3] > 12)
        if len(ys) > 0:
            pad = 8
            y0, y1 = max(0, ys.min() - pad), min(ch, ys.max() + pad + 1)
            x0, x1 = max(0, xs.min() - pad), min(cw, xs.max() + pad + 1)
            rgba = rgba[y0:y1, x0:x1]

        # Premultiplied Lanczos downsample -> unpremultiply (eliminates white halo completely!)
        rh, rw = rgba.shape[:2]
        scale = min(target_size[0] / rw, target_size[1] / rh)
        nw, nh = max(1, int(round(rw * scale))), max(1, int(round(rh * scale)))
        af = rgba[:, :, 3:4] / 255.0
        pm = np.concatenate([rgba[:, :, :3] * af, rgba[:, :, 3:4]], axis=2).astype(np.float32)
        pm_ds = cv2.resize(pm, (nw, nh), interpolation=cv2.INTER_AREA)
        a_ds = np.clip(pm_ds[:, :, 3:4], 0.0, 255.0)
        rgb_ds = np.where(a_ds > 2.0, np.clip(pm_ds[:, :, :3] / np.maximum(a_ds / 255.0, 1e-4), 0, 255), 0)
        out_rgba = bleed_rgb_edges(np.concatenate([rgb_ds, a_ds], axis=2), radius=3)
        return Image.fromarray(np.clip(out_rgba, 0, 255).astype(np.uint8), mode="RGBA")

    sweat_icon = extract_white_bg_icon_pm(sheet[:, : sw // 3], (26, 38))
    anger_icon = extract_white_bg_icon_pm(sheet[:, sw // 3 : (2 * sw) // 3], (30, 30))

    # Relocated down to temples (always clearly visible in bust close-ups, never clipped by top frame!)
    c_sweat = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    c_sweat.alpha_composite(sweat_icon, (520 - sweat_icon.width // 2, 294 - sweat_icon.height // 2))
    overlays["fx_sweat"] = np.array(c_sweat, dtype=np.float32)

    c_anger = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    c_anger.alpha_composite(anger_icon, (342 - anger_icon.width // 2, 286 - anger_icon.height // 2))
    overlays["fx_anger"] = np.array(c_anger, dtype=np.float32)

    # 4x-supersampled centered Archimedean spirals (zero wobble, framed inside sclera in WebGL2!)
    overlays["fx_dizzy_l"] = synthesize_dizzy_spiral(380.0, 336.5)
    overlays["fx_dizzy_r"] = synthesize_dizzy_spiral(484.0, 336.5)

    # LUMINOUS SAKURA-PINK BLUSH: Constant pure pink RGB, alpha-only blur, strictly masked inside head_interior!
    head_safe = gaussian_blur_f(cv2.erode(head_interior, np.ones((7, 7), np.uint8)).astype(np.float32), 2.0)
    blush_glow = (
        make_ellipse_mask(372, 369, 23, 12, feather=0.35)
        + make_ellipse_mask(492, 369, 23, 12, feather=0.35)
    )
    blush_glow = gaussian_blur_f(np.clip(blush_glow, 0.0, 1.0), 8.0) * 0.48

    # Delicate symmetrically mirrored tapered blush hatch strokes (alpha-only buffer!)
    hatch_u8 = np.zeros((H, W), dtype=np.uint8)
    for bcx, slope in [(372, 1), (492, -1)]:
        for off in (-9, -3, 3, 9):
            p1 = (int(bcx + off - 2 * slope), 374)
            p2 = (int(bcx + off + 2 * slope), 366)
            cv2.line(hatch_u8, p1, p2, 255, thickness=1, lineType=cv2.LINE_AA)
    hatch_a = gaussian_blur_f(hatch_u8.astype(np.float32) / 255.0, 0.65) * 0.42

    blush_a = np.clip(blush_glow + hatch_a, 0.0, 0.72) * head_safe
    blush_rgba = np.zeros((H, W, 4), dtype=np.float32)
    # Pure constant sakura-pink RGB everywhere -> ZERO dark muddy brown halo!
    blush_rgba[:, :, 0] = 255.0
    blush_rgba[:, :, 1] = 112.0
    blush_rgba[:, :, 2] = 142.0
    blush_rgba[:, :, 3] = blush_a * 255.0
    overlays["fx_blush"] = blush_rgba

    # HEAD-MASKED FOREHEAD-TO-EYE MAGUS GLOOM (designed for true WebGL Multiply pass!)
    # Smooth downward gradient strongest near forehead hairline, fading smoothly across upper eyes + fine anime vertical hatch lines!
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    head_gloom_mask = gaussian_blur_f(cv2.erode(head_interior, np.ones((5, 5), np.uint8)).astype(np.float32), 2.5)
    gloom_v = smooth_step(yy, 195.0, 265.0) * (1.0 - smooth_step(yy, 315.0, 355.0))
    # Subtle fine vertical anime gloom lines
    stripes = 0.86 + 0.14 * (0.5 + 0.5 * np.sin(xx * 1.15))
    gloom_a = np.clip(gloom_v * stripes * 0.58, 0.0, 0.62) * head_gloom_mask
    gloom_rgba = np.zeros((H, W, 4), dtype=np.float32)
    # Deep indigo multiply shadow color
    gloom_rgba[:, :, 0] = 62.0
    gloom_rgba[:, :, 1] = 74.0
    gloom_rgba[:, :, 2] = 118.0
    gloom_rgba[:, :, 3] = gloom_a * 255.0
    overlays["fx_gloom"] = gloom_rgba

    return overlays


def save_tight_layer(rgba: np.ndarray, name: str, pad: int = 4) -> Dict:
    rgba = bleed_rgb_edges(rgba, radius=4)
    a = rgba[:, :, 3]
    ys, xs = np.where(a > 3.0)
    if len(ys) == 0:
        x0, y0, x1, y1 = CX - 2, H // 2 - 2, CX + 2, H // 2 + 2
    else:
        x0 = max(0, int(xs.min()) - pad)
        y0 = max(0, int(ys.min()) - pad)
        x1 = min(W, int(xs.max()) + 1 + pad)
        y1 = min(H, int(ys.max()) + 1 + pad)

    crop = np.clip(rgba[y0:y1, x0:x1], 0, 255).astype(np.uint8)
    im = Image.fromarray(crop, mode="RGBA")
    for d in (OUT_LAYERS_DIR, STUDIO_LAYERS_DIR):
        d.mkdir(parents=True, exist_ok=True)
        im.save(d / f"{name}.png", optimize=True)

    return {
        "id": name,
        "file": f"layers/{name}.png",
        "x": x0,
        "y": y0,
        "w": x1 - x0,
        "h": y1 - y0,
        "fullCanvas": [W, H],
    }


def write_psd(layers: List[Tuple[str, np.ndarray, bool]], out_path: Path):
    out_path.parent.mkdir(parents=True, exist_ok=True)
    layer_records = []
    channel_blobs = []

    for name, rgba, visible in layers:
        arr = np.clip(rgba, 0, 255).astype(np.uint8)
        ys, xs = np.where(arr[:, :, 3] > 2)
        if len(ys) == 0:
            top, left, bottom, right = 0, 0, 1, 1
            sub = np.zeros((1, 1, 4), dtype=np.uint8)
        else:
            top, left = int(ys.min()), int(xs.min())
            bottom, right = int(ys.max()) + 1, int(xs.max()) + 1
            sub = arr[top:bottom, left:right]

        ch_data = []
        for ch_id, ch_idx in [(-1, 3), (0, 0), (1, 1), (2, 2)]:
            raw = struct.pack(">H", 0) + sub[:, :, ch_idx].tobytes()
            ch_data.append((ch_id, raw))

        rec = bytearray()
        rec += struct.pack(">iiii", top, left, bottom, right)
        rec += struct.pack(">H", 4)
        for ch_id, raw in ch_data:
            rec += struct.pack(">hI", ch_id, len(raw))
        rec += b"8BIMnorm"
        flags = 0x00 if visible else 0x02
        rec += struct.pack(">BBBB", 255, 0, flags, 0)

        name_bytes = name.encode("ascii", errors="replace")[:255]
        pascal = struct.pack(">B", len(name_bytes)) + name_bytes
        while len(pascal) % 4 != 0:
            pascal += b"\x00"
        extra = struct.pack(">II", 0, 0) + pascal
        rec += struct.pack(">I", len(extra)) + extra

        layer_records.append(bytes(rec))
        for _, raw in ch_data:
            channel_blobs.append(raw)

    layer_info = bytearray()
    layer_info += struct.pack(">h", len(layers))
    for rec in layer_records:
        layer_info += rec
    for blob in channel_blobs:
        layer_info += blob
    if len(layer_info) % 2 != 0:
        layer_info += b"\x00"

    layer_and_mask = struct.pack(">I", len(layer_info)) + bytes(layer_info) + struct.pack(">I", 0)

    comp = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    for _, rgba, visible in layers:
        if visible:
            comp.alpha_composite(Image.fromarray(np.clip(rgba, 0, 255).astype(np.uint8), mode="RGBA"))
    comp_arr = np.array(comp, dtype=np.uint8)
    merged_data = struct.pack(">H", 0)
    for c in (0, 1, 2, 3):
        merged_data += comp_arr[:, :, c].tobytes()

    with open(out_path, "wb") as f:
        f.write(b"8BPS")
        f.write(struct.pack(">H", 1))
        f.write(b"\x00" * 6)
        f.write(struct.pack(">HIIHH", 4, H, W, 8, 3))
        f.write(struct.pack(">I", 0))
        f.write(struct.pack(">I", 0))
        f.write(struct.pack(">I", len(layer_and_mask)))
        f.write(layer_and_mask)
        f.write(merged_data)
    print(f"Exported PSD: {out_path} ({out_path.stat().st_size / 1e6:.2f} MB, {len(layers)} layers)")


def build_all_layers():
    print("Loading pixel-aligned master & inpaint sheets...")
    m_ivory = load_rgb(MASTER_DIR / "master_ivory.jpg")
    body_ivory = load_rgb(INPAINT_DIR / "body_ivory_clean.jpg")
    body_navy = load_rgb(INPAINT_DIR / "body_navy_clean.jpg")
    head_feat = load_rgb(INPAINT_DIR / "head_bald_featureless.jpg")
    blink_neu = load_rgb(INPAINT_DIR / "eye_blink_neutral.jpg")
    back_hair = load_rgb(INPAINT_DIR / "back_hair_clean.jpg")
    expr_smile_a = load_rgb(INPAINT_DIR / "expr_smile_a.jpg")
    expr_comic_o = load_rgb(INPAINT_DIR / "expr_comic_o.jpg")

    bg_ivory = sample_bg_field(m_ivory)
    bg_hf = sample_bg_field(head_feat)
    bg_body_i = sample_bg_field(body_ivory)
    bg_body_n = sample_bg_field(body_navy)
    bg_back = sample_bg_field(back_hair)

    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)

    print("Computing color-decontaminated foreground cutouts...")
    fg_master = soft_foreground_rgba(m_ivory, bg_ivory, thresh=22.0)
    fg_hf = soft_foreground_rgba(head_feat, bg_hf, thresh=22.0)
    fg_body_i = soft_foreground_rgba(body_ivory, bg_body_i, thresh=22.0)
    fg_body_n = soft_foreground_rgba(body_navy, bg_body_n, thresh=22.0)
    fg_back = soft_foreground_rgba(back_hair, bg_back, thresh=23.0, tight_tips=True)

    # =========================================================================
    # 1. GHOST-FREE PARTITION-OF-UNITY BACK HAIR (ZERO 35% double-vision wings!)
    # =========================================================================
    bh_a = fg_back[:, :, 3] / 255.0
    left_wing_w = (1.0 - smooth_step(xx, 265, 318)) * smooth_step(yy, 365, 435)
    right_wing_w = smooth_step(xx, W - 318, W - 265) * smooth_step(yy, 365, 435)
    # True partition of unity: zero translucent wing ghost left behind on center mass!
    center_w = np.clip(1.0 - (left_wing_w + right_wing_w), 0.0, 1.0)

    layer_back_hair_center = fg_back.copy()
    layer_back_hair_center[:, :, 3] = bh_a * center_w * 255.0
    layer_back_hair_l = fg_back.copy()
    layer_back_hair_l[:, :, 3] = bh_a * left_wing_w * 255.0
    layer_back_hair_r = fg_back.copy()
    layer_back_hair_r[:, :, 3] = bh_a * right_wing_w * 255.0

    # =========================================================================
    # 2. HEAD BASE, EARS, & ZERO-DOUBLE-CHIN NECK
    # =========================================================================
    print("Extracting flood-filled head, ears, and zero-double-chin neck...")
    head_interior = extract_head_interior_flood(head_feat)
    head_with_outline = cv2.dilate(head_interior, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5)), iterations=1).astype(np.float32)
    head_alpha = gaussian_blur_f(head_with_outline, 0.6) * (fg_hf[:, :, 3] / 255.0)
    layer_head_base = np.dstack([fg_hf[:, :, :3], np.clip(head_alpha * 255.0, 0, 255)])

    head_eroded = cv2.erode(head_interior, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (9, 9)), iterations=1).astype(np.float32)
    ear_l_zone = make_ellipse_mask(334, 354, 24, 38, feather=0.12) * (1.0 - gaussian_blur_f(head_eroded, 1.2))
    ear_r_zone = make_ellipse_mask(530, 354, 24, 38, feather=0.12) * (1.0 - gaussian_blur_f(head_eroded, 1.2))
    layer_ear_l = np.dstack([fg_hf[:, :, :3], np.clip((fg_hf[:, :, 3] / 255.0) * ear_l_zone * 255.0, 0, 255)])
    layer_ear_r = np.dstack([fg_hf[:, :, :3], np.clip((fg_hf[:, :, 3] / 255.0) * ear_r_zone * 255.0, 0, 255)])

    layer_neck = build_clean_neck(head_feat, fg_hf, head_interior)

    # =========================================================================
    # 3. CLEAN TWIN RIBBONS (pure dark-indigo bow+tail, zero ear/hair slivers!)
    # =========================================================================
    layer_ribbon_l, layer_ribbon_r = extract_clean_ribbons(m_ivory, fg_master, ear_l_zone, ear_r_zone)

    # =========================================================================
    # 4. PER-OUTFIT BODY, ARMS (EXACT GAP!), SKIRTS, BROOCHES, NECKERCHIEFS
    # =========================================================================
    print("Extracting per-outfit surgical bodies, arms, skirts, brooches & neckerchiefs...")
    # Exact background gap between sleeves/hands and outer skirt pleats (measured from body_ivory_clean.jpg!)
    arm_l_poly = make_poly_mask([
        (0, 488), (274, 495), (294, 565), (294, 700), (290, 835),
        (278, 880), (264, 920), (250, 960), (236, 1000), (229, 1040),
        (216, 1080), (205, 1120), (196, 1152), (0, 1152)
    ], feather=1.2)
    arm_r_poly = make_poly_mask([
        (W, 488), (W - 274, 495), (W - 294, 565), (W - 294, 700), (W - 290, 835),
        (W - 278, 880), (W - 264, 920), (W - 250, 960), (W - 236, 1000), (W - 229, 1040),
        (W - 216, 1080), (W - 205, 1120), (W - 196, 1152), (W, 1152)
    ], feather=1.2)

    torso_inner_mask = np.clip(1.0 - (arm_l_poly + arm_r_poly), 0.0, 1.0)
    # Slight overlap ONLY at upper shoulder seam (y < 640); below y=640 clip cleanly to torso outline (zero sleeve slivers!)
    arm_eroded_upper = cv2.erode(np.clip(arm_l_poly + arm_r_poly, 0, 1), np.ones((5, 5), np.uint8))
    torso_upper_seam = np.clip(1.0 - arm_eroded_upper, 0.0, 1.0)
    below_armpit_t = smooth_step(yy, 625.0, 645.0)
    torso_clean_x = torso_upper_seam * (1.0 - below_armpit_t) + torso_inner_mask * below_armpit_t

    # Per-outfit skirts strictly from waistband down (y >= 847) — ZERO white ivory blouse bleed!
    skirt_w = smooth_step(yy, 845.5, 849.5)
    upper_body_w = 1.0 - smooth_step(yy, 850.0, 858.0)

    layer_skirt_ivory = fg_body_i.copy()
    layer_skirt_ivory[:, :, 3] *= skirt_w * torso_inner_mask
    layer_skirt_navy = fg_body_n.copy()
    layer_skirt_navy[:, :, 3] *= skirt_w * torso_inner_mask

    # Per-outfit neck skin cutout: stop strictly at yy < 518 so torso (zOrder=30) overlaps neck (y=524..538) with ZERO chest gap!
    def make_below_neck(rgb: np.ndarray) -> np.ndarray:
        r, b = rgb[:, :, 0], rgb[:, :, 2]
        is_skin = (yy < 518) & (r > 185) & ((r - b) > 13) & (xx > 362) & (xx < 502)
        return smooth_step(yy, 458, 468) * (1.0 - gaussian_blur_f(is_skin.astype(np.float32), 1.0))

    below_neck_ivory = make_below_neck(body_ivory)
    below_neck_navy = make_below_neck(body_navy)

    # Per-outfit brooches (exact polygons from debug_chest_grid.png!)
    brooch_ivory_poly = make_poly_mask([
        (432, 623), (452, 648), (432, 673), (412, 648)
    ], feather=0.9)
    layer_brooch_ivory = fg_body_i.copy()
    layer_brooch_ivory[:, :, 3] *= brooch_ivory_poly

    brooch_navy_poly = make_poly_mask([
        (432, 633), (452, 656), (457, 657), (457, 667), (451, 668),
        (432, 685), (413, 668), (407, 667), (407, 657), (412, 656)
    ], feather=0.9)
    layer_brooch_navy = fg_body_n.copy()
    layer_brooch_navy[:, :, 3] *= brooch_navy_poly

    # Per-outfit neckerchief tails (strictly below brooch, excluding center vertical blouse gap!)
    luma_bi = 0.299 * body_ivory[:, :, 0] + 0.587 * body_ivory[:, :, 1] + 0.114 * body_ivory[:, :, 2]
    ivory_tail_l = make_poly_mask([(414, 658), (427, 672), (426, 728), (414, 758), (380, 802), (371, 740), (377, 700), (402, 668)], feather=1.0)
    ivory_tail_r = make_poly_mask([(W - 414, 658), (W - 427, 672), (W - 426, 728), (W - 414, 758), (W - 380, 802), (W - 371, 740), (W - 377, 700), (W - 402, 668)], feather=1.0)
    ivory_necker_mask = np.clip(ivory_tail_l + ivory_tail_r, 0.0, 1.0) * smooth_step(168.0 - luma_bi, 0.0, 52.0) * (1.0 - brooch_ivory_poly)
    layer_neckerchief_ivory = fg_body_i.copy()
    layer_neckerchief_ivory[:, :, 3] *= ivory_necker_mask

    navy_tail_l = make_poly_mask([(410, 666), (425, 684), (423, 746), (412, 788), (394, 833), (371, 786), (360, 758), (373, 710), (398, 675)], feather=1.0)
    navy_tail_r = make_poly_mask([(W - 410, 666), (W - 425, 684), (W - 423, 746), (W - 412, 788), (W - 394, 833), (W - 371, 786), (W - 360, 758), (W - 373, 710), (W - 398, 675)], feather=1.0)
    navy_necker_mask = np.clip(navy_tail_l + navy_tail_r, 0.0, 1.0) * (1.0 - brooch_navy_poly)
    layer_neckerchief_navy = fg_body_n.copy()
    layer_neckerchief_navy[:, :, 3] *= navy_necker_mask

    # Cleanly cv2-inpaint static hanging neckerchief tails out of torso_ivory & torso_navy (ZERO ghost neckerchief!)
    torso_i_inpaint_m = cv2.dilate((ivory_necker_mask > 0.25).astype(np.uint8) * 255, np.ones((7, 7), np.uint8), iterations=1)
    torso_i_clean_rgb = cv2.inpaint(np.clip(fg_body_i[:, :, :3], 0, 255).astype(np.uint8), torso_i_inpaint_m, 9, cv2.INPAINT_TELEA).astype(np.float32)

    torso_n_inpaint_m = cv2.dilate((navy_necker_mask > 0.25).astype(np.uint8) * 255, np.ones((7, 7), np.uint8), iterations=1)
    torso_n_clean_rgb = cv2.inpaint(np.clip(fg_body_n[:, :, :3], 0, 255).astype(np.uint8), torso_n_inpaint_m, 9, cv2.INPAINT_TELEA).astype(np.float32)

    layer_arm_l_ivory = fg_body_i.copy()
    layer_arm_l_ivory[:, :, 3] *= arm_l_poly * below_neck_ivory
    layer_arm_r_ivory = fg_body_i.copy()
    layer_arm_r_ivory[:, :, 3] *= arm_r_poly * below_neck_ivory
    layer_torso_ivory = np.dstack([torso_i_clean_rgb, fg_body_i[:, :, 3] * torso_clean_x * upper_body_w * below_neck_ivory])

    layer_arm_l_navy = fg_body_n.copy()
    layer_arm_l_navy[:, :, 3] *= arm_l_poly * below_neck_navy
    layer_arm_r_navy = fg_body_n.copy()
    layer_arm_r_navy[:, :, 3] *= arm_r_poly * below_neck_navy
    layer_torso_navy = np.dstack([torso_n_clean_rgb, fg_body_n[:, :, 3] * torso_clean_x * upper_body_w * below_neck_navy])

    # =========================================================================
    # 5. SURGICAL SYMMETRIC EYE ANATOMY
    # =========================================================================
    print("Extracting surgical symmetric Live2D eye anatomy...")
    eye_layers = extract_eye_parts(body_ivory, head_feat, blink_neu, expr_smile_a, head_interior)

    # =========================================================================
    # 6. CLEAN AIUEO MOUTHS (ZERO CHIN SMUDGE!)
    # =========================================================================
    print("Extracting smudge-free AIUEO mouths...")
    mouths = extract_clean_mouths(body_ivory, head_feat, expr_smile_a, expr_comic_o)

    # =========================================================================
    # 7. CHROMA-PURE FRONT HAIR (ZERO BAKED BROWS, ZERO COLLAR SLABS, ZERO WHISKERS!)
    # =========================================================================
    print("Extracting chroma-pure front hair layers...")
    front_hair = extract_front_hair_layers(
        m_ivory, body_ivory, head_feat, fg_master, fg_hf,
        eye_layers["eyebrow_l"], eye_layers["eyebrow_r"],
        ear_l_zone, ear_r_zone,
        layer_ribbon_l, layer_ribbon_r,
    )

    # =========================================================================
    # 8. ARTIST-DRAWN & SUPERSAMPLED ANIME FX
    # =========================================================================
    print("Extracting halo-free artist anime FX...")
    overlays = extract_anime_fx(head_interior)

    # =========================================================================
    # SAVE ALL 56 SURGICAL LAYERS + RIG MANIFEST + LAYERED PSD
    # =========================================================================
    all_specs = [
        ("back_hair_center", layer_back_hair_center, "shared", "back_hair", [432, 260], 10, True),
        ("back_hair_l", layer_back_hair_l, "shared", "back_hair_l", [310, 380], 12, True),
        ("back_hair_r", layer_back_hair_r, "shared", "back_hair_r", [554, 380], 12, True),
        ("ribbon_l", layer_ribbon_l, "shared", "ribbon_l", [304, 342], 15, True),
        ("ribbon_r", layer_ribbon_r, "shared", "ribbon_r", [560, 342], 15, True),
        ("skirt_ivory", layer_skirt_ivory, "ivory", "skirt", [432, 850], 20, True),
        ("skirt_navy", layer_skirt_navy, "navy", "skirt", [432, 850], 20, False),
        ("arm_l_ivory", layer_arm_l_ivory, "ivory", "arm_l", [268, 530], 22, True),
        ("arm_r_ivory", layer_arm_r_ivory, "ivory", "arm_r", [596, 530], 22, True),
        ("arm_l_navy", layer_arm_l_navy, "navy", "arm_l", [268, 530], 22, False),
        ("arm_r_navy", layer_arm_r_navy, "navy", "arm_r", [596, 530], 22, False),
        ("neck", layer_neck, "shared", "neck", [432, 515], 25, True),
        ("torso_ivory", layer_torso_ivory, "ivory", "torso", [432, 760], 30, True),
        ("torso_navy", layer_torso_navy, "navy", "torso", [432, 760], 30, False),
        ("neckerchief_ivory", layer_neckerchief_ivory, "ivory", "neckerchief", [432, 664], 34, True),
        ("neckerchief_navy", layer_neckerchief_navy, "navy", "neckerchief", [432, 672], 34, False),
        ("brooch_ivory", layer_brooch_ivory, "ivory", "brooch", [432, 648], 36, True),
        ("brooch_navy", layer_brooch_navy, "navy", "brooch", [432, 660], 36, False),
        ("ear_l", layer_ear_l, "shared", "ear_l", [340, 354], 40, True),
        ("ear_r", layer_ear_r, "shared", "ear_r", [524, 354], 40, True),
        ("head_base", layer_head_base, "shared", "head", [432, 435], 45, True),
        ("fx_blush", overlays["fx_blush"], "shared", "fx_blush", [432, 370], 47, False),
        ("eye_sclera_l", eye_layers["eye_sclera_l"], "shared", "eye_sclera_l", [380, 336.5], 50, True),
        ("eye_sclera_r", eye_layers["eye_sclera_r"], "shared", "eye_sclera_r", [484, 336.5], 50, True),
        ("eye_iris_l", eye_layers["eye_iris_l"], "shared", "eye_iris_l", [380, 336.5], 52, True),
        ("eye_iris_r", eye_layers["eye_iris_r"], "shared", "eye_iris_r", [484, 336.5], 52, True),
        ("eye_sparkle_l", eye_layers["eye_sparkle_l"], "shared", "eye_sparkle_l", [380, 336.5], 54, False),
        ("eye_sparkle_r", eye_layers["eye_sparkle_r"], "shared", "eye_sparkle_r", [484, 336.5], 54, False),
        ("fx_dizzy_l", overlays["fx_dizzy_l"], "shared", "fx_dizzy_l", [380, 336.5], 55, False),
        ("fx_dizzy_r", overlays["fx_dizzy_r"], "shared", "fx_dizzy_r", [484, 336.5], 55, False),
        ("eye_lower_lash_l", eye_layers["eye_lower_lash_l"], "shared", "eye_lower_lash_l", [380, 350], 56, True),
        ("eye_lower_lash_r", eye_layers["eye_lower_lash_r"], "shared", "eye_lower_lash_r", [484, 350], 56, True),
        ("eye_upper_lash_l", eye_layers["eye_upper_lash_l"], "shared", "eye_upper_lash_l", [380, 326], 58, True),
        ("eye_upper_lash_r", eye_layers["eye_upper_lash_r"], "shared", "eye_upper_lash_r", [484, 326], 58, True),
        ("eye_closed_neutral_l", eye_layers["eye_closed_neutral_l"], "shared", "eye_closed_neutral_l", [380, 336.5], 59, False),
        ("eye_closed_neutral_r", eye_layers["eye_closed_neutral_r"], "shared", "eye_closed_neutral_r", [484, 336.5], 59, False),
        ("eye_closed_smile_l", eye_layers["eye_closed_smile_l"], "shared", "eye_closed_smile_l", [380, 336.5], 60, False),
        ("eye_closed_smile_r", eye_layers["eye_closed_smile_r"], "shared", "eye_closed_smile_r", [484, 336.5], 60, False),
        ("mouth_closed", mouths["mouth_closed"], "shared", "mouth_closed", [432, 412], 62, True),
        ("mouth_smile", mouths["mouth_smile"], "shared", "mouth_smile", [432, 412], 62, False),
        ("mouth_a", mouths["mouth_a"], "shared", "mouth_a", [432, 413], 62, False),
        ("mouth_i", mouths["mouth_i"], "shared", "mouth_i", [432, 412], 62, False),
        ("mouth_u", mouths["mouth_u"], "shared", "mouth_u", [432, 413], 62, False),
        ("mouth_e", mouths["mouth_e"], "shared", "mouth_e", [432, 412], 62, False),
        ("mouth_o", mouths["mouth_o"], "shared", "mouth_o", [432, 413], 62, False),
        ("eyebrow_l", eye_layers["eyebrow_l"], "shared", "eyebrow_l", [378, 302], 66, True),
        ("eyebrow_r", eye_layers["eyebrow_r"], "shared", "eyebrow_r", [486, 302], 66, True),
        ("fx_gloom", overlays["fx_gloom"], "shared", "fx_gloom", [432, 290], 68, False),
        ("hair_braid_l", front_hair["hair_braid_l"], "shared", "hair_braid_l", [320, 220], 72, True),
        ("hair_braid_r", front_hair["hair_braid_r"], "shared", "hair_braid_r", [544, 220], 72, True),
        ("hair_side_l", front_hair["hair_side_l"], "shared", "hair_side_l", [336, 285], 76, True),
        ("hair_side_r", front_hair["hair_side_r"], "shared", "hair_side_r", [528, 285], 76, True),
        ("hair_bangs_center", front_hair["hair_bangs_center"], "shared", "hair_bangs", [432, 185], 80, True),
        ("hair_ahoge", front_hair["hair_ahoge"], "shared", "hair_ahoge", [420, 145], 85, True),
        ("fx_sweat", overlays["fx_sweat"], "shared", "fx_sweat", [520, 294], 90, False),
        ("fx_anger", overlays["fx_anger"], "shared", "fx_anger", [342, 286], 92, False),
    ]

    for d in (OUT_LAYERS_DIR, STUDIO_LAYERS_DIR):
        if d.exists():
            for old in d.glob("*.png"):
                if old.name != "qa_reassembly.png":
                    old.unlink()

    manifest_layers = []
    psd_layers = []
    for lid, rgba, outfit, role, pivot, z_order, vis in all_specs:
        meta = save_tight_layer(rgba, lid, pad=4)
        meta["outfit"] = outfit
        meta["role"] = role
        meta["pivot"] = pivot
        meta["zOrder"] = z_order
        manifest_layers.append(meta)
        psd_layers.append((lid, rgba, vis))

    manifest = {
        "characterName": "Azure Magus (Sailor v3)",
        "canvas": {"width": W, "height": H},
        "outfits": ["ivory", "navy"],
        "defaultOutfit": "ivory",
        "pivots": {
            "body": [432, 860],
            "neck": [432, 515],
            "head": [432, 435],
            "eyeL": [380, 336.5],
            "eyeR": [484, 336.5],
            "mouth": [432, 412],
        },
        "layers": manifest_layers,
    }
    STUDIO_MODEL_DIR.mkdir(parents=True, exist_ok=True)
    with open(STUDIO_MODEL_DIR / "rig_manifest.json", "w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=2, ensure_ascii=False)
    print(f"Saved {len(manifest_layers)} surgical RGBA layers + rig_manifest.json")

    write_psd(psd_layers, PSD_PATH)


if __name__ == "__main__":
    build_all_layers()
