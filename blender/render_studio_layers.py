"""
Headless Blender 5.3 Layered Studio Exporter:
1. studio_bg.png        - 1080p Cycles CUDA midnight gothic library background (without foreground desk)
2. studio_desk_fg.png   - 1080p Cycles CUDA transparent RGBA foreground desk + lamp + astrolabe
3. EEVEE animated frames -> seamless looping studio_bg_loop.webm (drifting golden motes + moonlight glow)
"""
import math
import os
from pathlib import Path
import bpy

ROOT = Path(r"D:\my-vtuber")
BLEND_PATH = ROOT / "blender" / "studio_mansion.blend"
STUDIO_PUB = ROOT / "studio" / "public" / "studio"
STUDIO_PUB.mkdir(parents=True, exist_ok=True)

DESK_PREFIXES = ("Desk", "Lamp", "Astro")


def is_desk_obj(obj) -> bool:
    return obj.type == 'MESH' and any(obj.name.startswith(p) for p in DESK_PREFIXES)


def setup_cycles_cuda(scene, samples=32):
    scene.render.engine = 'CYCLES'
    prefs = bpy.context.preferences.addons['cycles'].preferences
    prefs.compute_device_type = 'CUDA'
    prefs.get_devices()
    for d in prefs.devices:
        d.use = (d.type == 'CUDA')
    scene.cycles.device = 'GPU'
    scene.cycles.samples = samples
    scene.cycles.use_adaptive_sampling = True
    scene.cycles.use_denoising = True
    scene.render.resolution_x = 1920
    scene.render.resolution_y = 1080
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = 'PNG'


bpy.ops.wm.open_mainfile(filepath=str(BLEND_PATH))
scene = bpy.context.scene

# -------------------------------------------------------------------------
# 1. Render Pure Room Background (hide foreground desk meshes, keep desk lamp light!)
# -------------------------------------------------------------------------
setup_cycles_cuda(scene, samples=28)
scene.render.film_transparent = False
scene.render.image_settings.color_mode = 'RGB'
for obj in bpy.data.objects:
    if obj.type == 'MESH':
        obj.hide_render = is_desk_obj(obj)

bg_path = STUDIO_PUB / "studio_bg.png"
scene.render.filepath = str(bg_path)
bpy.ops.render.render(write_still=True)
print("SAVED_BG:", bg_path)

# -------------------------------------------------------------------------
# 2. Render Transparent RGBA Foreground Desk + Lamp + Astrolabe
# -------------------------------------------------------------------------
scene.render.film_transparent = True
scene.render.image_settings.color_mode = 'RGBA'
for obj in bpy.data.objects:
    if obj.type == 'MESH':
        obj.hide_render = not is_desk_obj(obj)

fg_path = STUDIO_PUB / "studio_desk_fg.png"
scene.render.filepath = str(fg_path)
bpy.ops.render.render(write_still=True)
print("SAVED_DESK_FG:", fg_path)

# -------------------------------------------------------------------------
# 3. Render Seamless 72-frame EEVEE Animated Background Loop (drifting motes + moonlight)
# -------------------------------------------------------------------------
frames_dir = ROOT / "blender" / "_loop_frames"
frames_dir.mkdir(parents=True, exist_ok=True)

scene.render.engine = 'BLENDER_EEVEE'
scene.render.film_transparent = False
scene.render.image_settings.color_mode = 'RGB'
scene.render.resolution_x = 1280
scene.render.resolution_y = 720
scene.render.resolution_percentage = 100

# Show room background only (no foreground desk)
for obj in bpy.data.objects:
    if obj.type == 'MESH':
        obj.hide_render = is_desk_obj(obj)

motes = [obj for obj in bpy.data.objects if obj.name.startswith("Mote_")]
base_mote_pos = {m.name: m.location.copy() for m in motes}

total_frames = 72  # 3.0 seconds @ 24fps seamless periodic sine loop
for f in range(total_frames):
    phase = 2.0 * math.pi * (f / total_frames)
    for idx, m in enumerate(motes):
        bp = base_mote_pos[m.name]
        p_off = idx * 0.71
        m.location.x = bp.x + 0.055 * math.sin(phase + p_off)
        m.location.z = bp.z + 0.075 * math.cos(phase + p_off * 1.3)
        s = 0.75 + 0.35 * math.sin(phase * 2.0 + p_off)
        m.scale = (s, s, s)
    scene.render.filepath = str(frames_dir / f"frame_{f:04d}.png")
    bpy.ops.render.render(write_still=True)

print("EEVEE_LOOP_FRAMES_DONE:", total_frames)
