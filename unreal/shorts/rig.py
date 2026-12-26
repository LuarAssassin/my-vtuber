"""Bake the Wing Chun performance onto the Fab Robot 3 skeleton in Blender 5.3.

Run on the original wingchun blend. Only the new rig.blend is written.
"""
import math
import os
from pathlib import Path

import bpy
import numpy as np
from mathutils import Matrix, Quaternion as Q, Vector as V

OUT = Path(__file__).resolve().parents[1] / "work" / "short"
HEIGHT_SCALE = .90
FRAMES = range(1, 205)
SIDES = [("L", "l", 1), ("R", "r", -1)]


def robot_file():
    rel = Path("Robot 3-82a8b003/skm_robot3_full.fbx")
    candidates = [Path(os.environ["ROBOT3_FBX"])] if os.environ.get("ROBOT3_FBX") else []
    candidates += [Path("E:/FabLibrary") / rel, Path("D:/FabLibrary") / rel,
                   Path.home() / "AppData/Local/com.epicgames.eglv2/FabLibrary" / rel]
    for path in candidates:
        try:
            with path.open("rb"):
                return path
        except OSError:
            continue
    raise FileNotFoundError("Set ROBOT3_FBX to the full path of the licensed skm_robot3_full.fbx")


def basis(u, side):
    a = u.normalized()
    c = a.cross(side).normalized()
    return Matrix((a, c.cross(a), c)).transposed().to_quaternion()


def aligned(u, v, q):
    """Preserve the existing twist when steering a segment at its new end."""
    return (q @ u).rotation_difference(v) @ q


def solve(start, goal, a, b, qa, qb):
    """Fit two rigid links to the contact point, preserving the source bend plane."""
    delta = goal - start
    n = delta.normalized()
    arm = qa @ a
    hint = (arm - qb @ b).normalized()
    pole = (hint - n.dot(hint) * n).normalized()
    d = max(abs(a.length - b.length) + .0002,
            min(delta.length, a.length + b.length - .0002))
    w = (.5 / d) * (d*d + a.length_squared - b.length_squared)
    first = n * w + pole * math.sqrt(max(0., a.length_squared - w*w))
    return aligned(a, first, qa), aligned(b, n*d - first, qb)


def read_rig(obj):
    mat = obj.matrix_world
    points = {b.name: mat @ b.head_local for b in obj.data.bones}
    axes = {b.name: (mat @ b.matrix_local).to_quaternion() for b in obj.data.bones}
    return points, axes


def sole(obj, foot, shin, sign):
    """Foot and shin skin weights for predicting the deformed sole height."""
    points, weights = [], []
    for v in obj.data.vertices:
        p = obj.matrix_world @ v.co
        if p.z < .065 and p.x * sign > 0:
            points.append(tuple(p - foot))
            weights.append(sum(g.weight for g in v.groups if obj.vertex_groups[g.group].name == shin))
    return np.array(points), np.array(weights)


def bottom(data, foot_rotation, shin_rotation):
    points, weights = data
    projected = points @ np.array(foot_rotation.to_matrix()[2])
    rotated = points @ np.array(shin_rotation.to_matrix()[2])
    return float((projected + weights * (rotated-projected)).min())


scene = bpy.context.scene
source = bpy.data.objects["Armature"]
scene.frame_set(1)
original = set(scene.objects)
bpy.ops.import_scene.fbx(filepath=str(robot_file()), use_anim=False, use_custom_props=False,
                         use_image_search=False)
added = set(scene.objects) - original
for obj in added:
    obj["robot3"] = True
    obj.hide_render = False
    obj.hide_set(False)
