"""Run the reproducible local art build and archive each inspection round."""

from pathlib import Path
import shutil, subprocess, sys, re, json
from concurrent.futures import ThreadPoolExecutor

ROOT = Path(__file__).resolve().parents[1]
BLENDER = r"D:\Blender\blender.exe"
PY = sys.executable


def run(*args, cwd=ROOT):
    subprocess.run(args, check=True, cwd=cwd)


def blender(script, *opts, scene=None):
    run(
        BLENDER,
        "-b",
        *([scene] if scene else []),
        "--python-exit-code",
        "1",
        "-P",
        "blender/" + script + ".py",
        *opts,
    )


def render():
    blender("render_qa_3d", scene="blender/azure_magus_tripo.blend")
    run(PY, "scripts/stitch_qa_3d.py")
    shutil.copy2(ROOT / "qa/_tmp/knot.png", ROOT / "qa/qa3d_navy_detail.png")


def studio():
    run(shutil.which("npm"), "run", "build", cwd=ROOT / "studio")
    run(PY, "scripts/qa_studio_3d.py")


if __name__ == "__main__":
    if len(sys.argv) < 2 or not re.fullmatch(r"[a-zA-Z0-9_-]+", sys.argv[1]):
        raise SystemExit("Usage: python scripts/rebuild_3d.py ROUND [--qa-only]")
    if "--qa-only" not in sys.argv:
        blender("build_tripo_vtuber", "--", "--prepare")
        run(PY, "scripts/make_tripo_textures.py")
        blender("build_tripo_vtuber")
        run(PY, "scripts/pack_vrm.py")
    for name in [
        "azure_magus_3d.glb",
        "azure_magus_3d.vrm",
        "tripo_albedo_ivory.png",
        "tripo_albedo_navy.png",
    ]:
        texture = name.endswith("png")
        shutil.copy2(
            ROOT / ("textures" if texture else "blender") / name,
            ROOT / "studio/public" / ("textures" if texture else "model") / name,
        )
    run(PY, "scripts/verify_avatar.py")
    with ThreadPoolExecutor(2) as pool:
        jobs = [pool.submit(fn) for fn in (render, studio)]
        for job in jobs:
            job.result()
    run(PY, "scripts/soul_sheet.py")
    run("node", "qa/_tmp/validate.cjs")
    for ext in ("glb", "vrm"):
        report = json.loads((ROOT / f"qa/cycles/validation_{ext}.json").read_text())
        assert report["issues"]["numErrors"] == report["issues"]["numWarnings"] == 0
    schema = subprocess.check_output([PY, "qa/_tmp/validate_schema.py"], cwd=ROOT, text=True)
    print(schema)
    (ROOT / "qa/cycles/validation_vrm_schema.txt").write_text(schema)
    dst = ROOT / "qa" / "cycles" / sys.argv[1]
    dst.mkdir(parents=True, exist_ok=True)
    for key in [
        "turnaround",
        "face_expressions",
        "studio_live",
        "macro",
        "navy_detail",
        "head_turn",
        "soul_acceptance",
    ]:
        shutil.copy2(ROOT / "qa" / f"qa3d_{key}.png", dst)

    for name in ("integrity", "live_metrics"):
        shutil.copy2(ROOT / f"qa/qa3d_{name}.json", dst)
    for frame in ("idle_0", "idle_1"):
        shutil.copy2(ROOT / f"qa/_tmp_live/{frame}.png", dst)
    for report in (ROOT / "qa/cycles").glob("validation_*"):
        shutil.copy2(report, dst)
    run(PY, "scripts/avatar_inventory.py")
