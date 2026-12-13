"""
Headless Blender 5.3 Studio Builder
Creates a TYPE-MOON / Mahoutsukai no Yoru inspired midnight classical study backdrop
optimized for 2D Live2D VTuber compositing (cool moonlight vs warm brass lamp contrast,
shallow cinematic depth of field, uncluttered framing).
"""
import math
import random
import bpy
from mathutils import Vector, Euler

random.seed(42)

# Clean default scene
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene

# --- Render Configuration (Cycles CUDA on RTX 4060 + Denoise) ---
scene.render.engine = 'CYCLES'
prefs = bpy.context.preferences.addons['cycles'].preferences
prefs.compute_device_type = 'CUDA'
prefs.get_devices()
has_cuda = False
for dev in prefs.devices:
    if dev.type == 'CUDA':
        dev.use = True
        has_cuda = True
    else:
        dev.use = False
scene.cycles.device = 'GPU' if has_cuda else 'CPU'
scene.cycles.samples = 32
scene.cycles.use_adaptive_sampling = True
scene.cycles.use_denoising = True
scene.render.resolution_x = 1920
scene.render.resolution_y = 1080
scene.render.resolution_percentage = 100
scene.render.image_settings.file_format = 'PNG'

# Color management: AgX for rich anime-compatible cinematic dynamic range
scene.view_settings.view_transform = 'AgX'
try:
    scene.view_settings.look = 'AgX - Medium High Contrast'
except Exception:
    pass
scene.view_settings.exposure = -0.15

# --- World: Deep Midnight Twilight Sky ---
world = bpy.data.worlds.new("MidnightWorld")
scene.world = world
world.use_nodes = True
wn = world.node_tree.nodes
wl = world.node_tree.links
wn.clear()

w_out = wn.new("ShaderNodeOutputWorld")
w_bg = wn.new("ShaderNodeBackground")
w_bg.inputs["Strength"].default_value = 0.55

w_ramp = wn.new("ShaderNodeValToRGB")
w_ramp.color_ramp.elements[0].position = 0.0
w_ramp.color_ramp.elements[0].color = (0.012, 0.020, 0.045, 1.0)
w_ramp.color_ramp.elements[1].position = 0.65
w_ramp.color_ramp.elements[1].color = (0.045, 0.085, 0.18, 1.0)

w_tex = wn.new("ShaderNodeTexCoord")
w_sep = wn.new("ShaderNodeSeparateXYZ")
wl.new(w_tex.outputs["Generated"], w_sep.inputs["Vector"])
wl.new(w_sep.outputs["Z"], w_ramp.inputs["Fac"])
wl.new(w_ramp.outputs["Color"], w_bg.inputs["Color"])
wl.new(w_bg.outputs["Background"], w_out.inputs["Surface"])


# --- Material Helpers ---
def make_pbr(name, color, roughness=0.5, metallic=0.0, coat=0.0, emission=None, emission_strength=0.0):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (*color, 1.0)
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Metallic"].default_value = metallic
    if "Coat Weight" in bsdf.inputs:
        bsdf.inputs["Coat Weight"].default_value = coat
    if emission is not None and "Emission Color" in bsdf.inputs:
        bsdf.inputs["Emission Color"].default_value = (*emission, 1.0)
        bsdf.inputs["Emission Strength"].default_value = emission_strength
    return mat


