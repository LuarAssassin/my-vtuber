"""
Multi-Segment High-Resolution Visual QA Capture Suite for Specialist Subagent Inspection.
Captures 4 detailed multi-panel contact sheets directly from the live WebGL2 Studio canvas:
1. qa_seg_eyes_blink.png   (6 zoomed close-ups: open, half-blink, crossfade-0.18, calm closed, smile closed, extreme gaze)
2. qa_seg_head_hair.png    (6 zoomed close-ups: yaw-L, yaw-R, pitch-up, pitch-down, navy+sweat+squint repro, transparent dark check)
3. qa_seg_mouth_fx.png     (6 zoomed close-ups: neutral, A+blush, I+smile, O+sparkle, dizzy+sweat, gloom+anger)
4. qa_seg_full_studio.png  (4 full-frame 16:9 shots: 3D ivory, 3D navy smile, transparent alpha check, bust zoom)
"""
import base64
import io
import sys
from pathlib import Path

from PIL import Image, ImageDraw
from playwright.sync_api import sync_playwright

ROOT = Path(r"D:\my-vtuber")
QA_DIR = ROOT / "assets" / "qa"
QA_DIR.mkdir(parents=True, exist_ok=True)

URL = "http://127.0.0.1:5176/?obs=1&bg=studio3d_still&desk=0"


def make_grid(panels: list[tuple[str, Image.Image]], cols: int, tile_w: int, tile_h: int) -> Image.Image:
    rows = (len(panels) + cols - 1) // cols
    out = Image.new("RGB", (cols * tile_w, rows * tile_h), (12, 16, 26))
    draw = ImageDraw.Draw(out)
    for idx, (label, im) in enumerate(panels):
        r, c = divmod(idx, cols)
        resized = im.convert("RGB").resize((tile_w, tile_h), Image.Resampling.LANCZOS)
        ox, oy = c * tile_w, r * tile_h
        out.paste(resized, (ox, oy))
        # Crisp dark label bar at top-left
        draw.rectangle([ox + 4, oy + 4, ox + min(tile_w - 8, 8 + len(label) * 7), oy + 24], fill=(10, 14, 24))
        draw.text((ox + 8, oy + 8), label, fill=(240, 248, 255))
        draw.rectangle([ox, oy, ox + tile_w - 1, oy + tile_h - 1], outline=(55, 70, 95), width=1)
    return out


def capture_stage_png(page) -> Image.Image:
    data_url = page.evaluate("() => document.getElementById('compositeCanvas').toDataURL('image/png')")
    raw = base64.b64decode(data_url.split(",", 1)[1])
    im = Image.open(io.BytesIO(raw)).convert("RGBA")
    if im.size != (1280, 720):
        im = im.resize((1280, 720), Image.Resampling.LANCZOS)
    return im