target, = [o for o in added if o.type == 'ARMATURE']
target.scale *= HEIGHT_SCALE
bpy.context.view_layer.update()
src, src_axis = read_rig(source)
dst, axis = read_rig(target)
scale = target.matrix_world.to_scale().x
parents = {b.name: b.parent.name if b.parent else None for b in target.data.bones}
order = list(parents)
bind_correction = {}
soles = {}
arm_link = {}
for side, suffix, sign in SIDES:
    j, k = "J_Bip_" + side + "_", "_" + suffix
    shoulder, elbow, hand = ["upperarm" + k, "lowerarm" + k, "hand" + k]
    a, b = dst[elbow] - dst[shoulder], dst[hand] - dst[elbow]
    # A-pose FBX elbows already bend slightly. Identify their hinge plane with
    # the motion's authored T-pose bend plane before transferring axial roll.
    for name, link, start, end in [(shoulder, a, "UpperArm", "LowerArm"),
                                    (elbow, b, "LowerArm", "Hand")]:
        arm_link[name] = (basis(src[j + end] - src[j + start], V((0, 0, -1))) @
                          basis(link, a - b).inverted())
    # Two hand axes distinguish pronation from wrist flexion. The robot palm
    # has metacarpals; these stay attached to the wrist.
    palm = (basis(src[j+"Middle1"]-src[j+"Hand"], src[j+"Index1"]-src[j+"Little1"]) @
            basis(dst["middle_01"+k]-dst[hand], dst["index_01"+k]-dst["pinky_01"+k]).inverted())
    bind_correction[hand] = (j + "Hand", palm)
    for finger in ("Index", "Middle", "Ring", "Little", "Thumb"):
        prefix = ("pinky" if finger == "Little" else finger.lower()) + "_0"
        for i in (1, 2, 3):
            # The FBX distal joint has no child. Extend the distal segment
            # using the preceding knuckle instead of its arbitrary bone tail.
            p = min(2, i)
            v = dst[prefix+str(p+1)+k] - dst[prefix+str(p)+k]
            u = src[j+finger+str(p+1)] - src[j+finger+str(p)]
            bind_correction[prefix+str(i)+k] = (j+finger+str(i), aligned(v, u, palm))
    for part, child, first, second in [
        ("thigh", "calf", "UpperLeg", "LowerLeg"), ("calf", "foot", "LowerLeg", "Foot")
    ]:
        arm_link[part+k] = (dst[child+k]-dst[part+k]).rotation_difference(src[j+second]-src[j+first])
    foot = dst["foot"+k]
    ankle = bpy.data.objects["SKM_Robot3_Ankle" + side + "t"]
    soles[side] = sole(ankle, foot, "calf_twist_01"+k, sign)
    soles[j] = sole(bpy.data.objects["Body"], src[j+"Foot"], j+"LowerLeg", sign)
    direction = dst["ball"+k] - foot
    direction.z = 0
    arm_link["foot"+k] = direction.rotation_difference(V((0,-1,0)))