def make_wood(name, dark_col, light_col, roughness=0.42):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    tex = nt.nodes.new("ShaderNodeTexCoord")
    mapping = nt.nodes.new("ShaderNodeMapping")
    mapping.inputs["Scale"].default_value = (1.5, 12.0, 1.5)
    noise = nt.nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 6.0
    noise.inputs["Detail"].default_value = 8.0
    noise.inputs["Distortion"].default_value = 1.2
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.25
    ramp.color_ramp.elements[0].color = (*dark_col, 1.0)
    ramp.color_ramp.elements[1].position = 0.78
    ramp.color_ramp.elements[1].color = (*light_col, 1.0)
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.08
    nt.links.new(tex.outputs["Object"], mapping.inputs["Vector"])
    nt.links.new(mapping.outputs["Vector"], noise.inputs["Vector"])
    nt.links.new(noise.outputs["Fac"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])
    nt.links.new(noise.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    bsdf.inputs["Roughness"].default_value = roughness
    return mat


mat_mahogany = make_wood("Mahogany", (0.045, 0.022, 0.015), (0.11, 0.055, 0.032), roughness=0.38)
mat_dark_oak = make_wood("DarkOak", (0.028, 0.018, 0.014), (0.075, 0.045, 0.030), roughness=0.45)
mat_wall = make_pbr("PlasterWall", (0.055, 0.068, 0.095), roughness=0.82)
mat_trim = make_pbr("DarkTrim", (0.032, 0.025, 0.024), roughness=0.35)
mat_brass = make_pbr("AntiqueBrass", (0.78, 0.58, 0.26), roughness=0.28, metallic=0.92)
mat_silver = make_pbr("AntiqueSilver", (0.76, 0.80, 0.86), roughness=0.24, metallic=0.95)
mat_lamp_glow = make_pbr("WarmLampShade", (1.0, 0.72, 0.36), roughness=0.35, emission=(1.0, 0.62, 0.24), emission_strength=4.5)
# Night sky gradient + stars shader for window backdrop
mat_moon_glass = bpy.data.materials.new("MoonWindowGlow")
mat_moon_glass.use_nodes = True
m_nt = mat_moon_glass.node_tree
m_nt.nodes.clear()
m_out = m_nt.nodes.new("ShaderNodeOutputMaterial")
m_em = m_nt.nodes.new("ShaderNodeEmission")
m_em.inputs["Strength"].default_value = 1.65
m_tex = m_nt.nodes.new("ShaderNodeTexCoord")
m_sep = m_nt.nodes.new("ShaderNodeSeparateXYZ")
m_ramp = m_nt.nodes.new("ShaderNodeValToRGB")
m_ramp.color_ramp.elements[0].position = 0.05
m_ramp.color_ramp.elements[0].color = (0.04, 0.08, 0.20, 1.0)
m_ramp.color_ramp.elements[1].position = 0.92
m_ramp.color_ramp.elements[1].color = (0.008, 0.015, 0.055, 1.0)
m_vor = m_nt.nodes.new("ShaderNodeTexVoronoi")
m_vor.inputs["Scale"].default_value = 55.0
m_star = m_nt.nodes.new("ShaderNodeValToRGB")
m_star.color_ramp.elements[0].position = 0.0
m_star.color_ramp.elements[0].color = (0.9, 0.95, 1.0, 1.0)
m_star.color_ramp.elements[1].position = 0.08
m_star.color_ramp.elements[1].color = (0.0, 0.0, 0.0, 1.0)
m_mix = m_nt.nodes.new("ShaderNodeMix")
m_mix.data_type = 'RGBA'
m_mix.blend_type = 'ADD'
m_mix.inputs["Factor"].default_value = 0.85
m_nt.links.new(m_tex.outputs["Generated"], m_sep.inputs["Vector"])
m_nt.links.new(m_sep.outputs["Z"], m_ramp.inputs["Fac"])
m_nt.links.new(m_tex.outputs["Object"], m_vor.inputs["Vector"])
m_nt.links.new(m_vor.outputs["Distance"], m_star.inputs["Fac"])
m_nt.links.new(m_ramp.outputs["Color"], m_mix.inputs["A"])
m_nt.links.new(m_star.outputs["Color"], m_mix.inputs["B"])
m_nt.links.new(m_mix.outputs["Result"], m_em.inputs["Color"])
m_nt.links.new(m_em.outputs["Emission"], m_out.inputs["Surface"])
mat_moon_disc = make_pbr("FullMoon", (0.92, 0.96, 1.0), roughness=0.4, emission=(0.82, 0.90, 1.0), emission_strength=3.6)
mat_paper = make_pbr("Parchment", (0.74, 0.68, 0.56), roughness=0.72)
mat_curtain = make_pbr("VelvetCurtain", (0.04, 0.055, 0.12), roughness=0.85)
mat_mote = make_pbr("GoldMote", (1.0, 0.88, 0.55), roughness=0.1, emission=(1.0, 0.85, 0.50), emission_strength=6.0)

book_mats = [
    make_pbr("BookNavy", (0.05, 0.08, 0.18), roughness=0.55),
    make_pbr("BookBurgundy", (0.18, 0.035, 0.045), roughness=0.52),
    make_pbr("BookForest", (0.035, 0.11, 0.075), roughness=0.55),
    make_pbr("BookLeather", (0.14, 0.075, 0.038), roughness=0.48),
    make_pbr("BookSlate", (0.09, 0.11, 0.15), roughness=0.58),
    make_pbr("BookIvory", (0.58, 0.54, 0.45), roughness=0.60),
]


def add_box(name, loc, scale, mat, rot=(0, 0, 0)):
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=loc, rotation=rot)
    obj = bpy.context.active_object
    obj.name = name
    obj.scale = scale
    if mat:
        obj.data.materials.append(mat)
    return obj


