"""
Playwright Visual QA for Azure Magus Zero-SDK WebGL2 Live2D Studio.
Captures live WebGL2 frames across outfits, 2.5D head turns, expressions,
mouth lip-sync states, and 3D Blender studio / transparent alpha modes.
"""
from pathlib import Path
from playwright.sync_api import sync_playwright

QA_DIR = Path(r"D:\my-vtuber\assets\qa")
QA_DIR.mkdir(parents=True, exist_ok=True)
URL = "http://127.0.0.1:5174/"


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
        page = browser.new_page(viewport={"width": 1440, "height": 820})
        page.on("console", lambda msg: console_errors.append(msg.text) if msg.type == "error" else None)
        page.on("pageerror", lambda err: page_errors.append(str(err)))

        page.goto(URL, wait_until="networkidle")
        # Wait for all 50 RGBA textures + Blender 3D assets to load
        page.wait_for_function(
            "() => window.__vtuberStudio && window.__vtuberStudio.getLayerCount() >= 50",
            timeout=15000,
        )
        page.wait_for_timeout(1100)

        # Shot 1: Default Ivory Sailor inside Blender 3D Midnight Study + Foreground Desk
        page.evaluate("() => { window.__vtuberStudio.setBackdrop('studio3d_still'); window.__vtuberStudio.setPose(0, 0, 0, 0); }")
        page.wait_for_timeout(450)
        page.screenshot(path=str(QA_DIR / "qa_01_studio_ivory.png"))

        # Shot 2: Winter Navy Sailor + 2.5D Head Turn Left + Gentle Closed Smile + Blush
        page.evaluate(
            "() => { window.__vtuberStudio.setOutfit('navy'); window.__vtuberStudio.setExpression('gentle_smile'); window.__vtuberStudio.setPose(-0.68, -0.15, -0.35, 0.0); }"
        )
        page.wait_for_timeout(650)
        page.screenshot(path=str(QA_DIR / "qa_02_navy_smile_turn.png"))

        # Shot 3: Ivory Sailor + Sparkle Eyes + Speaking 'A' Mouth + Head Turn Right
        page.evaluate(
            "() => { window.__vtuberStudio.setOutfit('ivory'); window.__vtuberStudio.setExpression('sparkle'); window.__vtuberStudio.setPose(0.65, -0.18, 0.28, 0.88); }"
        )
        page.wait_for_timeout(650)
        page.screenshot(path=str(QA_DIR / "qa_03_sparkle_talk_turn.png"))

        # Shot 4: Transparent Alpha Mode (OBS / Video Editor Alpha WebM mode)
        page.evaluate(
            "() => { window.__vtuberStudio.setBackdrop('transparent'); window.__vtuberStudio.setOutfit('navy'); window.__vtuberStudio.setExpression('airhead'); window.__vtuberStudio.setPose(0.25, 0.08, -0.22, 0.42); }"
        )
        page.wait_for_timeout(550)
        page.screenshot(path=str(QA_DIR / "qa_04_transparent_obs.png"))

        layer_count = page.evaluate("() => window.__vtuberStudio.getLayerCount()")
        browser.close()

    print(f"QA_DONE: layers={layer_count}, console_errors={len(console_errors)}, page_errors={len(page_errors)}")
    for e in console_errors:
        print("CONSOLE_ERR:", e)
    for e in page_errors:
        print("PAGE_ERR:", e)


if __name__ == "__main__":
    main()
