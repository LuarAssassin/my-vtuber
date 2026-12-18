"""
Headless Blender 5.3 Inspector & 6-Panel Visual QA Renderer for downloaded Tripo-H3.1 GLB.
Prints bounding box, mesh/vertex/face/armature/material counts, and renders:
  1) 4-Angle Full Body Turnaround (Front, 3/4, Side, Back)
  2) 2 Face Close-Ups (Front Face + 3/4 Face)
into D:/my-vtuber/vtuber-3d/qa/_tmp_tripo/ for immediate visual inspection!
"""
import math
import sys
from pathlib import Path
import bpy
from mathutils import Vector

ROOT = Path(r"D:\my-vtuber\vtuber-3d")
OUT_TMP = ROOT / "qa" / "_tmp_tripo"
OUT_TMP.mkdir(parents=True, exist_ok=True)


def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def look_at(cam, target: Vector):
    direction = target - cam.location
    cam.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()


def main():
    argv = sys.argv
    glb_path = Path(argv[argv.index("--") + 1]) if "--" in argv else (ROOT / "tripo" / "tripo_multiview_fb_pbr_model_url.glb")
    prefix = argv[argv.index("--") + 2] if "--" in argv and len(argv) > argv.index("--") + 2 else "raw"

    clear_scene()
    bpy.ops.import_scene.gltf(filepath=str(glb_path))

    # Auto-orient: if X extent < Y extent (facing +X in Blender), rotate -90 deg around Z so character faces -Y (front!)
    meshes = [o for o in bpy.data.objects if o.type == "MESH"]
    arms = [o for o in bpy.data.objects if o.type == "ARMATURE"]
    raw_pts = [m.matrix_world @ Vector(c) for m in meshes for c in m.bound_box]
    dx = max(p.x for p in raw_pts) - min(p.x for p in raw_pts)
    dy = max(p.y for p in raw_pts) - min(p.y for p in raw_pts)
    if dy > dx * 1.15:
        roots = [o for o in bpy.data.objects if o.parent is None]
        for r in roots:
            r.rotation_mode = "XYZ"
            r.rotation_euler.z -= math.pi * 0.5
        bpy.context.view_layer.update()
    total_v = sum(len(m.data.vertices) for m in meshes)
    total_f = sum(len(m.data.polygons) for m in meshes)
    print(f"IMPORTED: {glb_path.name} | meshes={len(meshes)} verts={total_v} faces={total_f} armatures={len(arms)}")
    for a in arms:
        print(f"  ARMATURE: {a.name} bones={len(a.data.bones)} names={[b.name for b in a.data.bones[:15]]}")
    for m in meshes:
        print(f"  MESH: {m.name} verts={len(m.data.vertices)} faces={len(m.data.polygons)} mats={[mt.name for mt in m.data.materials if mt]} keys={len(m.data.shape_keys.key_blocks) if m.data.shape_keys else 0}")

    # Compute world-space bounding box of all meshes
    pts = []
    for m in meshes:
        for c in m.bound_box:
            pts.append(m.matrix_world @ Vector(c))
    min_v = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
    max_v = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
    size = max_v - min_v
    center = 0.5 * (min_v + max_v)
    print(f"BBOX: min={tuple(round(x,3) for x in min_v)} max={tuple(round(x,3) for x in max_v)} size={tuple(round(x,3) for x in size)}")

    # Render with pure unlit/flat anime-friendly bright studio lighting so textures read accurately!
    scene = bpy.context.scene
    scene.render.engine = "BLENDER_EEVEE"
    scene.render.image_settings.file_format = "PNG"
    scene.view_settings.view_transform = "Standard"
    scene.view_settings.look = "None"

    world = bpy.data.worlds.new("InspectWorld")
    scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs["Color"].default_value = (0.82, 0.85, 0.90, 1.0)
        bg.inputs["Strength"].default_value = 0.95

    bpy.ops.object.light_add(type="SUN", location=(2, -3, 3))
    sun1 = bpy.context.active_object
    sun1.rotation_euler = (math.radians(32), math.radians(-12), math.radians(-20))
    sun1.data.energy = 1.6

    bpy.ops.object.light_add(type="SUN", location=(-2, 3, 2))
    sun2 = bpy.context.active_object
    sun2.rotation_euler = (math.radians(-30), math.radians(15), math.radians(160))
    sun2.data.energy = 0.8

    cam_data = bpy.data.cameras.new("Cam")
    cam = bpy.data.objects.new("Cam", cam_data)
    bpy.context.collection.objects.link(cam)
    scene.camera = cam

    h = max(0.01, size.z)
    dist = h * 1.72
    views = [
        ("0_front", 0.0, center.z, dist, 52.0, (480, 720)),
        ("1_34", 35.0, center.z, dist, 52.0, (480, 720)),
        ("2_side", 90.0, center.z, dist, 52.0, (480, 720)),
        ("3_back", 180.0, center.z, dist, 52.0, (480, 720)),
        ("4_face_front", 0.0, min_v.z + h * 0.85, h * 0.52, 68.0, (540, 540)),
        ("5_face_34", 30.0, min_v.z + h * 0.85, h * 0.54, 68.0, (540, 540)),
    ]
    for name, deg, tz, d, lens, res in views:
        rad = math.radians(deg)
        cx = center.x + math.sin(rad) * d
        cy = center.y - math.cos(rad) * d
        cam.location = Vector((cx, cy, tz + h * 0.02))
        cam.data.lens = lens
        look_at(cam, Vector((center.x, center.y, tz)))
        scene.render.resolution_x = res[0]
        scene.render.resolution_y = res[1]
        scene.render.filepath = str(OUT_TMP / f"{prefix}_{name}.png")
        bpy.ops.render.render(write_still=True)

    print("INSPECT_RENDER_DONE")


if __name__ == "__main__":
    main()