def add_cyl(name, loc, radius, depth, mat, rot=(0, 0, 0), verts=32):
    bpy.ops.mesh.primitive_cylinder_add(vertices=verts, radius=radius, depth=depth, location=loc, rotation=rot)
    obj = bpy.context.active_object
    obj.name = name
    if mat:
        obj.data.materials.append(mat)
    return obj


# --- Room Architecture (y = depth away from camera, x = left/right, z = up) ---
# Floor & walls
add_box("Floor", (0, 2.0, 0.0), (10.0, 8.0, 0.1), mat_dark_oak)
add_box("BackWallLeft", (-2.9, 4.2, 2.3), (3.4, 0.25, 4.6), mat_wall)
add_box("BackWallRight", (2.6, 4.2, 2.3), (4.2, 0.25, 4.6), mat_wall)
add_box("BackWallTop", (-0.3, 4.2, 4.15), (2.2, 0.25, 1.0), mat_wall)
add_box("BackWallBottom", (-0.3, 4.2, 0.42), (2.2, 0.25, 0.85), mat_wall)
add_box("SideWallLeft", (-4.4, 2.0, 2.3), (0.25, 8.0, 4.6), mat_wall)
add_box("SideWallRight", (4.4, 2.0, 2.3), (0.25, 8.0, 4.6), mat_wall)

# Wainscoting (classical lower wood paneling — keep clean outside window curtains)
add_box("WainscotRight", (2.7, 4.08, 0.55), (3.4, 0.06, 1.1), mat_mahogany)
add_box("WainscotLeft", (-3.1, 4.08, 0.55), (2.8, 0.06, 1.1), mat_mahogany)

# --- Tall Gothic Mullioned Window (Center-Left, x = -0.35, y = 4.25) ---
win_x = -0.35
win_y = 4.22
# Starry night sky + glowing moon disc behind window frame
add_box("WindowGlass", (win_x, win_y + 0.18, 2.25), (1.85, 0.04, 2.95), mat_moon_glass)
bpy.ops.mesh.primitive_uv_sphere_add(radius=0.22, location=(win_x - 0.50, win_y + 0.14, 2.86))
moon_disc = bpy.context.active_object
moon_disc.name = "MoonDisc"
moon_disc.scale = (1.0, 0.15, 1.0)
moon_disc.data.materials.append(mat_moon_disc)
# Outer window frame
add_box("WinFrameL", (win_x - 0.86, win_y, 2.25), (0.10, 0.18, 2.95), mat_trim)
add_box("WinFrameR", (win_x + 0.86, win_y, 2.25), (0.10, 0.18, 2.95), mat_trim)
add_box("WinFrameT", (win_x, win_y, 3.68), (1.82, 0.20, 0.12), mat_trim)
add_box("WinFrameB", (win_x, win_y - 0.04, 0.82), (1.92, 0.26, 0.10), mat_trim)
# Mullions (vertical + horizontal crossbars)
for mx in (-0.28, 0.28):
    add_box(f"MullionV_{mx}", (win_x + mx, win_y + 0.04, 2.25), (0.045, 0.08, 2.82), mat_trim)