def pose(frame):
    scene.frame_set(frame)
    bp = source.pose.bones
    sp = {n: source.matrix_world @ b.head for n,b in bp.items() if n.startswith("J_Bip_")}
    sq = {n: (source.matrix_world @ bp[n].matrix).to_quaternion() @ src_axis[n].inverted()
          for n in sp}
    hip = sq["J_Bip_C_Hips"]
    root = sp["J_Bip_C_Hips"].copy()
    root.z += dst["pelvis"].z - src["J_Bip_C_Hips"].z
    rotations = {"pelvis": hip}
    for name, part in [("spine_01", "Spine"), ("spine_02", "Spine"), ("spine_03", "Chest"),
                       ("spine_04", "UpperChest"), ("spine_05", "UpperChest"),
                       ("neck_01", "Neck"), ("neck_02", "Neck"), ("head", "Head")]:
        rotations[name] = sq["J_Bip_C_" + part]
    for name, (source_name, cal) in bind_correction.items():
        rotations[name] = sq[source_name] @ cal
    legs = []
    for side, suffix, sign in SIDES:
        j, k = "J_Bip_" + side + "_", "_" + suffix
        thigh, calf, foot = ["thigh"+k, "calf"+k, "foot"+k]
        offset = hip @ (dst[thigh]-dst["pelvis"])
        a, b = dst[calf]-dst[thigh], dst[foot]-dst[calf]
        qa, qb = sq[j+"UpperLeg"] @ arm_link[thigh], sq[j+"LowerLeg"] @ arm_link[calf]
        qf = sq[j+"Foot"] @ arm_link[foot]
        rotations[foot] = qf
        fk = root + offset + qa @ a + qb @ b
        ankle = sp[j+"Foot"].copy()
        ankle.x += sign * .018
        # Transfer ground contacts precisely. Keep the sole flat even with
        # the long robot boots, preserving lift on steps and the kick.
        lift = max(0., ankle.z + bottom(soles[j], sq[j+"Foot"], sq[j+"LowerLeg"]))
        floor = -bottom(soles[side], qf, qb)
        ankle.z = floor + lift
        free = min(1.,max(0.,(lift-.045)/.085))
        ankle = ankle.lerp(fk, free)
        reach = a.length + b.length - .0005
        xy = (ankle - offset - root).xy.length
        if free < .01 and xy < reach:
            root.z = min(root.z, ankle.z - offset.z + math.sqrt(reach**2 - xy**2))
        legs.append((thigh, calf, offset, ankle, a, b, qa, qb, free, side, qf, lift))
    for thigh, calf, offset, ankle, a, b, qa, qb, free, side, qf, lift in legs:
        if free < 1:
            start = root + offset
            for _ in range(5):
                ua, ub = solve(start, ankle, a, b, qa, qb)
                z = (start + ua @ a + ub @ b).z + bottom(soles[side], qf, ub)
                dz = lift - z
                if free or abs(dz) < 1e-6:
                    break
                ankle.z += dz
            qa,qb = ua,ub
        rotations[thigh], rotations[calf] = qa,qb

    # Forward kinematics to each shoulder. The robot's collarbones are
    # much longer than the performer's, so copy wrist targets at chest level.
    world = {"pelvis": root}
    for side, suffix, sign in SIDES:
        j, k = "J_Bip_" + side + "_", "_" + suffix
        rotations["clavicle"+k] = sq[j+"Shoulder"]
        shoulder, elbow, hand = ["upperarm"+k, "lowerarm"+k, "hand"+k]
        chain = [shoulder]
        while chain[-1] not in world:
            chain.append(parents[chain[-1]])
        for name in reversed(chain[:-1]):
            p = parents[name]
            world[name] = world[p] + rotations[p] @ (dst[name]-dst[p])
        a, b = dst[elbow]-dst[shoulder], dst[hand]-dst[elbow]
        qa = sq[j+"UpperArm"] @ arm_link[shoulder]
        qb = sq[j+"LowerArm"] @ arm_link[elbow]
        wrist = sp[j+"Hand"].copy()
        wrist.z += world["spine_05"].z - sp["J_Bip_C_UpperChest"].z - .034
        wrist.y -= .027
        wrist.x += .015 * sign
        if side == "L":
            # The hard palm and knuckles need extra clearance for the salute.
            w = max(0., min(1., (frame-9)/4, (23-frame)/5))
            wrist += V((.0132, -.0169, -.0067)) * (w*w*(3-2*w))
        rotations[shoulder], rotations[elbow] = solve(world[shoulder],wrist,a,b,qa,qb)
    return root, rotations


prev = {}
for f in FRAMES:
    root_pos, world_rot = pose(f)
    for n in order:
        parent_delta = world_rot.get(parents[n], Q())
        if n not in world_rot:
            world_rot[n] = parent_delta
            continue
        q = (axis[n].inverted() @ parent_delta.inverted() @ world_rot[n] @ axis[n]).normalized()
        if n in prev and q.dot(prev[n]) < 0:
            q.negate()
        prev[n] = q
        bone = target.pose.bones[n]
        bone.rotation_mode = 'QUATERNION'
        bone.rotation_quaternion = q
        bone.keyframe_insert('rotation_quaternion',frame=f,group=n)
        if n == "pelvis":
            bone.location = axis[n].inverted() @ (root_pos-dst[n]) / scale
            bone.keyframe_insert("location",frame=f,group=n)

action = target.animation_data.action
action.name = "Robot 3 | Wing Chun"
for layer in action.layers:
    for strip in layer.strips:
        for bag in strip.channelbags:
            for curve in bag.fcurves:
                for key in curve.keyframe_points:
                    key.interpolation = "LINEAR"
scene.frame_set(1)
OUT.mkdir(exist_ok=True, parents=True)
bpy.context.preferences.filepaths.save_version = 0
bpy.ops.wm.save_as_mainfile(filepath=str(OUT / "rig.blend"))
print(f"Robot rig {target.name} baked {len(prev)} joints, {len(added)} objects, {len(FRAMES)} frames")