def composite_checker(im: Image.Image) -> Image.Image:
    """Composite RGBA onto dark/magenta contrast checkerboard to reveal ANY alpha halo/fringe."""
    w, h = im.size
    bg = Image.new("RGBA", (w, h), (22, 26, 38, 255))
    d = ImageDraw.Draw(bg)
    step = 16
    for y in range(0, h, step):
        for x in range(0, w, step):
            if ((x // step) + (y // step)) % 2 == 0:
                d.rectangle([x, y, x + step - 1, y + step - 1], fill=(38, 44, 62, 255))
    bg.alpha_composite(im)
    return bg.convert("RGB")


def run_capture(port: int = 5176):
    url = f"http://127.0.0.1:{port}/?obs=1&bg=studio3d_still&desk=0"
    console_errors = []
    page_errors = []

    with sync_playwright() as p:
        browser = p.chromium.launch(
            headless=True,
            args=[
                "--use-gl=angle",
                "--use-angle=swiftshader",
                "--enable-unsafe-swiftshader",
                "--enable-webgl",
                "--ignore-gpu-blocklist",
            ],
        )
        page = browser.new_page(viewport={"width": 1280, "height": 720})
        page.on("console", lambda m: console_errors.append(m.text) if m.type == "error" else None)
        page.on("pageerror", lambda e: page_errors.append(str(e)))
        page.goto(url, wait_until="networkidle")
        page.wait_for_function(
            "() => window.__vtuberStudio && window.__vtuberStudio.getLayerCount() >= 50",
            timeout=20000,
        )
        page.wait_for_timeout(400)
        layer_count = page.evaluate("() => window.__vtuberStudio.getLayerCount()")

        def snap_face(overrides: dict, opts: dict | None = None, checker: bool = False) -> Image.Image:
            merged_opts = {"outfit": "ivory", "backdrop": "studio3d_still", "deskFg": False, "zoom": 2.35, "panX": 0.0, "panY": 0.42, "settleSteps": 16}
            if opts:
                merged_opts.update(opts)
            page.evaluate("([ov, op]) => window.__vtuberStudio.renderExactPose(ov, op)", [overrides, merged_opts])
            page.wait_for_timeout(40)
            im = capture_stage_png(page)
            # Crop central 640x520 portrait face region from 1280x720 canvas!
            crop = im.crop((320, 60, 960, 580))
            return composite_checker(crop) if checker else crop.convert("RGB")

        def snap_full(overrides: dict, opts: dict, checker: bool = False) -> Image.Image:
            page.evaluate("([ov, op]) => window.__vtuberStudio.renderExactPose(ov, op)", [overrides, opts])
            page.wait_for_timeout(40)
            im = capture_stage_png(page)
            return composite_checker(im) if checker else im.convert("RGB")

        # =====================================================================
        # SEGMENT 1: EYES & BLINKING CLOSE-UPS (6 panels)
        # =====================================================================
        seg1 = [
            ("A: Open Neutral (1.0)", snap_face({"eyeLOpen": 1.0, "eyeROpen": 1.0})),
            ("B: Half-Blink (0.55)", snap_face({"eyeLOpen": 0.55, "eyeROpen": 0.55})),
            ("C: Near-Closed (0.18)", snap_face({"eyeLOpen": 0.18, "eyeROpen": 0.18})),
            ("D: Calm Closed Blink (0.0)", snap_face({"eyeLOpen": 0.0, "eyeROpen": 0.0, "eyeSmile": 0.0})),
            ("E: Happy Smile Closed", snap_face({"eyeLOpen": 0.0, "eyeROpen": 0.0, "eyeSmile": 1.0, "mouthForm": 0.9, "mouthVowel": "smile", "fxBlush": 0.65})),
            ("F: Extreme Gaze L+Up", snap_face({"eyeLOpen": 1.0, "eyeROpen": 1.0, "eyeBallX": -1.0, "eyeBallY": -0.8})),
        ]
        make_grid(seg1, cols=3, tile_w=480, tile_h=390).save(QA_DIR / "qa_seg_eyes_blink.png")

        # =====================================================================
        # SEGMENT 2: 2.5D HEAD TURN, JAW/NECK & HAIR PHYSICS (6 panels)
        # =====================================================================
        seg2 = [
            ("A: Yaw Left -0.85 + Roll", snap_face({"headYaw": -0.85, "headRoll": -0.35, "eyeBallX": -0.5}, {"zoom": 2.1, "panY": 0.36})),
            ("B: Yaw Right +0.85 + Roll", snap_face({"headYaw": 0.85, "headRoll": 0.35, "eyeBallX": 0.5}, {"zoom": 2.1, "panY": 0.36})),
            ("C: Pitch Up -0.75 (Chin/Neck)", snap_face({"headPitch": -0.75}, {"zoom": 2.1, "panY": 0.34})),
            ("D: Pitch Down +0.75 (Bangs/Crown)", snap_face({"headPitch": 0.75}, {"zoom": 2.1, "panY": 0.38})),
            ("E: User Bug Repro (Navy+Sweat+0.68)", snap_face({"headYaw": 0.45, "headPitch": 0.15, "eyeLOpen": 0.68, "eyeROpen": 0.68, "browLY": -0.2, "browRY": -0.2, "browAngle": 0.45, "fxSweat": 1.0}, {"outfit": "navy", "zoom": 2.15, "panY": 0.36})),
            ("F: Transparent Alpha Checker", snap_face({"headYaw": -0.35, "headRoll": 0.2}, {"backdrop": "transparent", "zoom": 2.0, "panY": 0.34}, checker=True)),
        ]
        make_grid(seg2, cols=3, tile_w=480, tile_h=390).save(QA_DIR / "qa_seg_head_hair.png")

        # =====================================================================
        # SEGMENT 3: MOUTH AIUEO & EXPRESSIONS / FX (6 panels)
        # =====================================================================
        seg3 = [
            ("A: Neutral Closed", snap_face({"mouthOpen": 0.0, "mouthVowel": "closed"})),
            ("B: Vowel A + Blush", snap_face({"mouthOpen": 0.85, "mouthVowel": "a", "fxBlush": 0.8, "browLY": 0.3, "browRY": 0.3})),
            ("C: Vowel I + Smile", snap_face({"mouthOpen": 0.48, "mouthVowel": "i", "mouthForm": 0.7, "fxBlush": 0.4})),
            ("D: Vowel O + Starlight Sparkle", snap_face({"mouthOpen": 0.68, "mouthVowel": "o", "eyeLOpen": 1.08, "eyeROpen": 1.08, "fxSparkle": 1.0, "fxBlush": 0.45})),
            ("E: Dizzy Swirl + Sweat", snap_face({"fxDizzy": 1.0, "fxSweat": 1.0, "mouthOpen": 0.45, "mouthVowel": "o", "fxBlush": 0.4})),
            ("F: Magus Gloom + Anger", snap_face({"eyeLOpen": 0.82, "eyeROpen": 0.82, "browLY": -0.45, "browRY": -0.45, "browAngle": -0.85, "fxGloom": 0.95, "fxAnger": 1.0})),
        ]
        make_grid(seg3, cols=3, tile_w=480, tile_h=390).save(QA_DIR / "qa_seg_mouth_fx.png")

        # =====================================================================
        # SEGMENT 4: FULL STUDIO COMPOSITION & OUTFITS (4 panels)
        # =====================================================================
        seg4 = [
            ("A: Ivory 3D Studio + Desk", snap_full({"headYaw": 0.12, "headRoll": 0.08}, {"outfit": "ivory", "backdrop": "studio3d_still", "deskFg": True, "zoom": 1.06, "panY": 0.08})),
            ("B: Navy 3D Studio + Gentle Smile", snap_full({"headYaw": -0.25, "headRoll": -0.15, "eyeLOpen": 0.0, "eyeROpen": 0.0, "eyeSmile": 1.0, "mouthForm": 0.9, "mouthVowel": "smile", "fxBlush": 0.6}, {"outfit": "navy", "backdrop": "studio3d_still", "deskFg": True, "zoom": 1.06, "panY": 0.08})),
            ("C: Transparent OBS Full Body", snap_full({"headYaw": 0.25, "mouthOpen": 0.6, "mouthVowel": "a", "fxSparkle": 0.8}, {"outfit": "ivory", "backdrop": "transparent", "deskFg": False, "zoom": 1.02, "panY": 0.05}, checker=True)),
            ("D: High-Zoom Bust Shot (Navy)", snap_full({"headYaw": -0.2, "eyeBallX": 0.35, "mouthOpen": 0.35, "mouthVowel": "e"}, {"outfit": "navy", "backdrop": "studio3d_still", "deskFg": False, "zoom": 1.55, "panY": 0.26})),
        ]
        make_grid(seg4, cols=2, tile_w=640, tile_h=360).save(QA_DIR / "qa_seg_full_studio.png")

        browser.close()

    print(f"QA_SUITE_DONE: layers={layer_count}, console_errors={len(console_errors)}, page_errors={len(page_errors)}")
    if console_errors:
        print("CONSOLE_ERRORS:", console_errors)
    if page_errors:
        print("PAGE_ERRORS:", page_errors)


if __name__ == "__main__":
    p = int(sys.argv[1]) if len(sys.argv) > 1 else 5176
    run_capture(p)