for mz in (1.42, 2.02, 2.62, 3.18):
    add_box(f"MullionH_{mz}", (win_x, win_y + 0.04, mz), (1.68, 0.08, 0.045), mat_trim)

# Velvet Curtains flanking the window
for side, cx in (("L", win_x - 1.05), ("R", win_x + 1.05)):
    for i in range(4):
        ox = cx + (i - 1.5) * 0.09
        add_cyl(f"Curtain_{side}_{i}", (ox, win_y - 0.16, 2.15), 0.065, 3.3, mat_curtain, verts=20)
add_cyl("CurtainRod", (win_x, win_y - 0.18, 3.78), 0.022, 2.55, mat_brass, rot=(0, math.pi / 2, 0))

# --- Classical Floor-to-Ceiling Bookshelves (Left & Right) ---
def build_bookshelf(prefix, x_center, y_pos, width=1.65, height=3.35, shelves=6):
    # Backboard & outer frame
    add_box(f"{prefix}_Back", (x_center, y_pos + 0.16, height / 2), (width, 0.04, height), mat_dark_oak)
    add_box(f"{prefix}_SideL", (x_center - width / 2, y_pos, height / 2), (0.07, 0.36, height), mat_mahogany)
    add_box(f"{prefix}_SideR", (x_center + width / 2, y_pos, height / 2), (0.07, 0.36, height), mat_mahogany)
    add_box(f"{prefix}_Crown", (x_center, y_pos - 0.03, height + 0.06), (width + 0.16, 0.44, 0.14), mat_mahogany)
    add_box(f"{prefix}_Base", (x_center, y_pos - 0.02, 0.12), (width + 0.10, 0.40, 0.24), mat_mahogany)

    step = (height - 0.45) / shelves
    for s in range(shelves):
        z_board = 0.26 + s * step
        add_box(f"{prefix}_Shelf_{s}", (x_center, y_pos, z_board), (width - 0.04, 0.34, 0.04), mat_mahogany)
        # Populate books
        cur_x = x_center - width / 2 + 0.09
        max_x = x_center + width / 2 - 0.09
        b_idx = 0
        while cur_x < max_x - 0.06:
            # Occasional decorative gap
            if random.random() < 0.08:
                cur_x += random.uniform(0.06, 0.14)
                continue
            bw = random.uniform(0.032, 0.062)
            bh = random.uniform(0.24, min(step - 0.09, 0.36))
            bd = random.uniform(0.18, 0.25)
            tilt = 0.0
            if cur_x + bw > max_x:
                break
            bmat = random.choice(book_mats)
            bx = cur_x + bw / 2
            bz = z_board + 0.02 + bh / 2
            by = y_pos + 0.02 + random.uniform(-0.02, 0.02)
            add_box(f"{prefix}_B_{s}_{b_idx}", (bx, by, bz), (bw * 0.94, bd, bh), bmat, rot=(0, tilt, 0))
            # Subtle gold spine band on some grimoires
            if random.random() < 0.45:
                add_box(f"{prefix}_G_{s}_{b_idx}", (bx, by - bd / 2 - 0.002, bz + bh * 0.24), (bw * 0.86, 0.004, 0.012), mat_brass)
            cur_x += bw + 0.004
            b_idx += 1


