"""
Playwright Real-Time Three.js 3D Anime VTuber Studio Visual QA Script.
Captures 6 live WebGL2 panels from http://127.0.0.1:5177/ and stitches:
  D:/my-vtuber/vtuber-3d/qa/qa3d_studio_live.png
Also verifies: 0 console errors, 0 page errors, and true Alpha=0 transparency in OBS mode.
"""

from pathlib import Path
from PIL import Image, ImageDraw, ImageChops, ImageStat
from playwright.sync_api import sync_playwright

OUT_DIR = Path(r"D:\my-vtuber\vtuber-3d\qa")
TMP_DIR = OUT_DIR / "_tmp_live"
TMP_DIR.mkdir(parents=True, exist_ok=True)
URL = "http://127.0.0.1:5177/"


def wait_ready(page):
    page.wait_for_function(
        "() => window.__vtuber3dStudio && window.__vtuber3dStudio.ready === true", timeout=25000
    )
    page.wait_for_timeout(350)


def main():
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

        page.goto(URL, wait_until="domcontentloaded")
        wait_ready(page)
        stats = page.evaluate("() => window.__vtuber3dStudio.getStats()")

        shots = []

        # Panel A: Full Studio UI + 3D Midnight Mansion + Ivory Bust
        page.evaluate(
            """() => {
            const s = window.__vtuber3dStudio;
            s.setPanelHidden(false);
            s.setBackground('studio3d');
            s.setOutfit('ivory');
            s.setExpression('neutral');
            s.setCameraPreset('bust');
            s.setManualPose({ headYaw: 0.04, headPitch: 0.0, headRoll: -0.02, blinkL: 0, blinkR: 0 });
            for (let i = 0; i < 6; i++) s.stepFrame();
        }"""
        )
        page.wait_for_timeout(150)
        p_a = TMP_DIR / "live_a.png"
        page.screenshot(path=str(p_a))
        shots.append(("A: Full 3D Studio UI + Midnight Mansion", p_a))

        # Two neutral live captures, using identical head poise for outfit comparison.
        page.evaluate(
            """() => {
            const s = window.__vtuber3dStudio;
            s.setPanelHidden(true);
            s.setManualPose({headYaw:-.037,headPitch:.008,headRoll:.026,blinkL:0,blinkR:0});
        }"""
        )
        for outfit in ("ivory", "navy"):
            page.evaluate("o => window.__vtuber3dStudio.setOutfit(o)", outfit)
            page.wait_for_timeout(260)
            page.screenshot(path=str(TMP_DIR / f"broadcast_{outfit}.png"))

        # With the static backdrop and HUD hidden, differences in these regions
        # must come from the live avatar. Capture both the face and shoulders.
        page.evaluate("() => window.__vtuber3dStudio.setManualPose(null)")
        for idx in range(2):
            page.wait_for_timeout(570)
            page.screenshot(path=str(TMP_DIR / f"idle_{idx}.png"))
        idle_delta = ImageChops.difference(
            *[Image.open(TMP_DIR / f"idle_{i}.png").convert("RGB") for i in range(2)]
        )
        motion = {
            name: round(sum(ImageStat.Stat(idle_delta.crop(box)).mean) / 3, 3)
            for name, box in [("head", (485, 95, 795, 340)), ("shoulders", (455, 380, 825, 540))]
        }
        print("LIVE_IDLE_DELTA", motion)
        assert min(motion.values()) > 0.02

        # Panel B: 3/4 Portrait + Happy ^^ Smile + A Mouth (Stage Only)
        page.evaluate(
            """() => {
            const s = window.__vtuber3dStudio;
            s.setPanelHidden(true);
            s.setBackground('lightStudio');
            s.setOutfit('ivory');
            s.setExpression('happy');
            s.setCameraPreset('threeQuarter');
            s.setManualPose({ headYaw: -0.10, headPitch: -0.02, headRoll: 0.05, smile: 1.0, aa: 0.85, browUp: 0.45, blinkL: 0, blinkR: 0 });
            for (let i = 0; i < 8; i++) s.stepFrame();
        }"""
        )
        page.wait_for_timeout(150)
        p_b = TMP_DIR / "live_b.png"
        page.screenshot(path=str(p_b))
        shots.append(("B: 3/4 Portrait + Happy ^^ + A Mouth", p_b))

        # Panel C: Winter Navy + 3D Head Turn + O Mouth in Midnight Mansion
        page.evaluate(
            """() => {
            const s = window.__vtuber3dStudio;
            s.setPanelHidden(true);
            s.setBackground('studio3d');
            s.setOutfit('navy');
            s.setExpression('surprised');
            s.setCameraPreset('bust');
            s.setManualPose({ headYaw: 0.24, headPitch: -0.06, headRoll: 0.10, oh: 0.90, browUp: 0.60, blinkL: 0, blinkR: 0 });
            for (let i = 0; i < 8; i++) s.stepFrame();
        }"""
        )
        page.wait_for_timeout(150)
        p_c = TMP_DIR / "live_c.png"
        page.screenshot(path=str(p_c))
        shots.append(("C: Winter Navy + 3D Head Turn + O", p_c))

        # Panel D: Face Close-Up + Calm Blink
        page.evaluate(
            """() => {
            const s = window.__vtuber3dStudio;
            s.setPanelHidden(true);
            s.setBackground('lightStudio');
            s.setOutfit('ivory');
            s.setExpression('blink');
            s.setCameraPreset('face');
            s.setManualPose({ headYaw: 0.0, headPitch: 0.02, headRoll: 0.0, blinkL: 1.0, blinkR: 1.0, smile: 0, aa: 0, oh: 0 });
            for (let i = 0; i < 8; i++) s.stepFrame();
        }"""
        )
        page.wait_for_timeout(150)
        p_d = TMP_DIR / "live_d.png"
        page.screenshot(path=str(p_d))
        shots.append(("D: Face Close-Up + Calm Closed Blink", p_d))

        # Panel E: 360 Back View (Twin Half-Up Bows + Full Skirt)
        page.evaluate(
            """() => {
            const s = window.__vtuber3dStudio;
            s.setPanelHidden(true);
            s.setBackground('lightStudio');
            s.setOutfit('ivory');
            s.setExpression('neutral');
            s.setCameraPreset('back');
            s.setManualPose({ headYaw: 0.0, headPitch: 0.0, headRoll: 0.0, blinkL: 0, blinkR: 0 });
            for (let i = 0; i < 8; i++) s.stepFrame();
        }"""
        )
        page.wait_for_timeout(150)
        p_e = TMP_DIR / "live_e.png"
        page.screenshot(path=str(p_e))
        shots.append(("E: 360 Back View (Half-Up Bows)", p_e))

        # Panel F: OBS Transparent Alpha Mode (True Alpha=0 check!)
        obs_page = browser.new_page(viewport={"width": 1280, "height": 720})
        obs_page.on("console", lambda m: console_errors.append(m.text) if m.type == "error" else None)
        obs_page.on("pageerror", lambda e: page_errors.append(str(e)))
        obs_page.goto(f"{URL}?obs=1&bg=transparent&outfit=ivory&cam=full", wait_until="domcontentloaded")
        wait_ready(obs_page)
        obs_page.evaluate(
            """() => {
            const s = window.__vtuber3dStudio;
            s.setManualPose({ headYaw: -0.08, headPitch: 0.0, headRoll: 0.02, blinkL: 0, blinkR: 0 });
            for (let i = 0; i < 8; i++) s.stepFrame();
        }"""
        )
        obs_page.wait_for_timeout(150)
        p_f_raw = TMP_DIR / "live_f_alpha.png"
        obs_page.screenshot(path=str(p_f_raw), omit_background=True)

        # Verify true alpha=0 at top-left corner and composite onto checkerboard so QA sees transparency cleanly!
        im_alpha = Image.open(p_f_raw).convert("RGBA")
        corner_alpha = im_alpha.getpixel((10, 10))[3]
        center_alpha = im_alpha.getpixel((640, 360))[3]

        w_f, h_f = im_alpha.size
        checker = Image.new("RGBA", (w_f, h_f), (34, 40, 56, 255))
        cd = ImageDraw.Draw(checker)
        step = 24
        for y in range(0, h_f, step):
            for x in range(0, w_f, step):
                if ((x // step) + (y // step)) % 2 == 0:
                    cd.rectangle([x, y, x + step - 1, y + step - 1], fill=(50, 58, 78, 255))
        comp_f = Image.alpha_composite(checker, im_alpha).convert("RGB")
        p_f = TMP_DIR / "live_f.png"
        comp_f.save(p_f)
        shots.append((f"F: OBS Full-Body Alpha (cornerA={corner_alpha}, bodyA={center_alpha})", p_f))

        browser.close()

    # Stitch 3x2 contact sheet (1920 x 720)
    tw, th = 640, 360
    sheet = Image.new("RGB", (tw * 3, th * 2), (18, 22, 34))
    draw = ImageDraw.Draw(sheet)
    for idx, (lbl, fp) in enumerate(shots):
        r, c = divmod(idx, 3)
        im = Image.open(fp).convert("RGB").resize((tw, th), Image.Resampling.LANCZOS)
        ox, oy = c * tw, r * th
        sheet.paste(im, (ox, oy))
        draw.rectangle([ox + 6, oy + 6, ox + min(tw - 12, 16 + len(lbl) * 7), oy + 26], fill=(12, 16, 28))
        draw.text((ox + 10, oy + 10), lbl, fill=(242, 248, 255))
        draw.rectangle([ox, oy, ox + tw - 1, oy + th - 1], outline=(76, 92, 122), width=1)

    out_path = OUT_DIR / "qa3d_studio_live.png"
    sheet.save(out_path)
    print(
        f"QA3D_LIVE_DONE: stats={stats} cornerAlpha={corner_alpha} bodyAlpha={center_alpha} console_errors={len(console_errors)} page_errors={len(page_errors)}"
    )
    if console_errors:
        print("CONSOLE_ERRORS:", console_errors)
    if page_errors:
        print("PAGE_ERRORS:", page_errors)

    import json

    (OUT_DIR / "qa3d_live_metrics.json").write_text(
        json.dumps(
            dict(
                stats=stats,
                idle_mean_absolute_delta=motion,
                console_errors=console_errors,
                page_errors=page_errors,
                cornerAlpha=corner_alpha,
                bodyAlpha=center_alpha,
            ),
            indent=2,
        )
    )
    assert stats["ready"] and stats["springs"] == 55
    assert not console_errors and not page_errors and (corner_alpha, center_alpha) == (0, 255)


if __name__ == "__main__":
    main()
