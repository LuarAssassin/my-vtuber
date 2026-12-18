"""
Headless Blender 5.3 EEVEE Multi-Angle & Multi-Expression 3D QA Renderer for Tripo-H3.1 VTuber.
Renders 4-angle full-body turnaround + 6 face/expression/pose/dual-outfit close-ups!
"""

import math
from pathlib import Path
import bpy
from mathutils import Vector, Euler

ROOT = Path(r"D:\my-vtuber\vtuber-3d")
QA_DIR = ROOT / "qa"
TMP_DIR = QA_DIR / "_tmp"
TMP_DIR.mkdir(parents=True, exist_ok=True)
TEX_DIR = ROOT / "textures"


def look_at(cam_obj, target: Vector):
    direction = target - cam_obj.location
    cam_obj.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()


def set_shape_keys(values: dict):
    for obj in bpy.data.objects:
        if obj.type == "MESH" and obj.data.shape_keys:
            for kb in obj.data.shape_keys.key_blocks:
                if kb.name == "Basis":
                    continue
                if kb.name.startswith("arc_"):
                    weight = values.get(kb.name[4:], 0.0)
                    kb.value = 4 * weight * (1 - weight)
                else:
                    kb.value = values.get(kb.name, 0.0)


def reset_pose():
    rig = bpy.data.objects.get("Armature")
    if rig:
        for pb in rig.pose.bones:
            pb.rotation_mode = "XYZ"
            pb.rotation_euler = (0.0, 0.0, 0.0)
            pb.location = (0.0, 0.0, 0.0)
    set_shape_keys({})


def turn_head(yaw, pitch=0, roll=0):
    rig = bpy.data.objects["Armature"]
    pb = rig.pose.bones["J_Bip_C_Head"]
    basis = (rig.matrix_world @ pb.bone.matrix_local).to_quaternion()
    world = Euler(tuple(map(math.radians, (pitch, roll, yaw))), "ZXY").to_quaternion()
    pb.rotation_mode = "QUATERNION"
    pb.rotation_quaternion = basis.inverted() @ world @ basis


def set_outfit(outfit: str):
    mat = bpy.data.materials.get("Mat_TripoAnimeBody")
    if not mat or not mat.use_nodes:
        return
    tex_file = TEX_DIR / ("tripo_albedo_navy.png" if outfit == "navy" else "tripo_albedo_ivory.png")
    if not tex_file.exists():
        return
    img = bpy.data.images.load(str(tex_file), check_existing=True)
    for node in mat.node_tree.nodes:
        if node.type == "TEX_IMAGE":
            node.image = img


def render_view(cam, loc, target, lens, out_file: Path, res=(540, 720)):
    scene = bpy.context.scene
    scene.render.resolution_x = res[0]
    scene.render.resolution_y = res[1]
    cam.location = Vector(loc)
    cam.data.lens = lens
    look_at(cam, Vector(target))
    scene.render.filepath = str(out_file)
    bpy.ops.render.render(write_still=True)


