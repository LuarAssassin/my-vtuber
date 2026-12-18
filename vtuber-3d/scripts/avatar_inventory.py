"""Produce a current, hash-addressed inventory for the local deliverables."""

from pathlib import Path
from hashlib import sha256
import json

ROOT = Path(__file__).resolve().parents[1]
QA = ROOT / "qa"


def item(path):
    path = ROOT / path
    return dict(path=str(path), bytes=path.stat().st_size, sha256=sha256(path.read_bytes()).hexdigest())


def inventory():
    paths = [
        "blender/build_tripo_vtuber.py",
        "blender/sculpt_tripo.py",
        "blender/facial_surfaces.py",
        "blender/oral_cavity.py",
        "blender/fringe.py",
        "blender/render_qa_3d.py",
        "scripts/make_tripo_textures.py",
        "scripts/surface_paint.py",
        "scripts/pack_vrm.py",
        "scripts/qa_studio_3d.py",
        "scripts/stitch_qa_3d.py",
        "scripts/soul_sheet.py",
        "scripts/rebuild_3d.py",
        "scripts/verify_avatar.py",
        "scripts/avatar_inventory.py",
        "studio/src/engine/celShader.ts",
        "studio/src/engine/avatarController.ts",
        "studio/src/main.ts",
    ]
    manifest = dict(root=str(ROOT), production_sources=list(map(item, paths)))
    manifest["validation_helpers"] = [item("qa/_tmp/" + s) for s in ("validate.cjs", "validate_schema.py")]
    manifest["models"] = [
        item("blender/" + s) for s in ("azure_magus_tripo.blend", "azure_magus_3d.glb", "azure_magus_3d.vrm")
    ]
    manifest["textures"] = [
        item("textures/tripo_" + s + ".png") for s in ("albedo_ivory", "albedo_navy", "iris", "locks")
    ]
    manifest["intermediates"] = [item("tripo/semantic_uv_masks.json"), item("qa/_tmp/surface.npz")]
    for stage in ("public", "dist"):
        copies = []
        for src in manifest["models"][1:] + manifest["textures"][:2]:
            path = Path(src["path"])
            dest = item(
                Path("studio") / stage / ("textures" if path.suffix == ".png" else "model") / path.name
            )
            assert dest["sha256"] == src["sha256"], dest
            copies.append(dest)
        manifest["studio_" + stage] = copies
    manifest["web_build"] = [item(p) for p in sorted((ROOT / "studio/dist/assets").glob("index-*"))] + [
        item("studio/dist/index.html")
    ]
    manifest["sheets"] = [
        item(QA / f"qa3d_{name}.png")
        for name in (
            "turnaround",
            "face_expressions",
            "studio_live",
            "macro",
            "navy_detail",
            "head_turn",
            "soul_acceptance",
        )
    ]
    manifest["checks"] = [item(QA / "qa3d_integrity.json"), item(QA / "qa3d_live_metrics.json")]
    manifest["checks"].extend(item(p) for p in sorted((QA / "cycles").glob("validation_*")))
    manifest["archive"] = {}
    for folder in sorted((QA / "cycles").iterdir()):
        if folder.is_dir():
            entries = [item(p) for p in sorted(folder.iterdir()) if p.is_file()]
            log = folder.with_suffix(".log")
            if log.is_file():
                entries.append(item(log))
            manifest["archive"][folder.name] = entries
    (QA / "qa3d_delivery.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")


if __name__ == "__main__":
    inventory()