build_bookshelf("ShelfRight1", 1.75, 3.85, width=1.55, height=3.45, shelves=6)
build_bookshelf("ShelfRight2", 3.38, 3.85, width=1.50, height=3.45, shelves=6)
build_bookshelf("ShelfLeft1", -2.35, 3.85, width=1.65, height=3.45, shelves=6)

# --- Foreground / Midground Antique Study Desk (Lower frame anchor) ---
desk_y = 1.65
desk_z = 0.78
add_box("DeskTop", (0.15, desk_y, desk_z), (3.1, 0.85, 0.07), mat_mahogany)
add_box("DeskTrim", (0.15, desk_y - 0.43, desk_z), (3.14, 0.03, 0.085), mat_trim)
add_box("DeskApron", (0.15, desk_y, desk_z - 0.14), (2.9, 0.76, 0.22), mat_dark_oak)

# --- Antique Warm Brass Study Lamp (Left side of desk for warm/cool contrast!) ---
lamp_x, lamp_y = -1.12, desk_y + 0.06
add_cyl("LampBase", (lamp_x, lamp_y, desk_z + 0.055), 0.11, 0.04, mat_brass)
add_cyl("LampStem", (lamp_x, lamp_y, desk_z + 0.26), 0.018, 0.38, mat_brass)
bpy.ops.mesh.primitive_cone_add(vertices=32, radius1=0.17, radius2=0.075, depth=0.18, location=(lamp_x, lamp_y, desk_z + 0.46))
shade = bpy.context.active_object
shade.name = "LampShade"
shade.data.materials.append(mat_lamp_glow)

# --- Antique Brass Armillary Sphere / Astrolabe (Right-mid desk — TYPE-MOON mage motif!) ---
astro_x, astro_y = 1.18, desk_y + 0.05
add_cyl("AstroBase", (astro_x, astro_y, desk_z + 0.05), 0.085, 0.035, mat_brass)
add_cyl("AstroStem", (astro_x, astro_y, desk_z + 0.14), 0.014, 0.16, mat_brass)
for idx, rot in enumerate([(0.35, 0.2, 0.0), (1.2, -0.45, 0.6), (0.8, 1.1, -0.3)]):
    bpy.ops.mesh.primitive_torus_add(
        major_radius=0.13 - idx * 0.016,
        minor_radius=0.007,
        location=(astro_x, astro_y, desk_z + 0.33),
        rotation=rot,
    )
    ring = bpy.context.active_object
    ring.name = f"AstroRing_{idx}"
    ring.data.materials.append(mat_brass if idx != 1 else mat_silver)
bpy.ops.mesh.primitive_uv_sphere_add(radius=0.028, location=(astro_x, astro_y, desk_z + 0.33))
core = bpy.context.active_object
core.name = "AstroCore"
core.data.materials.append(mat_silver)

# Open grimoire & stacked books on desk (left-center)
add_box("DeskBook1", (-0.68, desk_y + 0.14, desk_z + 0.055), (0.28, 0.20, 0.04), book_mats[0], rot=(0, 0, 0.18))
add_box("DeskBook2", (-0.66, desk_y + 0.15, desk_z + 0.092), (0.24, 0.18, 0.035), book_mats[1], rot=(0, 0, -0.08))
# Leather-bound pocket grimoire & gold quill on right desk (replaces plain gray paper)
add_box("DeskGrimoire", (0.68, desk_y - 0.02, desk_z + 0.048), (0.26, 0.19, 0.028), book_mats[0], rot=(0, 0, -0.18))
add_box("DeskGrimoireBand", (0.68, desk_y - 0.02, desk_z + 0.063), (0.265, 0.022, 0.004), mat_brass, rot=(0, 0, -0.18))
add_cyl("DeskQuill", (0.86, desk_y - 0.04, desk_z + 0.044), 0.006, 0.24, mat_brass, rot=(math.pi / 2, 0.0, 0.32))