def main():
    scene = bpy.context.scene
    scene.render.engine = "BLENDER_EEVEE"
    scene.eevee.taa_render_samples = 16
    scene.render.image_settings.file_format = "PNG"
    scene.view_settings.view_transform = "Standard"
    scene.view_settings.look = "None"
    scene.view_settings.exposure = 0.0

    cam_data = bpy.data.cameras.new("QACam")
    cam = bpy.data.objects.new("QACam", cam_data)
    bpy.context.collection.objects.link(cam)
    scene.camera = cam

    # 1) 4-Angle Full-Body Turnaround
    reset_pose()
    set_outfit("ivory")
    t_center = (0.0, 0.0, 0.80)
    dist = 2.65
    for idx, deg in enumerate([0.0, 36.0, 90.0, 180.0]):
        rad = math.radians(deg)
        cx = math.sin(rad) * dist
        cy = -math.cos(rad) * dist
        render_view(
            cam, (cx, cy, 0.86), t_center, lens=55.0, out_file=TMP_DIR / f"turn_{idx}.png", res=(480, 760)
        )

    # 2) 6-Panel Face & Expression Close-Ups
    f_center = (0.0, -0.02, 1.36)
    f_dist = 1.04

    # A: Front Neutral
    reset_pose()
    set_outfit("ivory")
    render_view(
        cam, (0.0, -f_dist, 1.37), f_center, lens=74.0, out_file=TMP_DIR / "face_a.png", res=(540, 540)
    )

    # B: 3/4 Face Close-Up
    rad = math.radians(32.0)
    render_view(
        cam,
        (math.sin(rad) * f_dist, -math.cos(rad) * f_dist, 1.37),
        f_center,
        lens=74.0,
        out_file=TMP_DIR / "face_b.png",
        res=(540, 540),
    )

    # C: Side Profile Close-Up
    rad = math.radians(84.0)
    render_view(
        cam,
        (math.sin(rad) * f_dist, -math.cos(rad) * f_dist, 1.38),
        (0.0, 0.0, 1.37),
        lens=76.0,
        out_file=TMP_DIR / "face_c.png",
        res=(540, 540),
    )

    # D: Calm Closed Blink
    reset_pose()
    set_shape_keys({"blink_L": 1.0, "blink_R": 1.0})
    render_view(
        cam, (0.0, -f_dist, 1.37), f_center, lens=74.0, out_file=TMP_DIR / "face_d.png", res=(540, 540)
    )

    # E: Happy Smile ^^ + Open Mouth A
    reset_pose()
    set_shape_keys({"happy_L": 1.0, "happy_R": 1.0, "aa": 1.0})
    render_view(
        cam, (0.0, -f_dist, 1.37), f_center, lens=74.0, out_file=TMP_DIR / "face_e.png", res=(540, 540)
    )

    # F: Winter Navy Sailor + 3D Head Turn + O Mouth
    reset_pose()
    set_outfit("navy")
    set_shape_keys({"oh": 1.0})
    turn_head(22, -5, 6)
    render_view(
        cam,
        (0.0, -1.20, 1.30),
        (0.0, -0.02, 1.28),
        lens=68.0,
        out_file=TMP_DIR / "face_f.png",
        res=(540, 540),
    )

    # Same rig, sub-frame blends and raking angles. Include both sides of the fringe.
    tests = [
        (0, 0, {}),
        (-34, 0, {"blink_L": 1, "ih": 1}),
        (47, -12, {"happy_L": 1, "happy_R": 1, "ee": 1}),
        (-56, 5, {"blink_R": 1, "ou": 1}),
        (14, -14, {"blink_L": 0.45, "blink_R": 0.45, "aa": 0.5, "oh": 0.3}),
        (70, 0, {"blink_L": 1, "blink_R": 1, "aa": 1}),
    ]
    for idx, (angle, elev, pose) in enumerate(tests):
        reset_pose()
        set_shape_keys(pose)
        r = math.radians(angle)
        render_view(
            cam,
            (0.70 * math.sin(r), -0.105 - 0.70 * math.cos(r), 1.36 + 0.7 * math.tan(math.radians(elev))),
            (0, -0.105, 1.36),
            lens=97,
            out_file=TMP_DIR / f"detail_{idx}.png",
            res=(540, 420),
        )
    reset_pose()
    render_view(
        cam, (0, -0.9, 1.128), (0, -0.12, 1.128), lens=79, out_file=TMP_DIR / "knot.png", res=(600, 480)
    )
    for idx, angle in enumerate([-30, -15, 0, 15, 30]):
        reset_pose()
        turn_head(angle, 3)
        set_shape_keys(
            {["aa", "ih", "ou", "ee", "oh"][idx]: 1, "blink_L": float(idx == 1), "happy_R": float(idx == 3)}
        )
        render_view(
            cam,
            (0, -0.91, 1.365),
            (0, -0.09, 1.36),
            lens=83,
            out_file=TMP_DIR / f"pose_{idx}.png",
            res=(380, 390),
        )
    set_outfit("ivory")
    for i in range(5):
        reset_pose()
        set_shape_keys({"blink_L": i / 4, "blink_R": i / 4})
        render_view(cam, (0, -0.75, 1.372), (0, -0.115, 1.372), 105, TMP_DIR / f"slide_{i}.png", (640, 232))
    for vowel in ("aa", "oh"):
        for angle in (0, 45, 90):
            reset_pose()
            set_shape_keys({vowel: 1})
            rad = math.radians(angle)
            center = (-0.0025, -0.123, 1.311)
            render_view(
                cam,
                (center[0] + 0.62 * math.sin(rad), center[1] - 0.62 * math.cos(rad), center[2]),
                center,
                157,
                TMP_DIR / f"oral_{vowel}_{angle}.png",
                (480, 355),
            )
    for name, pose, angle in [
        ("smile", {"happy_L": 1, "happy_R": 1, "happy": 1}, 19),
        ("wink", {"blink_L": 1, "ih": 1}, -21),
    ]:
        reset_pose()
        set_shape_keys(pose)
        r = math.radians(angle)
        render_view(
            cam,
            (0.82 * math.sin(r), -0.08 - 0.82 * math.cos(r), 1.135),
            (0, -0.08, 1.326),
            78,
            TMP_DIR / f"low_{name}.png",
            (500, 500),
        )
    print("ALL_TRIPO_3D_QA_RENDERS_DONE")


if __name__ == "__main__":
    main()