# --- Subtle Floating Golden Dust Motes in Moonlight ---
for i in range(28):
    mx = random.uniform(-1.6, 1.6)
    my = random.uniform(2.0, 3.7)
    mz = random.uniform(1.1, 2.9)
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=1, radius=random.uniform(0.004, 0.009), location=(mx, my, mz))
    mote = bpy.context.active_object
    mote.name = f"Mote_{i}"
    mote.data.materials.append(mat_mote)

# --- Cinematic Lighting (Hirokazu Koyama Moonlight Blue + Warm Lamp Amber) ---
# 1. Cool Moonlight streaming through window
moon_data = bpy.data.lights.new("MoonLight", type='AREA')
moon_data.energy = 260.0
moon_data.color = (0.45, 0.68, 1.0)
moon_data.shape = 'RECTANGLE'
moon_data.size = 1.5
moon_data.size_y = 2.4
moon_obj = bpy.data.objects.new("MoonLight", moon_data)
scene.collection.objects.link(moon_obj)
moon_obj.location = (win_x, win_y - 0.35, 2.35)
moon_obj.rotation_euler = Euler((math.radians(68), 0, math.radians(-12)), 'XYZ')

# 2. Warm Brass Desk Lamp Point Light
lamp_light = bpy.data.lights.new("DeskLampLight", type='POINT')
lamp_light.energy = 85.0
lamp_light.color = (1.0, 0.68, 0.32)
lamp_light.shadow_soft_size = 0.18
lamp_obj = bpy.data.objects.new("DeskLampLight", lamp_light)
scene.collection.objects.link(lamp_obj)
lamp_obj.location = (lamp_x, lamp_y, desk_z + 0.42)

# 3. Subtle warm rim fill for right bookshelf & astrolabe
fill_data = bpy.data.lights.new("ShelfWarmFill", type='AREA')
fill_data.energy = 38.0
fill_data.color = (0.95, 0.72, 0.45)
fill_data.size = 1.4
fill_obj = bpy.data.objects.new("ShelfWarmFill", fill_data)
scene.collection.objects.link(fill_obj)
fill_obj.location = (2.1, 2.2, 2.5)
fill_obj.rotation_euler = Euler((math.radians(-62), 0, math.radians(155)), 'XYZ')

# 4. Soft ambient cool bounce from front
bounce_data = bpy.data.lights.new("CoolBounce", type='AREA')
bounce_data.energy = 28.0
bounce_data.color = (0.52, 0.66, 0.92)
bounce_data.size = 3.5
bounce_obj = bpy.data.objects.new("CoolBounce", bounce_data)
scene.collection.objects.link(bounce_obj)
bounce_obj.location = (0.0, -0.5, 2.1)
bounce_obj.rotation_euler = Euler((math.radians(-85), 0, math.radians(180)), 'XYZ')

# --- Camera (16:9 VTuber Studio Framing showing desk, warm lamp, astrolabe & moonlit window) ---
cam_data = bpy.data.cameras.new("StudioCamera")
cam_data.lens = 28.0
cam_data.dof.use_dof = True
cam_data.dof.focus_distance = 2.05
cam_data.dof.aperture_fstop = 2.8
cam_obj = bpy.data.objects.new("StudioCamera", cam_data)
scene.collection.objects.link(cam_obj)
cam_obj.location = (0.0, -0.58, 1.48)
# Aim gently downward to frame both moonlit window and antique desk props
direction = Vector((0.02, 3.4, 1.40)) - cam_obj.location
cam_obj.rotation_euler = direction.to_track_quat('-Z', 'Y').to_euler()
scene.camera = cam_obj

# Save .blend project & render 1080p backdrop
blend_path = r"D:\my-vtuber\blender\studio_mansion.blend"
render_path = r"D:\my-vtuber\blender\studio_mansion_1080p.png"
bpy.ops.wm.save_as_mainfile(filepath=blend_path)
scene.render.filepath = render_path
bpy.ops.render.render(write_still=True)
print("STUDIO_BUILD_AND_RENDER_COMPLETE:", render_path)
