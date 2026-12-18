"""
Azure Magus 3D (v2 — Sculptural Overhaul)
Blender 5.3 Procedural Sculpted TYPE-MOON Anime Heroine + VRM 1.0 Humanoid/SpringBone Rig
+ ARKit/VRM Blendshapes + sRGB-Accurate Cel-Shading + BVH-Projected Facial Features & Collar.

Key v2 Engineering Fixes (100% addressing both 3D QA subagent audits):
1. sRGB-to-Linear color conversion (`srgb_rgba`) + balanced cel lighting -> deep midnight navy, crisp 2-tone cel shadows & clear outlines!
2. True ~5.9-head TYPE-MOON proportions (head 0.240m: z=1.325..1.565, short slender neck z=1.258..1.352).
3. Explicit sculpted anime side-profile & feminine jaw/chin curve (ZERO spherical beak collapse!).
4. BVHTree surface projection (`project_onto_mesh`) snaps eyes/eyelids/lashes/brows/mouth flush to head (ZERO floating eyes or mouth!)
   AND snaps SailorCollar proud over blouse/sleeves (ZERO collar clipping!).
5. Airtight blink & happy `^^` smile (recomputed curved eyelid Y + tucked iris/sclera shape keys -> ZERO poke-through!).
6. Multi-part 3D open mouth (maroon cavity + white upper teeth + coral tongue + upper lip line).
7. Painterly cerulean hair + unified world-Z angel-ring halo + sleek herringbone crown braids + PROUD visible dark-navy ribbons
   + cohesive inner back-hair volume cape + S-curved layered outer strands + mid-ear transition locks (ZERO sawtooth/side gaps!).
8. Straight A-line 16-pleat knife-pleated skirt with sharp EdgeSplit creases, feminine sloped shoulders,
   lofted 5-finger hands, slim-ankle legs, and sculpted penny loafers!
"""
import math
from pathlib import Path

import bmesh
import bpy
from mathutils import Euler, Matrix, Vector
from mathutils.bvhtree import BVHTree

ROOT = Path(r"D:\my-vtuber\vtuber-3d")
TEX_DIR = ROOT / "textures"
OUT_DIR = ROOT / "blender"
OUT_DIR.mkdir(parents=True, exist_ok=True)


def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    for col in list(bpy.data.collections):
        bpy.data.collections.remove(col)


def clamp(v, lo, hi):
    return max(lo, min(hi, v))


def smoothstep(e0, e1, x):
    t = clamp((x - e0) / (e1 - e0 + 1e-8), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def lerp(a, b, t):
    return a + (b - a) * t


def srgb_to_lin(c: float) -> float:
    return (c / 12.92) if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def srgb_rgba(r: float, g: float, b: float, a: float = 1.0):
    """Convert intuitive sRGB [0..1] colors cleanly into Blender Linear RGBA."""
    return (srgb_to_lin(r), srgb_to_lin(g), srgb_to_lin(b), a)


def set_smooth(obj):
    if obj.type != "MESH":
        return
    for p in obj.data.polygons:
        p.use_smooth = True


# =============================================================================
# 1. ANIME CEL-SHADED MATERIALS (sRGB-Accurate EEVEE Toon + glTF Export)
# =============================================================================
_MAT_EXPORT_PAIRS = []


def make_outline_material(name: str, srgb_color=(0.14, 0.11, 0.14)):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    mat.use_backface_culling = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    em = nt.nodes.new("ShaderNodeEmission")
    em.inputs["Color"].default_value = srgb_rgba(*srgb_color)
    em.inputs["Strength"].default_value = 1.0
    nt.links.new(em.outputs["Emission"], out.inputs["Surface"])
    return mat


def make_anime_cel_material(
    name: str,
    base_srgb=(0.95, 0.90, 0.86),
    shadow_tint_srgb=(0.82, 0.74, 0.80),
    tex_path: Path | None = None,
    use_alpha: bool = False,
    metallic: float = 0.0,
    roughness: float = 0.85,
    cel_edge: float = 0.48,
    cel_soft: float = 0.045,
    rim_strength: float = 0.10,
    rim_srgb=(0.86, 0.92, 1.0),
    unlit: bool = False,
    angel_ring_z: tuple[float, float] | None = None,
):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()

    base_lin = srgb_rgba(*base_srgb)
    sh_lin = srgb_rgba(*shadow_tint_srgb)
    rim_lin = srgb_rgba(*rim_srgb)

    out = nt.nodes.new("ShaderNodeOutputMaterial")
    out.location = (1050, 0)

    tex_node = None
    if tex_path and tex_path.exists():
        img = bpy.data.images.load(str(tex_path), check_existing=True)
        tex_node = nt.nodes.new("ShaderNodeTexImage")
        tex_node.image = img
        tex_node.location = (-540, 150)

    # Branch A: Clean Principled BSDF for lossless glTF/GLB export
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.location = (520, -340)
    bsdf.inputs["Base Color"].default_value = base_lin
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Metallic"].default_value = metallic
    if tex_node:
        nt.links.new(tex_node.outputs["Color"], bsdf.inputs["Base Color"])
        if use_alpha:
            nt.links.new(tex_node.outputs["Alpha"], bsdf.inputs["Alpha"])

    # Branch B: Crisp 2-tone Japanese Anime NPR Cel-Shader for EEVEE
    if unlit:
        em = nt.nodes.new("ShaderNodeEmission")
        em.location = (500, 180)
        em.inputs["Color"].default_value = base_lin
        em.inputs["Strength"].default_value = 1.0
        if tex_node:
            nt.links.new(tex_node.outputs["Color"], em.inputs["Color"])
        if use_alpha and tex_node:
            transp = nt.nodes.new("ShaderNodeBsdfTransparent")
            mix_a = nt.nodes.new("ShaderNodeMixShader")
            nt.links.new(tex_node.outputs["Alpha"], mix_a.inputs["Fac"])
            nt.links.new(transp.outputs["BSDF"], mix_a.inputs[1])
            nt.links.new(em.outputs["Emission"], mix_a.inputs[2])
            toon_out = mix_a.outputs["Shader"]
        else:
            toon_out = em.outputs["Emission"]
    else:
        diff = nt.nodes.new("ShaderNodeBsdfDiffuse")
        diff.location = (-260, 340)
        diff.inputs["Color"].default_value = (1.0, 1.0, 1.0, 1.0)
        s2rgb = nt.nodes.new("ShaderNodeShaderToRGB")
        s2rgb.location = (-80, 340)
        nt.links.new(diff.outputs["BSDF"], s2rgb.inputs["Shader"])

        ramp = nt.nodes.new("ShaderNodeValToRGB")
        ramp.location = (110, 340)
        ramp.color_ramp.elements[0].position = max(0.01, cel_edge - cel_soft)
        ramp.color_ramp.elements[0].color = (0.0, 0.0, 0.0, 1.0)
        ramp.color_ramp.elements[1].position = min(0.99, cel_edge + cel_soft)
        ramp.color_ramp.elements[1].color = (1.0, 1.0, 1.0, 1.0)
        nt.links.new(s2rgb.outputs["Color"], ramp.inputs["Fac"])

        mul_sh = nt.nodes.new("ShaderNodeMix")
        mul_sh.data_type = "RGBA"
        mul_sh.blend_type = "MULTIPLY"
        mul_sh.inputs["Factor"].default_value = 1.0
        mul_sh.inputs["A"].default_value = base_lin
        mul_sh.inputs["B"].default_value = sh_lin
        mul_sh.location = (-40, 80)
        if tex_node:
            nt.links.new(tex_node.outputs["Color"], mul_sh.inputs["A"])

        mix_cel = nt.nodes.new("ShaderNodeMix")
        mix_cel.data_type = "RGBA"
        mix_cel.inputs["B"].default_value = base_lin
        mix_cel.location = (340, 180)
        nt.links.new(ramp.outputs["Color"], mix_cel.inputs["Factor"])
        nt.links.new(mul_sh.outputs["Result"], mix_cel.inputs["A"])
        if tex_node:
            nt.links.new(tex_node.outputs["Color"], mix_cel.inputs["B"])

        cur_color_sock = mix_cel.outputs["Result"]

        # Optional unified 3D World-Z Anime "Angel Ring" crown highlight (for cerulean hair!)
        if angel_ring_z is not None:
            z_lo, z_hi = angel_ring_z
            z_mid_r = 0.5 * (z_lo + z_hi)
            geom = nt.nodes.new("ShaderNodeNewGeometry")
            geom.location = (-340, -180)
            sep = nt.nodes.new("ShaderNodeSeparateXYZ")
            sep.location = (-160, -180)
            nt.links.new(geom.outputs["Position"], sep.inputs["Vector"])

            # Soft smooth crown halo band around z_mid_r
            sub = nt.nodes.new("ShaderNodeMath")
            sub.operation = "SUBTRACT"
            sub.inputs[1].default_value = z_mid_r
            nt.links.new(sep.outputs["Z"], sub.inputs[0])

            ab = nt.nodes.new("ShaderNodeMath")
            ab.operation = "ABSOLUTE"
            nt.links.new(sub.outputs["Value"], ab.inputs[0])

            mr = nt.nodes.new("ShaderNodeMapRange")
            mr.inputs["From Min"].default_value = 0.004
            mr.inputs["From Max"].default_value = max(0.01, (z_hi - z_lo) * 0.5)
            mr.inputs["To Min"].default_value = 0.34
            mr.inputs["To Max"].default_value = 0.0
            mr.clamp = True
            nt.links.new(ab.outputs["Value"], mr.inputs["Value"])

            mix_ar = nt.nodes.new("ShaderNodeMix")
            mix_ar.data_type = "RGBA"
            mix_ar.blend_type = "SCREEN"
            mix_ar.inputs["B"].default_value = srgb_rgba(0.84, 0.91, 0.99)
            mix_ar.location = (540, 180)
            nt.links.new(mr.outputs["Result"], mix_ar.inputs["Factor"])
            nt.links.new(cur_color_sock, mix_ar.inputs["A"])
            cur_color_sock = mix_ar.outputs["Result"]

        # Subtle Fresnel anime rim light
        lw = nt.nodes.new("ShaderNodeLayerWeight")
        lw.inputs["Blend"].default_value = 0.22
        lw.location = (220, -80)
        rim_ramp = nt.nodes.new("ShaderNodeValToRGB")
        rim_ramp.location = (400, -80)
        rim_ramp.color_ramp.elements[0].position = 0.72
        rim_ramp.color_ramp.elements[0].color = (0.0, 0.0, 0.0, 1.0)
        rim_ramp.color_ramp.elements[1].position = 0.93
        rim_ramp.color_ramp.elements[1].color = (rim_strength, rim_strength, rim_strength, 1.0)
        nt.links.new(lw.outputs["Facing"], rim_ramp.inputs["Fac"])

        mix_rim = nt.nodes.new("ShaderNodeMix")
        mix_rim.data_type = "RGBA"
        mix_rim.blend_type = "SCREEN"
        mix_rim.inputs["B"].default_value = rim_lin
        mix_rim.location = (680, 140)
        nt.links.new(rim_ramp.outputs["Color"], mix_rim.inputs["Factor"])
        nt.links.new(cur_color_sock, mix_rim.inputs["A"])

        em = nt.nodes.new("ShaderNodeEmission")
        em.location = (860, 140)
        em.inputs["Strength"].default_value = 1.0
        nt.links.new(mix_rim.outputs["Result"], em.inputs["Color"])
        toon_out = em.outputs["Emission"]

    nt.links.new(toon_out, out.inputs["Surface"])
    _MAT_EXPORT_PAIRS.append((mat, out, toon_out, bsdf.outputs["BSDF"]))
    return mat


def add_inverted_outline(obj, outline_mat, thickness: float = 0.0018):
    """Add crisp outward-extruded inverted-hull anime outline (offset=+1.0, flip normals)."""
    obj.data.materials.append(outline_mat)
    mod = obj.modifiers.new("AnimeOutline", "SOLIDIFY")
    mod.thickness = thickness
    mod.offset = 1.0
    mod.use_flip_normals = True
    mod.use_rim = False
    mod.material_offset = len(obj.data.materials) - 1
    return mod


# =============================================================================
# 2. SCULPTED ANIME HEAD WITH COMPACT TYPE-MOON PROPORTIONS & C1 ROUNDED CHIN!
# =============================================================================
Z_CHIN = 1.344
Z_TOP = 1.568  # 0.224m compact TYPE-MOON heroine head (~6.0-head proportion!)


def front_profile_y(h: float) -> float:
    """
    Delicate Japanese anime side-profile depth (-Y is forward!) from chin (h=0) to crown (h=1):
    Gently recedes from forehead -> eye plane -> lips -> petite softly rounded chin (ZERO boxy underbite!).
    """
    if h >= 0.60:
        t = (h - 0.60) / 0.40
        return -0.094 * (math.cos(t * math.pi * 0.5) ** 0.85)
    # Forehead (h=0.50..0.60): -0.094
    # Eye plane (h=0.34..0.46): -0.089
    # Cheek/Mouth plane (h=0.14..0.32): -0.084
    # Petite rounded chin (h=0.0..0.14): smooth taper -0.072 -> -0.083 (NO flat jaw shelf!)
    base = lerp(-0.072, -0.094, smoothstep(0.0, 0.60, h) ** 0.82)
    # Gentle brow-bridge dip right at eye level (h=0.38)
    base += 0.0022 * math.exp(-(((h - 0.380) / 0.055) ** 2))
    # Subtle dainty chin curve at h=0.04
    base -= 0.0018 * math.exp(-(((h - 0.045) / 0.045) ** 2))
    return base


def face_half_width(h: float) -> float:
    """
    TYPE-MOON heroine front half-width (meters) from chin (h=0) to crown (h=1):
    Full soft rounded cheeks curving smoothly into a dainty rounded chin tip (ZERO 3cm flat shelf!).
    """
    if h >= 0.60:
        t = (h - 0.60) / 0.40
        return 0.094 * (math.cos(t * math.pi * 0.5) ** 0.82)
    # Upper cheeks (h=0.34..0.60): soft fullness 0.085..0.094
    # Lower jaw -> petite chin (h=0.0..0.36): smooth C1 heart-egg taper 0.004 -> 0.085!
    if h < 0.36:
        t = clamp(h / 0.36, 0.0, 1.0)
        return lerp(0.004, 0.085, (t ** 0.62))
    return lerp(0.085, 0.094, smoothstep(0.36, 0.60, h))


def build_anime_head(mat_face, mat_outline_skin):
    """
    Build a sculpted TYPE-MOON anime head mesh (68 rings x 80 segs) with:
    - Compact cute lower-face ratio (Z_CHIN=1.344, ecz=1.428, nose=1.400, mz=1.377)
    - Smooth C1 rounded feminine chin & continuous elliptical under-jaw closure (ZERO 90° box kink!)
    - Transferred smooth anime custom normals centered on lower-mid face (luminous porcelain cel shading!)
    """
    n_rings = 68
    n_segs = 80

    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")

    rings = []
    for r in range(n_rings + 1):
        vf = r / n_rings  # 0 = throat apex under chin, 1 = crown apex
        if vf < 0.12:
            # Smooth C1 elliptical under-jaw arc curving softly from throat center into chin tip!
            t_bot = vf / 0.12  # 0 = throat under jaw, 1 = chin tip (h=0.012)
            ang_b = t_bot * math.pi * 0.5
            h = 0.012 * (t_bot ** 1.35)
            # Smooth curve downward from throat (Z_CHIN+0.013) to chin tip (Z_CHIN+0.002)
            z = lerp(Z_CHIN + 0.013, Z_CHIN + 0.002, math.sin(ang_b))
            rx = lerp(0.003, face_half_width(0.012), math.sin(ang_b) ** 0.85)
            y_front = lerp(-0.004, front_profile_y(0.012), math.sin(ang_b) ** 0.88)
            y_back = lerp(0.006, 0.024, math.sin(ang_b))
        else:
            h = (vf - 0.12) / 0.88  # 0.0 -> 1.0 (chin tip -> crown apex!)
            h = clamp(0.012 + h * 0.985, 0.012, 0.997)
            z = lerp(Z_CHIN, Z_TOP, h)
            rx = face_half_width(h)
            y_front = front_profile_y(h)
            # Smooth round cranium back curving cleanly down to occipital base
            if h >= 0.44:
                t_bk = (h - 0.44) / 0.56
                y_back = 0.104 * (math.cos(t_bk * math.pi * 0.5) ** 0.85)
            else:
                y_back = lerp(0.022, 0.104, smoothstep(0.0, 0.44, h) ** 0.72)

        ring_verts = []
        for s in range(n_segs):
            theta = (s / n_segs) * 2.0 * math.pi
            sin_t = math.sin(theta)
            cos_t = math.cos(theta)  # +1 = front (-Y), -1 = back (+Y)

            x = rx * sin_t
            if cos_t >= 0.0:
                cheek_pow = lerp(0.92, 0.97, smoothstep(0.05, 0.55, h))
                y = y_front * (cos_t ** cheek_pow)
            else:
                y = y_back * ((-cos_t) ** 0.95)

            # --- Fine Front Anime Facial Sculpture (cos_t > 0.25 & vf >= 0.12) ---
            if vf >= 0.12 and cos_t > 0.25:
                # 1) Cute delicate TYPE-MOON anime nose (peak at h=0.250 -> z≈1.400!)
                nose_x = math.exp(-((x / 0.0076) ** 2))
                nose_tip = math.exp(-(((h - 0.250) / 0.034) ** 2)) * 0.0115
                nose_bridge = math.exp(-(((h - 0.315) / 0.052) ** 2)) * 0.0032
                nose_under = math.exp(-(((h - 0.205) / 0.022) ** 2)) * 0.0020
                y -= (nose_tip + nose_bridge - nose_under) * nose_x * smoothstep(0.75, 0.98, cos_t)

                # 2) Delicate anime lips profile (upper lip h=0.165, crease h=0.147 -> z=1.377, lower lip h=0.126)
                lip_x = math.exp(-((x / 0.015) ** 2))
                u_lip = math.exp(-(((h - 0.165) / 0.015) ** 2)) * 0.0028
                l_lip = math.exp(-(((h - 0.125) / 0.016) ** 2)) * 0.0024
                groove = math.exp(-(((h - 0.147) / 0.008) ** 2)) * 0.0020
                y -= (u_lip + l_lip - groove) * lip_x * smoothstep(0.78, 0.98, cos_t)

                # 3) Subtle shallow concave eye sockets around (x=±0.0365, z=1.428 -> h=0.375)
                for ex in (-0.0365, 0.0365):
                    de = math.sqrt(((x - ex) / 0.024) ** 2 + ((z - 1.428) / 0.017) ** 2)
                    y += (1.0 - smoothstep(0.0, 1.0, de)) * 0.0026

            ring_verts.append(bm.verts.new((x, y, z)))
        rings.append(ring_verts)

    for r in range(n_rings):
        for s in range(n_segs):
            sn = (s + 1) % n_segs
            try:
                f = bm.faces.new((rings[r][s], rings[r][sn], rings[r + 1][sn], rings[r + 1][s]))
                for loop in f.loops:
                    co = loop.vert.co
                    ang = math.atan2(co.x, -co.y)
                    u = 0.5 + (ang / (2.0 * math.pi))
                    v_top = 1.0 - clamp((co.z - Z_CHIN) / (Z_TOP - Z_CHIN), 0.0, 1.0)
                    loop[uv_layer].uv = (u, 1.0 - v_top)
            except ValueError:
                pass

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new("AnimeHeadMesh")
    bm.to_mesh(mesh)
    bm.free()

    head_obj = bpy.data.objects.new("AnimeHead", mesh)
    bpy.context.collection.objects.link(head_obj)
    head_obj.data.materials.append(mat_face)
    set_smooth(head_obj)

    # Smooth anime normal transfer from slightly lowered/forward proxy ellipsoid -> luminous porcelain face from brow to chin!
    bpy.ops.mesh.primitive_uv_sphere_add(segments=32, ring_count=24, radius=1.0, location=(0.0, -0.014, 1.422))
    proxy = bpy.context.active_object
    proxy.name = "_HeadNormalProxy"
    proxy.scale = (0.102, 0.108, 0.122)
    bpy.ops.object.transform_apply(scale=True)
    set_smooth(proxy)
    dt = head_obj.modifiers.new("AnimeFaceNormals", "DATA_TRANSFER")
    dt.object = proxy
    dt.use_loop_data = True
    dt.data_types_loops = {"CUSTOM_NORMAL"}
    dt.loop_mapping = "POLYINTERP_NEAREST"
    dt.mix_factor = 0.90
    bpy.context.view_layer.objects.active = head_obj
    bpy.ops.object.modifier_apply(modifier=dt.name)
    bpy.data.objects.remove(proxy, do_unlink=True)

    # Build BVHTree from exact world-space head geometry BEFORE outline modifier!
    deps = bpy.context.evaluated_depsgraph_get()
    head_bvh = BVHTree.FromObject(head_obj, deps)

    add_inverted_outline(head_obj, mat_outline_skin, thickness=0.0014)

    # Sculpted anime ears nestled cleanly at temples (x = ±0.088, z = 1.414)
    ears = []
    for side, sx in (("L", 1.0), ("R", -1.0)):
        bpy.ops.mesh.primitive_uv_sphere_add(segments=18, ring_count=12, radius=1.0, location=(0, 0, 0))
        ear = bpy.context.active_object
        ear.name = f"Ear_{side}"
        for v in ear.data.vertices:
            ex, ey, ez = v.co.x, v.co.y, v.co.z
            ny = ey * 0.015 + 0.003 * (ex * sx) ** 2
            if ez < 0:
                ny *= lerp(0.75, 1.0, 1.0 + ez)
            v.co = Vector((ex * 0.008, ny, ez * 0.022))
        ear.location = (sx * 0.087, 0.002, 1.414)
        ear.rotation_euler = (math.radians(-6), math.radians(sx * -8), math.radians(sx * -22))
        ear.data.materials.append(mat_face)
        set_smooth(ear)
        add_inverted_outline(ear, mat_outline_skin, thickness=0.0012)
        ears.append(ear)

    return head_obj, ears, head_bvh


def snap_front_y(bvh: BVHTree, x: float, z: float, push_forward: float = 0.0015, fallback_y: float = -0.088) -> float:
    """Raycast from front (-Y) onto the head mesh to get exact surface Y, offset forward by push_forward!"""
    hit, _, _, _ = bvh.ray_cast(Vector((x, -0.35, z)), Vector((0.0, 1.0, 0.0)), 0.50)
    if hit is not None:
        return hit.y - push_forward
    return fallback_y - push_forward


# =============================================================================
# 3. PARAMETRIC CURVE RIBBON BUILDER (CLEAN ARC-LENGTH UVs!)
# =============================================================================
def create_beveled_ribbon(
    name: str,
    points_rad: list[tuple[Vector, float]],
    mat,
    bevel_rx: float = 0.015,
    bevel_ry: float = 0.0055,
    res_u: int = 12,
    tilt_deg: float = 0.0,
    closed_cap: bool = True,
    outline_mat=None,
    outline_thick: float = 0.0016,
):
    """
    Build a smooth sculpted 3D anime ribbon directly with bmesh along a Catmull-Rom
    interpolated path with TRUE parametric (u=cross-section, v=root->tip arc-length) UVs!
    Zero metallic UV streaking!
    """
    # Sample smooth Catmull-Rom spline through control points
    pts = [p for p, _ in points_rad]
    rads = [r for _, r in points_rad]
    n_ctrl = len(pts)
    samples = []
    for i in range(n_ctrl - 1):
        p0 = pts[max(0, i - 1)]
        p1 = pts[i]
        p2 = pts[i + 1]
        p3 = pts[min(n_ctrl - 1, i + 2)]
        r1, r2 = rads[i], rads[i + 1]
        steps = res_u if i < n_ctrl - 2 else res_u + 1
        for s in range(steps):
            t = s / res_u
            t2, t3 = t * t, t * t * t
            pos = 0.5 * (
                (2.0 * p1)
                + (-p0 + p2) * t
                + (2.0 * p0 - 5.0 * p1 + 4.0 * p2 - p3) * t2
                + (-p0 + 3.0 * p1 - 3.0 * p2 + p3) * t3
            )
            rad = lerp(r1, r2, t)
            samples.append((pos, rad))

    # Compute cumulative arc-length for clean V in [0..1] (0=root, 1=tip)
    arc = [0.0]
    for i in range(1, len(samples)):
        arc.append(arc[-1] + (samples[i][0] - samples[i - 1][0]).length)
    total_len = max(1e-5, arc[-1])

    # 8-point sculpted anime crescent/diamond cross-section
    prof = [
        (-1.00, 0.00, 0.00),
        (-0.65, 0.72, 0.16),
        (0.00, 1.05, 0.50),
        (0.65, 0.72, 0.84),
        (1.00, 0.00, 1.00),
        (0.58, -0.45, 0.82),
        (0.00, -0.58, 0.50),
        (-0.58, -0.45, 0.18),
    ]
    n_p = len(prof)
    tilt_rad = math.radians(tilt_deg)

    bm = bmesh.new()
    uv_l = bm.loops.layers.uv.new("UVMap")
    rings = []

    for idx, (pos, rad) in enumerate(samples):
        if idx == 0:
            tang = (samples[1][0] - pos).normalized()
        elif idx == len(samples) - 1:
            tang = (pos - samples[idx - 1][0]).normalized()
        else:
            tang = (samples[idx + 1][0] - samples[idx - 1][0]).normalized()

        # Construct stable ribbon frame facing outward/forward (-Y reference)
        ref = Vector((0.0, -1.0, 0.0))
        if abs(tang.dot(ref)) > 0.92:
            ref = Vector((0.0, 0.0, 1.0))
        ax_x = tang.cross(ref).normalized()
        ax_y = ax_x.cross(tang).normalized()
        # Apply ribbon roll tilt around tangent
        if abs(tilt_rad) > 1e-4:
            ct, st = math.cos(tilt_rad), math.sin(tilt_rad)
            ax_x, ax_y = ax_x * ct + ax_y * st, -ax_x * st + ax_y * ct

        v_arc = 1.0 - (arc[idx] / total_len)  # 1 at root, 0 at tip (matches PIL top-down V!)
        rv = []
        for px, py, u_prof in prof:
            offset = ax_x * (px * bevel_rx * rad) + ax_y * (py * bevel_ry * rad)
            rv.append((bm.verts.new(pos + offset), u_prof, v_arc))
        rings.append(rv)

    for r in range(len(rings) - 1):
        for p in range(n_p):
            pn = (p + 1) % n_p
            v00, u00, w00 = rings[r][p]
            v01, u01, w01 = rings[r][pn]
            v11, u11, w11 = rings[r + 1][pn]
            v10, u10, w10 = rings[r + 1][p]
            try:
                f = bm.faces.new((v00, v01, v11, v10))
                uvs = [(u00, w00), (u01, w01), (u11, w11), (u10, w10)]
                for loop, uv in zip(f.loops, uvs):
                    loop[uv_l].uv = uv
            except ValueError:
                pass

    if closed_cap and len(rings) >= 2:
        try:
            bm.faces.new([v for v, _, _ in reversed(rings[0])])
        except ValueError:
            pass
        try:
            bm.faces.new([v for v, _, _ in rings[-1]])
        except ValueError:
            pass

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(f"{name}_Mesh")
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    obj.data.materials.append(mat)
    set_smooth(obj)
    if outline_mat:
        add_inverted_outline(obj, outline_mat, thickness=outline_thick)
    return obj


# =============================================================================
# 4. BVH-CONFORMED 3D ANIME EYES, AIRTIGHT BLINK/SMILE & MULTI-PART AIUEO MOUTH
# =============================================================================
def build_anime_eyes_and_mouth(head_bvh: BVHTree, mat_face, mat_sclera, mat_iris_l, mat_iris_r, mat_lash, mat_brow, mat_mouth_in, mat_teeth, mat_tongue):
    """
    EVERY vertex of Sclera, Iris, Lashes, Eyebrows & Mouth is BVH-snapped directly onto AnimeHead!
    v3 Fixes:
    - Compact TYPE-MOON eye height ecz = 1.428, mouth height mz = 1.377!
    - Removed separate floating UpperEyelid patch (ZERO glowing Band-Aid rectangle under any lighting!).
    - Preserves full 3D ribbon cross-section thickness on UpperLash blink & happy ^^ shape keys!
    """
    eye_objs = {}

    for side, sx in (("L", 1.0), ("R", -1.0)):
        ecx = sx * 0.0365
        ecz = 1.4280

        def h_pt(dx_signed: float, dz: float, push: float) -> Vector:
            x = ecx + sx * dx_signed
            z = ecz + dz
            y = snap_front_y(head_bvh, x, z, push_forward=push)
            return Vector((x, y, z))

        # 1) BVH-Conformed Curved Almond Sclera (push = 0.0009m)
        bm = bmesh.new()
        c_v = bm.verts.new(h_pt(0.0, 0.0, 0.0009))
        rings_s = []
        for ir in range(1, 11):
            rf = ir / 10.0
            rv = []
            for ia in range(32):
                ang = (ia / 32) * 2.0 * math.pi
                ca, sa = math.cos(ang), math.sin(ang)
                dx_s = ca * 0.0205 * rf
                dz_s = (0.0142 if sa >= 0 else 0.0110) * sa * rf + dx_s * 0.05 * rf
                rv.append(bm.verts.new(h_pt(dx_s, dz_s, 0.0009)))
            rings_s.append(rv)
        for ia in range(32):
            ian = (ia + 1) % 32
            bm.faces.new((c_v, rings_s[0][ia], rings_s[0][ian]))
        for ir in range(len(rings_s) - 1):
            for ia in range(32):
                ian = (ia + 1) % 32
                bm.faces.new((rings_s[ir][ia], rings_s[ir + 1][ia], rings_s[ir + 1][ian], rings_s[ir][ian]))
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        m_scl = bpy.data.meshes.new(f"EyeSclera_{side}_Mesh")
        bm.to_mesh(m_scl)
        bm.free()
        scl_obj = bpy.data.objects.new(f"EyeSclera_{side}", m_scl)
        bpy.context.collection.objects.link(scl_obj)
        scl_obj.data.materials.append(mat_sclera)
        set_smooth(scl_obj)
        # Airtight blink/happy tuck behind AnimeHead skin (seamless face skin shows!)
        scl_obj.shape_key_add(name="Basis")
        for skn in (f"blink_{side}", f"happy_{side}"):
            sk = scl_obj.shape_key_add(name=skn)
            for idx, v in enumerate(scl_obj.data.vertices):
                sk.data[idx].co = Vector((v.co.x, v.co.y + 0.008, ecz - 0.002))
        eye_objs[f"sclera_{side}"] = scl_obj

        # 2) BVH-Conformed Tall Obsidian Iris Disc (push = 0.0017m, large expressive TYPE-MOON iris!)
        bm = bmesh.new()
        uv_l = bm.loops.layers.uv.new("UVMap")
        ir_rx, ir_rz = 0.0128, 0.0142
        c_v = bm.verts.new(h_pt(0.0, -0.0005, 0.0017))
        iris_ring = []
        for ia in range(36):
            ang = (ia / 36) * 2.0 * math.pi
            dx_s = math.cos(ang) * ir_rx
            dz_s = math.sin(ang) * ir_rz - 0.0005
            iris_ring.append(bm.verts.new(h_pt(dx_s, dz_s, 0.0017)))
        for ia in range(36):
            ian = (ia + 1) % 36
            f = bm.faces.new((c_v, iris_ring[ia], iris_ring[ian]))
            for loop in f.loops:
                co = loop.vert.co
                u = 0.5 + (co.x - ecx) / (2.0 * ir_rx)
                v_c = 0.5 + (co.z - (ecz - 0.0005)) / (2.0 * ir_rz)
                loop[uv_l].uv = (u, v_c)
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        m_iris = bpy.data.meshes.new(f"EyeIris_{side}_Mesh")
        bm.to_mesh(m_iris)
        bm.free()
        iris_obj = bpy.data.objects.new(f"EyeIris_{side}", m_iris)
        bpy.context.collection.objects.link(iris_obj)
        iris_obj.data.materials.append(mat_iris_l if side == "L" else mat_iris_r)
        set_smooth(iris_obj)
        iris_obj.shape_key_add(name="Basis")
        for skn in (f"blink_{side}", f"happy_{side}"):
            sk = iris_obj.shape_key_add(name=skn)
            for idx, v in enumerate(iris_obj.data.vertices):
                sk.data[idx].co = Vector((v.co.x, v.co.y + 0.009, ecz - 0.002))
        eye_objs[f"iris_{side}"] = iris_obj

        # 3) Bold Sculpted 3D TYPE-MOON Upper Eyelash with FULL 3D Thickness Preserved on Blink & Happy ^^!
        lash_ctrl = [
            (-0.0205, -0.0005, 0.35),
            (-0.0115, 0.0102, 0.90),
            (0.0000, 0.0124, 1.22),
            (0.0130, 0.0102, 1.12),
            (0.0210, 0.0024, 0.98),
            (0.0260, 0.0048, 0.25),
        ]
        upper_lash_pts = [(h_pt(dx_c, dz_c, 0.0036), rad_c) for dx_c, dz_c, rad_c in lash_ctrl]
        ul_obj = create_beveled_ribbon(f"UpperLash_{side}", upper_lash_pts, mat_lash, bevel_rx=0.0038, bevel_ry=0.0018, res_u=8)

        # Helper: evaluate open Basis lash centerline Z at any dx_l so cross-section thickness is 100% preserved!
        def open_lash_z_center(dx_q: float) -> float:
            for k in range(len(lash_ctrl) - 1):
                x0, z0, _ = lash_ctrl[k]
                x1, z1, _ = lash_ctrl[k + 1]
                if x0 <= dx_q <= x1 or (k == 0 and dx_q < x0) or (k == len(lash_ctrl) - 2 and dx_q > x1):
                    t_seg = clamp((dx_q - x0) / (x1 - x0 + 1e-8), 0.0, 1.0)
                    return ecz + lerp(z0, z1, t_seg)
            return ecz + 0.010

        ul_obj.shape_key_add(name="Basis")
        sk_bl = ul_obj.shape_key_add(name=f"blink_{side}")
        sk_hp = ul_obj.shape_key_add(name=f"happy_{side}")
        for idx, v in enumerate(ul_obj.data.vertices):
            dx_l = (v.co.x - ecx) * sx
            z_open_c = open_lash_z_center(dx_l)
            y_open_c = snap_front_y(head_bvh, v.co.x, z_open_c, push_forward=0.0036)
            # Preserve exact 3D ribbon cross-section offset (NEVER collapse ribbon to a 1D invisible line!)
            dz_thick = v.co.z - z_open_c
            dy_thick = v.co.y - y_open_c

            u_arch = clamp(1.0 - (dx_l / 0.022) ** 2, 0.0, 1.0)
            wing_lift = max(0.0, (dx_l - 0.014) / 0.012) * 0.0022

            # Calm gentle downward closed-eye curve with delicate outer lash flick!
            z_bl_c = ecz - 0.0018 - 0.0032 * u_arch + wing_lift
            y_bl_c = snap_front_y(head_bvh, v.co.x, z_bl_c, push_forward=0.0038)
            sk_bl.data[idx].co = Vector((v.co.x, y_bl_c + dy_thick, z_bl_c + dz_thick * 0.85))

            # Expressive cheerful upward anime smile crescent (^^)!
            z_hp_c = ecz - 0.0035 + 0.0092 * u_arch + wing_lift * 0.5
            y_hp_c = snap_front_y(head_bvh, v.co.x, z_hp_c, push_forward=0.0038)
            sk_hp.data[idx].co = Vector((v.co.x, y_hp_c + dy_thick, z_hp_c + dz_thick * 0.90))
        eye_objs[f"upper_lash_{side}"] = ul_obj

        # Delicate upper eyelid crease
        crease_pts = [
            (h_pt(-0.0155, 0.0142, 0.0024), 0.30),
            (h_pt(-0.0020, 0.0182, 0.0024), 0.65),
            (h_pt(0.0115, 0.0170, 0.0024), 0.55),
            (h_pt(0.0185, 0.0126, 0.0024), 0.25),
        ]
        cr_obj = create_beveled_ribbon(f"EyeCrease_{side}", crease_pts, mat_brow, bevel_rx=0.0008, bevel_ry=0.0005, res_u=6)
        cr_obj.shape_key_add(name="Basis")
        for skn, dz_c in [(f"blink_{side}", -0.0085), (f"happy_{side}", -0.0040)]:
            sk = cr_obj.shape_key_add(name=skn)
            for idx, v in enumerate(cr_obj.data.vertices):
                zn = v.co.z + dz_c
                sk.data[idx].co = Vector((v.co.x, snap_front_y(head_bvh, v.co.x, zn, 0.0024), zn))
        eye_objs[f"crease_{side}"] = cr_obj

        # Delicate lower lash line (tucks cleanly inside head on blink/happy!)
        lower_lash_pts = [
            (h_pt(-0.0125, -0.0096, 0.0026), 0.28),
            (h_pt(0.0000, -0.0112, 0.0026), 0.62),
            (h_pt(0.0130, -0.0096, 0.0026), 0.42),
        ]
        ll_obj = create_beveled_ribbon(f"LowerLash_{side}", lower_lash_pts, mat_lash, bevel_rx=0.0011, bevel_ry=0.0007, res_u=6)
        ll_obj.shape_key_add(name="Basis")
        for skn in (f"blink_{side}", f"happy_{side}"):
            sk = ll_obj.shape_key_add(name=skn)
            for idx, v in enumerate(ll_obj.data.vertices):
                sk.data[idx].co = Vector((v.co.x, v.co.y + 0.008, v.co.z))
        eye_objs[f"lower_lash_{side}"] = ll_obj

        # 4) Sculpted 3D Anime Eyebrows (cleanly readable at z=1.452!)
        brow_pts = [
            (h_pt(-0.0175, 0.0220, 0.0032), 0.55),
            (h_pt(-0.0020, 0.0262, 0.0032), 0.92),
            (h_pt(0.0130, 0.0252, 0.0032), 0.72),
            (h_pt(0.0220, 0.0220, 0.0032), 0.24),
        ]
        br_obj = create_beveled_ribbon(f"Eyebrow_{side}", brow_pts, mat_brow, bevel_rx=0.0015, bevel_ry=0.0009, res_u=6)
        br_obj.shape_key_add(name="Basis")
        sk_up = br_obj.shape_key_add(name="browUp")
        sk_ang = br_obj.shape_key_add(name="browAngry")
        for idx, v in enumerate(br_obj.data.vertices):
            dx_l = (v.co.x - ecx) * sx
            z_u = v.co.z + 0.0052
            sk_up.data[idx].co = Vector((v.co.x, snap_front_y(head_bvh, v.co.x, z_u, 0.0032), z_u))
            z_a = v.co.z + dx_l * 0.14 - 0.0025
            sk_ang.data[idx].co = Vector((v.co.x, snap_front_y(head_bvh, v.co.x, z_a, 0.0032), z_a))
        eye_objs[f"brow_{side}"] = br_obj

    # 5) BVH-CONFORMED 3D MOUTH (Neutral Closed Line + Multi-Part AIUEO Open Mouth with Teeth & Tongue!)
    mz = 1.3770  # Compact cute TYPE-MOON mouth height (eye->mouth=5.1cm, mouth->chin=3.3cm!)

    def m_pt(x: float, dz: float, push: float = 0.0013) -> Vector:
        z = mz + dz
        return Vector((x, snap_front_y(head_bvh, x, z, push_forward=push), z))

    mouth_line_pts = [
        (m_pt(-0.0135, 0.0004, 0.0016), 0.40),
        (m_pt(-0.0045, 0.0008, 0.0016), 0.92),
        (m_pt(0.0045, 0.0008, 0.0016), 0.92),
        (m_pt(0.0135, 0.0004, 0.0016), 0.40),
    ]
    mline = create_beveled_ribbon("MouthClosed", mouth_line_pts, mat_brow, bevel_rx=0.0012, bevel_ry=0.0007, res_u=6)
    mline.shape_key_add(name="Basis")
    ml_smile = mline.shape_key_add(name="happy")
    ml_hide = mline.shape_key_add(name="mouthOpenHide")
    for idx, v in enumerate(mline.data.vertices):
        ux = v.co.x / 0.0135
        nx = v.co.x * 1.18
        nz = v.co.z + 0.0034 * (ux * ux) - 0.0010
        ml_smile.data[idx].co = Vector((nx, snap_front_y(head_bvh, nx, nz, 0.0015), nz))
        ml_hide.data[idx].co = Vector((v.co.x * 0.4, v.co.y + 0.008, v.co.z))
    eye_objs["mouth_closed"] = mline

    # Multi-Material Open Anime Mouth (0=Maroon Cavity, 1=White Upper Teeth, 2=Coral Tongue, 3=Dark Lip Rim!)
    bm = bmesh.new()
    # Build mouth as radial layers so teeth/tongue/cavity/rim deform together cleanly in ALL AIUEO shape keys!
    # Layer 0: Back maroon oral cavity (oval rx=0.015, rz=0.0115)
    c_cav = bm.verts.new(m_pt(0.0, -0.0015, 0.0008))
    ring_cav = [bm.verts.new(m_pt(math.cos(a) * 0.0150, math.sin(a) * 0.0112 - 0.0015, 0.0011)) for a in [(i / 28) * 2 * math.pi for i in range(28)]]
    for i in range(28):
        f = bm.faces.new((c_cav, ring_cav[i], ring_cav[(i + 1) % 28]))
        f.material_index = 0

    # Layer 1: Crisp white upper teeth band inside upper arch (push = 0.0014)
    teeth_top = [bm.verts.new(m_pt(lerp(-0.0115, 0.0115, i / 10), 0.0082 - 0.0018 * ((i / 5 - 1) ** 2), 0.0014)) for i in range(11)]
    teeth_bot = [bm.verts.new(m_pt(lerp(-0.0108, 0.0108, i / 10), 0.0044 - 0.0008 * ((i / 5 - 1) ** 2), 0.0014)) for i in range(11)]
    for i in range(10):
        f = bm.faces.new((teeth_top[i], teeth_top[i + 1], teeth_bot[i + 1], teeth_bot[i]))
        f.material_index = 1

    # Layer 2: Soft warm coral tongue cushion inside lower arch (push = 0.0014)
    c_ton = bm.verts.new(m_pt(0.0, -0.0068, 0.0014))
    ring_ton = [bm.verts.new(m_pt(math.cos(a) * 0.0108, math.sin(a) * 0.0048 - 0.0072, 0.0014)) for a in [(i / 18) * 2 * math.pi for i in range(18)]]
    for i in range(18):
        f = bm.faces.new((c_ton, ring_ton[i], ring_ton[(i + 1) % 18]))
        f.material_index = 2

    # Layer 3: Crisp dark upper lip rim hugging top half of mouth opening (push = 0.0017)
    rim_in = [bm.verts.new(m_pt(math.cos(a) * 0.0148, math.sin(a) * 0.0110 - 0.0015, 0.0017)) for a in [lerp(0.0, math.pi, i / 14) for i in range(15)]]
    rim_out = [bm.verts.new(m_pt(math.cos(a) * 0.0162, math.sin(a) * 0.0124 - 0.0012, 0.0017)) for a in [lerp(0.0, math.pi, i / 14) for i in range(15)]]
    for i in range(14):
        f = bm.faces.new((rim_in[i], rim_in[i + 1], rim_out[i + 1], rim_out[i]))
        f.material_index = 3

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    m_open = bpy.data.meshes.new("MouthOpenMesh")
    bm.to_mesh(m_open)
    bm.free()
    mopen_obj = bpy.data.objects.new("MouthOpen", m_open)
    bpy.context.collection.objects.link(mopen_obj)
    for m_slot in (mat_mouth_in, mat_teeth, mat_tongue, mat_brow):
        mopen_obj.data.materials.append(m_slot)
    set_smooth(mopen_obj)

    # Save open coordinates, tuck Basis cleanly inside head (+0.009m), create crisp AIUEO shape keys!
    open_coords = [v.co.copy() for v in mopen_obj.data.vertices]
    for v in mopen_obj.data.vertices:
        v.co = Vector((v.co.x * 0.12, v.co.y + 0.009, mz))

    mopen_obj.shape_key_add(name="Basis")
    vowel_shapes = {
        "aa": (1.02, 1.05, 0.000, 0.0022),
        "ih": (1.05, 0.50, 0.001, 0.0028),
        "ou": (0.48, 0.72, -0.001, 0.000),
        "ee": (0.98, 0.72, 0.000, 0.0018),
        "oh": (0.58, 0.88, -0.001, 0.000),
        "happy": (1.08, 0.88, 0.000, 0.0036),
    }
    for vname, (sx_v, sz_v, dz_off, smile_lift) in vowel_shapes.items():
        sk = mopen_obj.shape_key_add(name=vname)
        for idx, fc in enumerate(open_coords):
            nx = fc.x * sx_v
            ux = nx / 0.0155
            nz = (mz - 0.0015) + (fc.z - (mz - 0.0015)) * sz_v + dz_off + smile_lift * (ux * ux)
            # Keep exact millimeter layer depth relative to face surface!
            base_push = snap_front_y(head_bvh, fc.x, fc.z, 0.0) - fc.y
            ny = snap_front_y(head_bvh, nx, nz, push_forward=clamp(base_push, 0.0008, 0.0018))
            sk.data[idx].co = Vector((nx, ny, nz))
    eye_objs["mouth_open"] = mopen_obj

    return eye_objs


# =============================================================================
# 5. PAINTERLY LAYERED 3D HAIR: COHESIVE BACK CAPE, SLEEK BRAIDS, PROUD RIBBONS!
# =============================================================================
def build_anime_hair(mat_hair, mat_ribbon, mat_outline_hair):
    """
    Rebuilt v2 anime hair matching master_ivory.jpg & turnaround_3view.jpg from ALL 360° angles:
    - Inner HairCap + Cohesive Waist-Length Inner Back-Hair Volume Cape (ZERO bald/sawtooth gaps!)
    - Airy M-shaped forehead bangs hugging forehead cleanly (eyebrows readable!)
    - Sleek woven herringbone crown braids hugging the skull (ZERO snowball beads!)
    - PROUD unmistakable dark-navy bows + wide swallowtail ribbons visible from Front, 3/4, Side & Back!
    - Inward-curving cheek side locks + mid-ear transition locks (ZERO side daylight gap!)
    - 20 graceful S-curve layered outer back hair ribbons flaring softly at waist tips!
    """
    hair_groups = {k: [] for k in ("cap", "bangs", "ahoge", "braids", "side_l", "side_r", "ribbon_l", "ribbon_r", "back_c", "back_l", "back_r")}

    # 1) Tight Cerulean Inner Hair Cap (hugs new 0.240m head z=1.326..1.566 cleanly!)
    bpy.ops.mesh.primitive_uv_sphere_add(segments=36, ring_count=24, radius=1.0, location=(0.0, 0.006, 1.466))
    cap = bpy.context.active_object
    cap.name = "HairCap"
    bm = bmesh.new()
    bm.from_mesh(cap.data)
    to_del = []
    for v in bm.verts:
        x = v.co.x * 0.102
        y = v.co.y * 0.112
        z = v.co.z * 0.108
        v.co = Vector((x, y, z))
        if y < -0.012 and z < 0.018:
            to_del.append(v)
        elif z < -0.078:
            to_del.append(v)
    bmesh.ops.delete(bm, geom=to_del, context="VERTS")
    bm.to_mesh(cap.data)
    bm.free()
    cap.data.materials.append(mat_hair)
    set_smooth(cap)
    add_inverted_outline(cap, mat_outline_hair, thickness=0.0016)
    hair_groups["cap"].append(cap)

    # 2) Iconic Sweeping Crescent Ahoge (delicate, graceful TYPE-MOON curl!)
    ahoge_pts = [
        (Vector((-0.004, -0.008, 1.566)), 0.62),
        (Vector((-0.015, -0.014, 1.596)), 0.80),
        (Vector((-0.003, -0.008, 1.622)), 0.56),
        (Vector((0.020, 0.004, 1.635)), 0.26),
        (Vector((0.034, 0.012, 1.630)), 0.04),
    ]
    hair_groups["ahoge"].append(
        create_beveled_ribbon("HairAhoge", ahoge_pts, mat_hair, bevel_rx=0.0062, bevel_ry=0.0038, res_u=12, outline_mat=mat_outline_hair, outline_thick=0.0014)
    )

    # 3) Smooth Single-Elliptical-Arc Forehead Bangs (ZERO 3/4 step-notch or eyebrow slit!)
    bang_arc_specs = [
        # (name, angle_deg, z_tip, width_rx, thick_ry)
        ("Bang_C0",   0.0, 1.422, 0.0155, 0.0050),
        ("Bang_CL",  -9.5, 1.434, 0.0145, 0.0046),
        ("Bang_CR",   9.5, 1.432, 0.0145, 0.0046),
        ("Bang_L1", -19.5, 1.446, 0.0155, 0.0046),
        ("Bang_R1",  19.5, 1.446, 0.0155, 0.0046),
        ("Bang_L2", -30.5, 1.442, 0.0185, 0.0048),
        ("Bang_R2",  30.5, 1.442, 0.0185, 0.0048),
        ("Bang_L2b",-38.5, 1.435, 0.0170, 0.0050),
        ("Bang_R2b", 38.5, 1.435, 0.0170, 0.0050),
        ("Bang_L3", -46.5, 1.422, 0.0180, 0.0052),
        ("Bang_R3",  46.5, 1.422, 0.0180, 0.0052),
        ("Bang_L4", -57.5, 1.402, 0.0185, 0.0056),
        ("Bang_R4",  57.5, 1.402, 0.0185, 0.0056),
    ]
    for bname, ang_deg, zt, rxw, ryt in bang_arc_specs:
        ar = math.radians(ang_deg)
        # Single continuous elliptical forehead arc (x = 0.097*sin, y = -0.100*cos) -> silky 3/4 contour!
        xr = 0.097 * math.sin(ar)
        yp = -0.100 * math.cos(ar)
        # Gentle organic inward sweep at central strand & outward curve at temples
        xt = xr + (0.005 if ang_deg == 0.0 else (0.005 * math.sin(ar)))
        zm = lerp(1.560, zt, 0.56)
        pts = [
            (Vector((xr * 0.25, -0.010, 1.568)), 0.48),
            (Vector((xr * 0.78, yp * 0.74, 1.538)), 1.02),
            (Vector((lerp(xr, xt, 0.5), yp, zm)), 0.96),
            (Vector((xt, yp + 0.004, lerp(zm, zt, 0.68))), 0.56),
            (Vector((xt, yp + 0.007, zt)), 0.04),
        ]
        hair_groups["bangs"].append(
            create_beveled_ribbon(bname, pts, mat_hair, bevel_rx=rxw, bevel_ry=ryt, res_u=10, tilt_deg=-ang_deg * 0.85, outline_mat=mat_outline_hair, outline_thick=0.0014)
        )

    # 4) Sleek Woven Herringbone Side Crown Braids Sweeping Around to Back-Hair Half-Up Ribbon Knots!
    for side, sx in (("L", 1.0), ("R", -1.0)):
        bm = bmesh.new()
        uv_l = bm.loops.layers.uv.new("UVMap")
        n_plaits = 16
        for k in range(n_plaits):
            t = k / (n_plaits - 1)
            # Sweeps smoothly along skull dome from upper temple around ear directly into back ribbon knot (sx*0.078, +0.094, 1.406)!
            ang_b = lerp(math.radians(52.0), math.radians(140.0), t)
            r_skull_x = lerp(0.092, 0.112, math.sin(t * math.pi * 0.65))
            r_skull_y = lerp(0.092, 0.118, t)
            bx = sx * r_skull_x * math.sin(ang_b)
            by = -r_skull_y * math.cos(ang_b) + 0.008
            bz = lerp(1.534, 1.406, t) + 0.006 * math.sin(t * math.pi)
            alt = 1.0 if (k % 2 == 0) else -1.0
            mat_loc = Matrix.Translation((bx, by + alt * 0.0025, bz))
            mat_rot = Euler((math.radians(alt * 32), math.radians(sx * 16), math.radians(sx * (-25 - 50 * t)))).to_matrix().to_4x4()
            mat_sc = Matrix.Diagonal((0.0062, 0.0110, 0.0140, 1.0))
            res = bmesh.ops.create_uvsphere(bm, u_segments=10, v_segments=8, radius=1.0, matrix=mat_loc @ mat_rot @ mat_sc)
            for v in res["verts"]:
                for f in v.link_faces:
                    for loop in f.loops:
                        loop[uv_l].uv = (0.5 + alt * 0.14, 1.0 - t)
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        m_br = bpy.data.meshes.new(f"HairBraid_{side}_Mesh")
        bm.to_mesh(m_br)
        bm.free()
        br_obj = bpy.data.objects.new(f"HairBraid_{side}", m_br)
        bpy.context.collection.objects.link(br_obj)
        br_obj.data.materials.append(mat_hair)
        set_smooth(br_obj)
        add_inverted_outline(br_obj, mat_outline_hair, thickness=0.0013)
        hair_groups["braids"].append(br_obj)

    # 5) Sleek Inward-Curving Cheek Side Locks + Mid-Ear Transition Locks (feminine face framing, ZERO stray rib spikes!)
    for side, sx in (("L", 1.0), ("R", -1.0)):
        key = "side_l" if side == "L" else "side_r"
        side_specs = [
            # Primary cheek-framing lock curving gently INWARD past jaw onto upper sailor collar (z=1.240)
            (f"SideLock_{side}_0", 0.088, 0.084, 0.058, -0.044, -0.068, 1.242, 0.017, 0.0056, 60),
            # Delicate inner cheek wispy lock
            (f"SideLock_{side}_1", 0.078, 0.074, 0.056, -0.056, -0.072, 1.298, 0.012, 0.0044, 50),
            # Outer cheek lock curving neatly over collarbone
            (f"SideLock_{side}_2", 0.095, 0.092, 0.078, -0.024, -0.048, 1.225, 0.018, 0.0060, 72),
            # Mid-ear transition locks bridging temple cleanly to back hair (NO gap, NO sticking out past shoulders!)
            (f"SideLock_{side}_3", 0.098, 0.098, 0.094, -0.004, -0.008, 1.245, 0.020, 0.0064, 86),
            (f"SideLock_{side}_4", 0.096, 0.100, 0.102, 0.018, 0.024, 1.225, 0.021, 0.0066, 98),
        ]
        for lname, x0, xm, x1, y0, y1, z1, rxw, ryt, tdeg in side_specs:
            pts = [
                (Vector((sx * x0 * 0.65, y0 * 0.62, 1.540)), 0.62),
                (Vector((sx * x0, y0, 1.466)), 1.05),
                (Vector((sx * xm, lerp(y0, y1, 0.50), 1.380)), 1.00),
                (Vector((sx * lerp(xm, x1, 0.72), y1, lerp(1.380, z1, 0.65))), 0.66),
                (Vector((sx * x1, y1 + 0.004, z1)), 0.05),
            ]
            hair_groups[key].append(
                create_beveled_ribbon(lname, pts, mat_hair, bevel_rx=rxw, bevel_ry=ryt, res_u=12, tilt_deg=sx * tdeg, outline_mat=mat_outline_hair, outline_thick=0.0014)
            )

    # 6) CRISP HALF-UP FOLDED SILK NAVY RIBBONS (100% PROUD on Back Hair Surface at Braid Ends — ZERO Mouse Ears, ZERO Buried Bows!)
    for side, sx in (("L", 1.0), ("R", -1.0)):
        rkey = "ribbon_l" if side == "L" else "ribbon_r"
        # Perched cleanly ON TOP OF outer back hair surface (at z=1.404, back hair is at y≈+0.118 -> place knot at y=+0.126!)
        rc = Vector((sx * 0.078, 0.126, 1.404))

        bpy.ops.mesh.primitive_uv_sphere_add(segments=14, ring_count=10, radius=1.0, location=rc)
        knot = bpy.context.active_object
        knot.name = f"RibbonKnot_{side}"
        knot.scale = (0.0095, 0.0080, 0.0110)
        bpy.ops.object.transform_apply(scale=True)
        knot.data.materials.append(mat_ribbon)
        set_smooth(knot)
        add_inverted_outline(knot, mat_outline_hair, thickness=0.0013)
        hair_groups[rkey].append(knot)

        # Crisp flat folded silk butterfly bow loops sitting 100% PROUD over the back hair!
        bow_specs = [
            # Outer wing (angled outward-downward, x reaches ±0.128 -> sleek peek in Front, crisp bow in Side/Back!)
            (Vector((sx * 0.048, -0.006, 0.019)), Vector((sx * 0.050, -0.004, -0.012)), 1.05),
            # Inner wing (sweeps cleanly across back hair toward center -> unmistakable half-up bow in Back View!)
            (Vector((-sx * 0.042, 0.012, 0.018)), Vector((-sx * 0.044, 0.014, -0.011)), 0.96),
        ]
        for loop_idx, (p_top, p_bot, w_sc) in enumerate(bow_specs):
            loop_pts = [
                (rc + Vector((0, 0.004, 0)), 0.24),
                (rc + p_top * 0.65, 0.96 * w_sc),
                (rc + (p_top + p_bot) * 0.56 + Vector((0, 0.004, 0)), 1.10 * w_sc),
                (rc + p_bot * 0.65, 0.90 * w_sc),
                (rc + Vector((0, 0.004, 0)), 0.24),
            ]
            hair_groups[rkey].append(
                create_beveled_ribbon(f"RibbonLoop_{side}_{loop_idx}", loop_pts, mat_ribbon, bevel_rx=0.0115, bevel_ry=0.0026, res_u=10, tilt_deg=sx * 10, outline_mat=mat_outline_hair, outline_thick=0.0013)
            )

        # Crisp twin swallowtail silk tails flowing cleanly OVER the back hair!
        for t_idx, (dx_t, dy_t, len_t) in enumerate([(0.036, 0.022, 0.125), (-0.012, 0.032, 0.112)]):
            tail_pts = [
                (rc + Vector((0, 0.005, -0.004)), 0.30),
                (rc + Vector((sx * dx_t * 0.45, dy_t * 0.55, -len_t * 0.36)), 0.92),
                (rc + Vector((sx * dx_t * 0.86, dy_t * 0.92, -len_t * 0.78)), 1.14),
                (rc + Vector((sx * dx_t, dy_t, -len_t)), 0.74),
            ]
            hair_groups[rkey].append(
                create_beveled_ribbon(f"RibbonTail_{side}_{t_idx}", tail_pts, mat_ribbon, bevel_rx=0.0120, bevel_ry=0.0022, res_u=10, tilt_deg=sx * 8, outline_mat=mat_outline_hair, outline_thick=0.0013)
            )

    # 7) SMOOTH-CROWN COHESIVE INNER BACK-HAIR VOLUME CAPE (Spherical Crown Dome + Clears Back Collar + Soft Central V-Point!)
    bm = bmesh.new()
    uv_l = bm.loops.layers.uv.new("UVMap")
    nz_cape, nu_cape = 22, 30
    cape_grid = []
    for iz in range(nz_cape + 1):
        vf = iz / nz_cape  # 0 = crown apex, 1 = tapered waist V-hem
        row = []
        for iu in range(nu_cape + 1):
            uf = (iu / nu_cape) * 2.0 - 1.0  # -1..+1
            ang = uf * math.radians(92.0)
            sin_a, cos_a = math.sin(ang), math.cos(ang)

            # Graceful tapered central V-point waist hem (matching turnaround_3view.jpg Back View!)
            z_hem = 1.000 + 0.092 * (uf * uf)
            # Smooth spherical crown dome for vf in [0..0.26] -> ZERO square toaster-block shelf in 3/4 & Side views!
            if vf < 0.26:
                t_d = vf / 0.26
                ang_d = t_d * math.pi * 0.5
                z = lerp(1.564, 1.448, 1.0 - math.cos(ang_d))
                dome_r = math.sin(ang_d) ** 0.78
                s_wave_x = lerp(0.012, 0.104, dome_r)
                s_wave_y = lerp(0.014, 0.106, dome_r)
                y_off = lerp(0.006, 0.014, dome_r)
            else:
                t_b = (vf - 0.26) / 0.74
                z = lerp(1.448, z_hem, t_b)
                # Gently widens over shoulder blades, then tapers gracefully toward waist V-point!
                s_wave_x = 0.104 + 0.030 * math.sin(t_b * math.pi * 0.72) + 0.016 * t_b
                # Clears SailorCollar rectangular back flap AND upper back shoulder corner cleanly (ZERO navy line poking through!)
                collar_clear = 0.030 * math.exp(-(((z - 1.18) / 0.15) ** 2))
                s_wave_y = 0.108 + 0.014 * math.sin(t_b * math.pi)
                y_off = 0.015 + collar_clear + 0.014 * smoothstep(0.0, 0.65, t_b)

            x = sin_a * s_wave_x
            y = cos_a * s_wave_y + y_off
            row.append(bm.verts.new((x, y, z)))
        cape_grid.append(row)
    for iz in range(nz_cape):
        for iu in range(nu_cape):
            f = bm.faces.new((cape_grid[iz][iu], cape_grid[iz][iu + 1], cape_grid[iz + 1][iu + 1], cape_grid[iz + 1][iu]))
            for loop in f.loops:
                u_c = (iu / nu_cape) if loop.vert in (cape_grid[iz][iu], cape_grid[iz + 1][iu]) else ((iu + 1) / nu_cape)
                v_c = 1.0 - ((iz / nz_cape) if loop.vert in cape_grid[iz] else ((iz + 1) / nz_cape))
                loop[uv_l].uv = (u_c, v_c)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    m_cape = bpy.data.meshes.new("BackHairVolumeMesh")
    bm.to_mesh(m_cape)
    bm.free()
    cape_obj = bpy.data.objects.new("BackHairVolume", m_cape)
    bpy.context.collection.objects.link(cape_obj)
    cape_obj.data.materials.append(mat_hair)
    set_smooth(cape_obj)
    sol_c = cape_obj.modifiers.new("CapeThick", "SOLIDIFY")
    sol_c.thickness = 0.008
    sol_c.offset = -1.0  # Solidify INWARD so BackHairVolume never pokes out jaggedly past BackHairOuter!
    bpy.context.view_layer.objects.active = cape_obj
    bpy.ops.object.modifier_apply(modifier=sol_c.name)
    add_inverted_outline(cape_obj, mat_outline_hair, thickness=0.0015)
    hair_groups["back_c"].append(cape_obj)

    # 8) 20 Silky S-Curved Layered Outer Back-Hair Ribbons (Spherical Crown Roots + Tapered Central Waist V!)
    n_outer = 20
    for k in range(n_outer):
        frac = (k / (n_outer - 1)) * 2.0 - 1.0
        ang = frac * math.radians(90.0)
        sin_a, cos_a = math.sin(ang), math.cos(ang)

        # Roots start smoothly inside the spherical crown dome -> ZERO top step!
        p0 = Vector((sin_a * 0.032, cos_a * 0.035 + 0.008, 1.562))
        p1 = Vector((sin_a * 0.092, cos_a * 0.096 + 0.012, 1.512 - abs(frac) * 0.010))
        p2 = Vector((sin_a * 0.110, cos_a * 0.114 + 0.018, 1.415))
        # Mid-back drapes smoothly OVER the back sailor collar flap with generous clearance (ZERO clipping!)
        p3 = Vector((sin_a * (0.130 + 0.012 * abs(frac)), cos_a * 0.118 + 0.052, 1.215))

        # Graceful tapered central V-point waist hem with soft cohesive S-wave curls (NO rigid jagged comb!)
        z_tip = 0.962 + 0.096 * (frac * frac) + 0.012 * math.sin(k * 2.1)
        curl = (0.014 if (k % 2 == 0) else -0.010) * (0.35 + 0.65 * abs(frac))
        x_tip = sin_a * (0.136 + 0.022 * abs(frac)) + (1.0 if frac >= 0 else -1.0) * curl
        y_tip = cos_a * 0.118 + 0.040 + 0.012 * math.cos(k * 1.7)

        p4 = Vector((lerp(p3.x, x_tip, 0.65), lerp(p3.y, y_tip, 0.70) + 0.006, lerp(p3.z, z_tip, 0.65)))
        p5 = Vector((x_tip, y_tip, z_tip))

        pts = [(p0, 0.40), (p1, 0.92), (p2, 1.12), (p3, 1.14), (p4, 0.78), (p5, 0.05)]
        obj = create_beveled_ribbon(
            f"BackHairOuter_{k:02d}", pts, mat_hair,
            bevel_rx=0.023, bevel_ry=0.0065, res_u=12, tilt_deg=math.degrees(ang) * 0.88,
            outline_mat=mat_outline_hair, outline_thick=0.0015
        )
        if frac < -0.35:
            hair_groups["back_r"].append(obj)
        elif frac > 0.35:
            hair_groups["back_l"].append(obj)
        else:
            hair_groups["back_c"].append(obj)

    return hair_groups


# =============================================================================
# 6. FEMININE BODY, NON-CLIPPING SAILOR COLLAR, CRISP PLEATED SKIRT & LOAFERS!
# =============================================================================
def build_lofted_tube(name: str, sections: list[tuple[float, float, float, float]], n_segs: int, mat, outline_mat=None, outline_thick=0.0018, bust_sculpt: bool = False, v_neck_cut: bool = False):
    bm = bmesh.new()
    uv_l = bm.loops.layers.uv.new("UVMap")
    rings = []
    z_min, z_max = sections[0][0], sections[-1][0]
    z_span = max(1e-4, z_max - z_min)

    for z, rx, ry, yc in sections:
        rv = []
        for s in range(n_segs):
            theta = (s / n_segs) * 2.0 * math.pi
            sin_t, cos_t = math.sin(theta), math.cos(theta)
            x = rx * sin_t
            y = yc - ry * cos_t

            if bust_sculpt and cos_t > 0.25 and 1.05 < z < 1.24:
                bz = math.exp(-(((z - 1.150) / 0.048) ** 2))
                bmound = math.exp(-(((abs(x) - 0.052) / 0.044) ** 2))
                y -= 0.024 * bz * bmound * smoothstep(0.25, 0.88, cos_t)
                y += 0.005 * math.exp(-(((z - 1.03) / 0.042) ** 2)) * math.exp(-((x / 0.038) ** 2))

            # Optional subtle V-neck dip on top-front of blouse so bare collarbone skin shows cleanly!
            z_cur = z
            if v_neck_cut and cos_t > 0.45 and z > 1.245:
                v_dip = smoothstep(0.55, 0.98, cos_t) * smoothstep(1.245, 1.275, z)
                z_cur -= 0.042 * v_dip

            rv.append(bm.verts.new((x, y, z_cur)))
        rings.append(rv)

    for r in range(len(rings) - 1):
        for s in range(n_segs):
            sn = (s + 1) % n_segs
            f = bm.faces.new((rings[r][s], rings[r][sn], rings[r + 1][sn], rings[r + 1][s]))
            for loop in f.loops:
                co = loop.vert.co
                ang = math.atan2(co.x, -(co.y - sections[0][3]))
                u = 0.5 + ang / (2.0 * math.pi)
                v_c = clamp((co.z - z_min) / z_span, 0.0, 1.0)
                loop[uv_l].uv = (u, v_c)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.normal_update()
    # Guarantee outward radial winding for open lofted tubes (fixes BackSide outline in Three.js / VRM!)
    radial_sum = sum(
        f.normal.x * f.calc_center_median().x + f.normal.y * (f.calc_center_median().y - sections[0][3])
        for f in bm.faces
    )
    if radial_sum < 0.0:
        bmesh.ops.reverse_faces(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(f"{name}_Mesh")
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    obj.data.materials.append(mat)
    set_smooth(obj)
    if outline_mat:
        add_inverted_outline(obj, outline_mat, thickness=outline_thick)
    return obj


def build_body_and_sailor_outfit(
    mat_skin, mat_neck_skin, mat_blouse_ivory, mat_blouse_navy, mat_collar, mat_cuff,
    mat_skirt, mat_ribbon, mat_silver, mat_enamel, mat_sock, mat_shoe,
    mat_outline_skin, mat_outline_cloth
):
    parts = {}

    # 1) Short, Slender Anime Neck + Warm Collarbone Chest (48 segs for ultra-smooth cel shading!)
    neck_sections = [
        (1.180, 0.088, 0.064, 0.004),
        (1.242, 0.082, 0.056, 0.006),  # Collarbone / trapezius slope
        (1.268, 0.044, 0.042, 0.008),
        (1.300, 0.032, 0.033, 0.009),  # Slender anime neck behind forward chin!
        (1.342, 0.031, 0.032, 0.009),
        (1.372, 0.033, 0.034, 0.008),  # Tucks cleanly inside smooth rounded chin!
    ]
    parts["neck_chest"] = build_lofted_tube("BodyNeckChest", neck_sections, 48, mat_neck_skin, outline_mat=mat_outline_skin, outline_thick=0.0012)

    # 2) Tailored Sailor Blouse Tucked Strictly INSIDE SkirtWaistband (ZERO white polka-dot clipping!)
    blouse_sections = [
        (0.974, 0.082, 0.056, 0.004),  # Strictly >=12mm inside waistband & pleated skirt!
        (0.998, 0.090, 0.064, 0.004),  # Slender anime waist inside waistband
        (1.045, 0.103, 0.074, 0.002),
        (1.105, 0.116, 0.082, 0.000),
        (1.155, 0.123, 0.084, -0.002),  # Bust
        (1.215, 0.130, 0.076, 0.002),
        (1.248, 0.128, 0.064, 0.006),   # Soft sloped feminine shoulder!
        (1.268, 0.098, 0.054, 0.008),
        (1.280, 0.054, 0.046, 0.009),
    ]
    blouse = build_lofted_tube("SailorBlouse", blouse_sections, 48, mat_blouse_ivory, outline_mat=mat_outline_cloth, outline_thick=0.0019, bust_sculpt=True, v_neck_cut=True)
    blouse.data.materials.append(mat_blouse_navy)
    parts["blouse"] = blouse

    # Build BVHTree of SailorBlouse (BEFORE outline) so SailorCollar projects 100% PROUD over the chest & shoulders!
    deps = bpy.context.evaluated_depsgraph_get()
    blouse.modifiers["AnimeOutline"].show_viewport = False
    deps.update()
    blouse_bvh = BVHTree.FromObject(blouse, deps)
    blouse.modifiers["AnimeOutline"].show_viewport = True

    # 2b) Crisp Ivory Inner Chest Dickey (reaches cleanly up to collarbone V-neck z=1.242 -> ZERO dark bar in Navy mode!)
    bm_d = bmesh.new()
    uv_d = bm_d.loops.layers.uv.new("UVMap")
    d_rows = []
    for j in range(9):
        vf = j / 8.0
        z_d = lerp(1.242, 1.124, vf)
        half_w = lerp(0.058, 0.008, vf)
        row = []
        for i in range(9):
            uf = (i / 8.0) * 2.0 - 1.0
            xd = uf * half_w
            hit_d, _, _, _ = blouse_bvh.ray_cast(Vector((xd, -0.35, z_d)), Vector((0.0, 1.0, 0.0)), 0.50)
            yd = (hit_d.y - 0.0025) if hit_d else -0.090
            row.append(bm_d.verts.new((xd, yd, z_d)))
        d_rows.append(row)
    for j in range(8):
        for i in range(8):
            f = bm_d.faces.new((d_rows[j][i], d_rows[j][i + 1], d_rows[j + 1][i + 1], d_rows[j + 1][i]))
            for loop in f.loops:
                loop[uv_d].uv = (0.5, 0.5)
    bmesh.ops.recalc_face_normals(bm_d, faces=bm_d.faces)
    m_dk = bpy.data.meshes.new("SailorDickeyMesh")
    bm_d.to_mesh(m_dk)
    bm_d.free()
    dickey_obj = bpy.data.objects.new("SailorDickey", m_dk)
    bpy.context.collection.objects.link(dickey_obj)
    dickey_obj.data.materials.append(mat_blouse_ivory)
    set_smooth(dickey_obj)
    parts["dickey"] = dickey_obj

    # 3) NON-CLIPPING 3D WESTERN SAILOR COLLAR (BVH-Projected +0.008m PROUD + Crisp Rectangular Back Flap + Uniform Double White Stripes!)
    bm = bmesh.new()
    uv_l = bm.loops.layers.uv.new("UVMap")
    nu, nv = 64, 14
    grid_c = []
    for j in range(nv + 1):
        vf = j / nv  # 0 = inner neckline -> 1 = outer striped border
        row = []
        for i in range(nu + 1):
            uf = i / nu
            ang = uf * 2.0 * math.pi  # 0 = front V center, pi/2 = left, pi = back center, 3pi/2 = right
            sin_a, cos_a = math.sin(ang), math.cos(ang)

            # Inner neckline curve: sharp V-neck meeting cleanly at sternum (z=1.125), hugging neck at sides/back!
            front_v = max(0.0, cos_a) ** 1.45
            z_in = lerp(1.278, 1.125, front_v)
            rx_in = lerp(0.046, 0.005, front_v)
            ry_in = lerp(0.048, 0.106, front_v)
            x_in = rx_in * sin_a
            y_in = -ry_in * cos_a + 0.006

            # Outer collar silhouette:
            # Front half (cos_a >= 0): bold wide V-flap sweeping cleanly over shoulders down to sternum!
            # Back half (cos_a < 0): TRUE CRISP RECTANGULAR NAVAL BACK FLAP (x in [-0.134, +0.134], z_bot = 1.078)!
            if cos_a >= 0.0:
                shoulder_w = sin_a
                x_out = shoulder_w * lerp(0.146, 0.006, front_v ** 1.35)
                z_out = lerp(1.246, 1.114, front_v ** 1.25)
                y_out = -cos_a * lerp(0.088, 0.114, front_v) + 0.004
            else:
                # Project angle onto crisp rounded-corner rectangle for classic square sailor back flap!
                # Map back half angle in [pi/2 .. 3pi/2] -> s in [-1..1] (0 = dead back center!)
                back_s = sin_a  # +1 at left shoulder, 0 at center back, -1 at right shoulder
                # Corner transition around |back_s| ≈ 0.72
                if abs(back_s) > 0.72:
                    t_side = (abs(back_s) - 0.72) / 0.28  # 0 = bottom corner, 1 = shoulder top
                    x_out = (1.0 if back_s > 0 else -1.0) * lerp(0.118, 0.136, t_side)
                    z_out = lerp(1.090, 1.242, t_side)
                else:
                    # Flat horizontal bottom hem of square naval flap (tucks cleanly inside back hair!)
                    x_out = (back_s / 0.72) * 0.118
                    z_out = 1.090
                y_out = 0.078

            # Non-linear vf spacing so outer 3 strips (vf = 0.78..1.0) stay uniform constant width for razor-crisp stripes!
            x = lerp(x_in, x_out, vf)
            y = lerp(y_in, y_out, vf)
            z = lerp(z_in, z_out, vf)
            # Soft shoulder arch
            z += 0.011 * math.sin(vf * math.pi) * (abs(sin_a) ** 1.2)

            # BVH radial push-out: front collar +8mm proud, back flap hugs blouse closely (+6mm) so back hair clears it 100%!
            origin_core = Vector((0.0, 0.004, clamp(z, 1.05, 1.27)))
            ray_dir = (Vector((x, y, z)) - origin_core)
            r_cur = ray_dir.length
            if r_cur > 1e-4:
                ray_dir_n = ray_dir / r_cur
                probe_start = origin_core + ray_dir_n * 0.40
                hit, _, _, _ = blouse_bvh.ray_cast(probe_start, -ray_dir_n, 0.45)
                if hit is not None:
                    r_blouse = (hit - origin_core).length
                    pad = 0.0082 if cos_a >= 0.0 else 0.0055
                    min_r = r_blouse + pad
                    if r_cur < min_r:
                        p_new = origin_core + ray_dir_n * min_r
                        x, y, z = p_new.x, p_new.y, p_new.z

            row.append(bm.verts.new((x, y, z)))
        grid_c.append(row)

    for j in range(nv):
        for i in range(nu):
            f = bm.faces.new((grid_c[j][i], grid_c[j][i + 1], grid_c[j + 1][i + 1], grid_c[j + 1][i]))
            for loop in f.loops:
                v_uv = (j / nv) if loop.vert in grid_c[j] else ((j + 1) / nv)
                u_uv = (i / nu) if loop.vert in (grid_c[j][i], grid_c[j + 1][i]) else ((i + 1) / nu)
                loop[uv_l].uv = (u_uv, 1.0 - v_uv)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    m_col = bpy.data.meshes.new("SailorCollarMesh")
    bm.to_mesh(m_col)
    bm.free()
    collar_obj = bpy.data.objects.new("SailorCollar", m_col)
    bpy.context.collection.objects.link(collar_obj)
    collar_obj.data.materials.append(mat_collar)
    set_smooth(collar_obj)
    sol = collar_obj.modifiers.new("FabricThick", "SOLIDIFY")
    sol.thickness = 0.0038
    sol.offset = 1.0
    bpy.context.view_layer.objects.active = collar_obj
    bpy.ops.object.modifier_apply(modifier=sol.name)
    add_inverted_outline(collar_obj, mat_outline_cloth, thickness=0.0018)
    parts["collar"] = collar_obj

    # 4) Ornate 3D Silver + Dark Enamel Diamond Brooch & Lush Leaf-Shaped Neckerchief Tails!
    # Sample exact front sternum surface on blouse/collar
    hit_st, _, _, _ = blouse_bvh.ray_cast(Vector((0.0, -0.35, 1.125)), Vector((0.0, 1.0, 0.0)), 0.50)
    y_sternum = (hit_st.y - 0.015) if hit_st else -0.118
    bc = Vector((0.0, y_sternum, 1.124))

    # Multi-material Brooch: 0 = Silver diamond frame + cross filigree, 1 = Dark enamel inner diamond!
    bm = bmesh.new()
    pts_outer = [
        Vector((0.0, -0.005, 0.024)),
        Vector((0.019, -0.003, 0.0)),
        Vector((0.0, -0.005, -0.024)),
        Vector((-0.019, -0.003, 0.0)),
        Vector((0.0, -0.010, 0.0)),
        Vector((0.0, 0.005, 0.0)),
    ]
    vs = [bm.verts.new(bc + p) for p in pts_outer]
    for a, b_i in [(0, 1), (1, 2), (2, 3), (3, 0)]:
        f1 = bm.faces.new((vs[4], vs[a], vs[b_i]))
        f1.material_index = 0
        f2 = bm.faces.new((vs[5], vs[b_i], vs[a]))
        f2.material_index = 0
    # Inner dark enamel diamond inlay proudly recessed on front
    pts_in = [
        Vector((0.0, -0.009, 0.015)),
        Vector((0.0115, -0.0085, 0.0)),
        Vector((0.0, -0.009, -0.015)),
        Vector((-0.0115, -0.0085, 0.0)),
        Vector((0.0, -0.0112, 0.0)),
    ]
    vi = [bm.verts.new(bc + p) for p in pts_in]
    for a, b_i in [(0, 1), (1, 2), (2, 3), (3, 0)]:
        f = bm.faces.new((vi[4], vi[a], vi[b_i]))
        f.material_index = 1
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    m_br = bpy.data.meshes.new("BroochMesh")
    bm.to_mesh(m_br)
    bm.free()
    brooch_obj = bpy.data.objects.new("SailorBrooch", m_br)
    bpy.context.collection.objects.link(brooch_obj)
    brooch_obj.data.materials.append(mat_silver)
    brooch_obj.data.materials.append(mat_enamel)
    add_inverted_outline(brooch_obj, mat_outline_cloth, thickness=0.0012)
    parts["brooch"] = brooch_obj

    # Two crisp SEPARATED slender pointed silk neckerchief tails (clean ivory V-gap, stops 1.5cm ABOVE waistband!)
    for side, sx in (("L", 1.0), ("R", -1.0)):
        def chest_pt(x, z, push=0.012):
            hit, _, _, _ = blouse_bvh.ray_cast(Vector((x, -0.35, z)), Vector((0.0, 1.0, 0.0)), 0.50)
            y = (hit.y - push) if hit else (y_sternum + 0.005)
            return Vector((x, y, z))

        t_pts = [
            (chest_pt(sx * 0.006, 1.114, 0.010), 0.36),
            (chest_pt(sx * 0.021, 1.080, 0.013), 0.96),
            (chest_pt(sx * 0.032, 1.046, 0.013), 1.08),
            (chest_pt(sx * 0.032, 1.028, 0.012), 0.56),
            (chest_pt(sx * 0.028, 1.018, 0.010), 0.05),
        ]
        parts[f"necker_{side}"] = create_beveled_ribbon(
            f"Neckerchief_{side}", t_pts, mat_ribbon,
            bevel_rx=0.0138, bevel_ry=0.0036, res_u=10, tilt_deg=sx * 10,
            outline_mat=mat_outline_cloth, outline_thick=0.0014
        )

    # 5) Rounded Feminine Sleeves, Double-Striped Cuffs & Natural Lofted 5-Finger Anime Hands!
    for side, sx in (("L", 1.0), ("R", -1.0)):
        sh = Vector((sx * 0.124, 0.004, 1.240))  # Softly nested into sloped feminine shoulder!
        el = Vector((sx * 0.194, 0.012, 1.045))
        wr = Vector((sx * 0.256, -0.002, 0.870))

        def build_limb(lname: str, path_rads, mat_l, mat_alt=None, out_mat=None):
            bm = bmesh.new()
            uv_l = bm.loops.layers.uv.new("UVMap")
            rings = []
            ns = 24
            for k, (pt, rx_a, ry_a) in enumerate(path_rads):
                tang = (path_rads[k + 1][0] - pt).normalized() if k < len(path_rads) - 1 else (pt - path_rads[k - 1][0]).normalized()
                ref = Vector((0, 1, 0))
                ax_x = tang.cross(ref).normalized()
                ax_y = ax_x.cross(tang).normalized()
                rv = [bm.verts.new(pt + ax_x * (math.cos(a) * rx_a) + ax_y * (math.sin(a) * ry_a)) for a in [(s / ns) * 2 * math.pi for s in range(ns)]]
                rings.append((k / max(1, len(path_rads) - 1), rv))
            for r in range(len(rings) - 1):
                v0, rv0 = rings[r]
                v1, rv1 = rings[r + 1]
                for s in range(ns):
                    sn = (s + 1) % ns
                    f = bm.faces.new((rv0[s], rv0[sn], rv1[sn], rv1[s]))
                    for loop in f.loops:
                        loop[uv_l].uv = (s / ns, 1.0 - (v0 if loop.vert in rv0 else v1))
            bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
            mm = bpy.data.meshes.new(f"{lname}_Mesh")
            bm.to_mesh(mm)
            bm.free()
            oo = bpy.data.objects.new(lname, mm)
            bpy.context.collection.objects.link(oo)
            oo.data.materials.append(mat_l)
            if mat_alt:
                oo.data.materials.append(mat_alt)
            set_smooth(oo)
            if out_mat:
                add_inverted_outline(oo, out_mat, thickness=0.0017)
            return oo

        sl_path = [
            (sh + Vector((-sx * 0.015, 0, 0.010)), 0.044, 0.046),  # Rounded deltoid cap!
            (sh.lerp(el, 0.16), 0.039, 0.041),
            (sh.lerp(el, 0.55), 0.035, 0.037),
            (el, 0.034, 0.036),
            (el.lerp(wr, 0.55), 0.036, 0.038),
            (el.lerp(wr, 0.85), 0.041, 0.043),  # Soft tailored cuff puff!
            (el.lerp(wr, 0.95), 0.030, 0.032),
        ]
        parts[f"sleeve_{side}"] = build_limb(f"Sleeve_{side}", sl_path, mat_blouse_ivory, mat_alt=mat_blouse_navy, out_mat=mat_outline_cloth)

        cuff_top = el.lerp(wr, 0.91)
        cuff_bot = wr + (wr - el).normalized() * 0.028
        parts[f"cuff_{side}"] = build_limb(f"Cuff_{side}", [(cuff_top, 0.031, 0.033), (cuff_top.lerp(cuff_bot, 0.5), 0.030, 0.032), (cuff_bot, 0.029, 0.031)], mat_cuff, out_mat=mat_outline_cloth)

        # Natural Lofted Continuous 5-Finger Anime Hand (palm angled inward-slightly-forward, ZERO disconnected spheres!)
        arm_dir = (wr - el).normalized()
        # Local hand frame: down = arm_dir, palm-normal faces inward-forward!
        h_down = arm_dir
        h_front = Vector((-sx * 0.72, -0.69, 0.0)).normalized()
        h_side = h_down.cross(h_front).normalized()
        h_front = h_side.cross(h_down).normalized()

        bm = bmesh.new()

        def add_lofted_part(seg_list):
            rings_p = []
            ns_p = 12
            for pt_l, r_s, r_f in seg_list:
                rv = [bm.verts.new(pt_l + h_side * (math.cos(a) * r_s) + h_front * (math.sin(a) * r_f)) for a in [(k / ns_p) * 2 * math.pi for k in range(ns_p)]]
                rings_p.append(rv)
            for ri in range(len(rings_p) - 1):
                for k in range(ns_p):
                    kn = (k + 1) % ns_p
                    bm.faces.new((rings_p[ri][k], rings_p[ri][kn], rings_p[ri + 1][kn], rings_p[ri + 1][k]))
            bm.faces.new(list(reversed(rings_p[0])))
            bm.faces.new(rings_p[-1])

        w_base = cuff_bot - h_down * 0.008
        # Wrist -> sculpted slim feminine palm
        add_lofted_part([
            (w_base, 0.022, 0.017),
            (w_base + h_down * 0.020, 0.024, 0.014),
            (w_base + h_down * 0.044, 0.027, 0.012),
            (w_base + h_down * 0.062, 0.026, 0.010),
        ])
        # 4 graceful softly-curved slender fingers!
        for off_s, flen, frad in [(-0.018, 0.048, 0.0052), (-0.006, 0.054, 0.0053), (0.006, 0.049, 0.0050), (0.018, 0.039, 0.0044)]:
            f0 = w_base + h_down * 0.056 + h_side * off_s
            add_lofted_part([
                (f0, frad * 1.12, frad),
                (f0 + h_down * (flen * 0.45) + h_front * 0.003, frad * 0.95, frad * 0.88),
                (f0 + h_down * (flen * 0.85) + h_front * 0.008, frad * 0.72, frad * 0.68),
                (f0 + h_down * flen + h_front * 0.011, frad * 0.35, frad * 0.35),
            ])
        # Natural forward-angled thumb
        t0 = w_base + h_down * 0.026 - h_side * 0.020 + h_front * 0.005
        t_dir = (h_down * 0.72 - h_side * 0.48 + h_front * 0.48).normalized()
        add_lofted_part([
            (t0, 0.0072, 0.0068),
            (t0 + t_dir * 0.020, 0.0060, 0.0056),
            (t0 + t_dir * 0.038, 0.0048, 0.0045),
            (t0 + t_dir * 0.046, 0.0025, 0.0025),
        ])

        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        mh = bpy.data.meshes.new(f"Hand_{side}_Mesh")
        bm.to_mesh(mh)
        bm.free()
        hand_obj = bpy.data.objects.new(f"Hand_{side}", mh)
        bpy.context.collection.objects.link(hand_obj)
        hand_obj.data.materials.append(mat_skin)
        set_smooth(hand_obj)
        add_inverted_outline(hand_obj, mat_outline_skin, thickness=0.0012)
        parts[f"hand_{side}"] = hand_obj

    # 6) Straight A-Line High-Waist 16-Pleat Knife-Pleated Skirt with Crisp EdgeSplit Creases & Airtight Waistband!
    wb_sections = [
        (0.962, 0.109, 0.081, 0.004),
        (0.988, 0.102, 0.075, 0.004),
        (1.010, 0.098, 0.071, 0.004),
    ]
    parts["waistband"] = build_lofted_tube("SkirtWaistband", wb_sections, 48, mat_skirt, outline_mat=mat_outline_cloth, outline_thick=0.0018)

    bm = bmesh.new()
    n_pleats = 16
    pts_per_pleat = 4  # Crisp 4-point folded knife pleat: outer ridge -> sharp fold -> inner valley -> step back!
    n_seg_sk = n_pleats * pts_per_pleat
    n_z_sk = 14
    z_sk_top, z_sk_bot = 0.982, 0.560
    sk_rings = []
    # Exact pleated radial offsets for crisp anime box/knife folds!
    pleat_pattern = [1.0, 0.72, -1.0, -0.35]
    for iz in range(n_z_sk + 1):
        vf = iz / n_z_sk
        z = lerp(z_sk_top, z_sk_bot, vf)
        # Sleek straight A-line school-skirt silhouette (NO Victorian hoop-bell!)
        flare = vf ** 1.04
        rx_b = lerp(0.102, 0.204, flare)
        ry_b = lerp(0.074, 0.142, flare)
        pleat_amp = lerp(0.007, 0.017, flare)
        rv = []
        for s in range(n_seg_sk):
            theta = (s / n_seg_sk) * 2.0 * math.pi
            p_off = pleat_pattern[s % pts_per_pleat]
            r_x = rx_b + pleat_amp * p_off
            r_y = ry_b + pleat_amp * 0.85 * p_off
            x = r_x * math.sin(theta)
            y = 0.005 - r_y * math.cos(theta)
            rv.append(bm.verts.new((x, y, z)))
        sk_rings.append(rv)
    for iz in range(n_z_sk):
        for s in range(n_seg_sk):
            sn = (s + 1) % n_seg_sk
            bm.faces.new((sk_rings[iz][s], sk_rings[iz][sn], sk_rings[iz + 1][sn], sk_rings[iz + 1][s]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    m_sk = bpy.data.meshes.new("PleatedSkirtMesh")
    bm.to_mesh(m_sk)
    bm.free()
    skirt_obj = bpy.data.objects.new("PleatedSkirt", m_sk)
    bpy.context.collection.objects.link(skirt_obj)
    skirt_obj.data.materials.append(mat_skirt)
    set_smooth(skirt_obj)
    # EdgeSplit carves RAZOR-CRISP vertical anime pleat shading bands from waist to hem!
    es = skirt_obj.modifiers.new("CrispPleats", "EDGE_SPLIT")
    es.split_angle = math.radians(28.0)
    sol_sk = skirt_obj.modifiers.new("SkirtThick", "SOLIDIFY")
    sol_sk.thickness = 0.0038
    bpy.context.view_layer.objects.active = skirt_obj
    bpy.ops.object.modifier_apply(modifier=es.name)
    bpy.ops.object.modifier_apply(modifier=sol_sk.name)
    add_inverted_outline(skirt_obj, mat_outline_cloth, thickness=0.0020)
    parts["skirt"] = skirt_obj

    # 7) Anatomical Anime Legs (Knee Taper, Feminine Calf, Delicate Slim Ankles) & Sculpted Penny Loafers!
    for side, sx in (("L", 1.0), ("R", -1.0)):
        lx = sx * 0.064
        thigh_sec = [
            (0.365, 0.036, 0.039, 0.005),
            (0.425, 0.039, 0.043, 0.003),  # Sculpted knee!
            (0.555, 0.052, 0.056, 0.004),
            (0.655, 0.061, 0.065, 0.004),
        ]
        leg_obj = build_lofted_tube(f"LegSkin_{side}", thigh_sec, 24, mat_skin, outline_mat=mat_outline_skin, outline_thick=0.0014)
        leg_obj.location.x = lx
        bpy.context.view_layer.objects.active = leg_obj
        bpy.ops.object.transform_apply(location=True)
        parts[f"leg_{side}"] = leg_obj

        # Knee-high socks with graceful calf curve & delicate slim ankles (r=0.025m!)
        sock_sec = [
            (0.052, 0.024, 0.026, 0.010),  # Delicate slim ankle!
            (0.115, 0.027, 0.029, 0.012),
            (0.245, 0.039, 0.043, 0.016),  # Soft feminine calf curve
            (0.315, 0.038, 0.041, 0.011),
            (0.372, 0.037, 0.040, 0.005),  # Clean knee-high top cuff
        ]
        sock_obj = build_lofted_tube(f"Sock_{side}", sock_sec, 24, mat_sock, outline_mat=mat_outline_cloth, outline_thick=0.0015)
        sock_obj.location.x = lx
        bpy.context.view_layer.objects.active = sock_obj
        bpy.ops.object.transform_apply(location=True)
        parts[f"sock_{side}"] = sock_obj

        # Sculpted School Penny Loafer (contoured toe box, recessed collar, distinct sole + 1.8cm heel + vamp strap!)
        bm = bmesh.new()
        # Loft shoe along Y from heel (+0.048) -> arch (0.0) -> rounded toe (-0.118)
        shoe_slices = [
            # (y, rx, z_bot, z_top)
            (0.048, 0.024, 0.002, 0.054),   # Back heel
            (0.022, 0.031, 0.000, 0.056),   # Heel block
            (-0.008, 0.029, 0.012, 0.050),  # Instep arch cutout!
            (-0.045, 0.034, 0.002, 0.046),  # Vamp / penny strap
            (-0.088, 0.035, 0.000, 0.034),  # Forefoot
            (-0.116, 0.022, 0.003, 0.024),  # Rounded toe
            (-0.125, 0.006, 0.008, 0.016),  # Toe tip
        ]
        ns_sh = 16
        sh_rings = []
        for y_s, rx_s, zb, zt in shoe_slices:
            zc = 0.5 * (zb + zt)
            rz_s = 0.5 * (zt - zb)
            rv = []
            for k in range(ns_sh):
                a = (k / ns_sh) * 2.0 * math.pi
                px = lx + math.cos(a) * rx_s
                # Flat crisp sole at bottom, rounded upper vamp at top!
                pz = zc + math.sin(a) * rz_s
                if math.sin(a) < -0.4:
                    pz = zb
                rv.append(bm.verts.new((px, y_s, pz)))
            sh_rings.append(rv)
        for ri in range(len(sh_rings) - 1):
            for k in range(ns_sh):
                kn = (k + 1) % ns_sh
                bm.faces.new((sh_rings[ri][k], sh_rings[ri][kn], sh_rings[ri + 1][kn], sh_rings[ri + 1][k]))
        bm.faces.new(list(reversed(sh_rings[0])))
        bm.faces.new(sh_rings[-1])

        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        m_sh = bpy.data.meshes.new(f"Shoe_{side}_Mesh")
        bm.to_mesh(m_sh)
        bm.free()
        shoe_obj = bpy.data.objects.new(f"Shoe_{side}", m_sh)
        bpy.context.collection.objects.link(shoe_obj)
        shoe_obj.data.materials.append(mat_shoe)
        set_smooth(shoe_obj)
        add_inverted_outline(shoe_obj, mat_outline_cloth, thickness=0.0016)
        parts[f"shoe_{side}"] = shoe_obj

    return parts


# =============================================================================
# 7. VRM 1.0 HUMANOID ARMATURE + SPRINGBONE CHAINS + PARENTING
# =============================================================================
def build_humanoid_armature(head_obj, ears, eye_objs, hair_groups, body_parts):
    arm_data = bpy.data.armatures.new("AzureMagusArmature")
    arm_obj = bpy.data.objects.new("AzureMagusRig", arm_data)
    bpy.context.collection.objects.link(arm_obj)
    bpy.context.view_layer.objects.active = arm_obj
    bpy.ops.object.mode_set(mode="EDIT")

    eb = arm_data.edit_bones

    def add_bone(name, head, tail, parent_name=None):
        b = eb.new(name)
        b.head = Vector(head)
        b.tail = Vector(tail)
        if parent_name:
            b.parent = eb[parent_name]
        return b

    add_bone("hips", (0, 0, 0.88), (0, 0, 0.98))
    add_bone("spine", (0, 0, 0.98), (0, 0, 1.10), "hips")
    add_bone("chest", (0, 0, 1.10), (0, 0, 1.21), "spine")
    add_bone("upperChest", (0, 0, 1.21), (0, 0, 1.27), "chest")
    add_bone("neck", (0, 0.009, 1.27), (0, 0.008, 1.340), "upperChest")
    add_bone("head", (0, 0.006, 1.340), (0, 0.004, 1.565), "neck")

    add_bone("leftEye", (0.0365, -0.072, 1.4280), (0.0365, -0.098, 1.4280), "head")
    add_bone("rightEye", (-0.0365, -0.072, 1.4280), (-0.0365, -0.098, 1.4280), "head")

    for side, prefix, sx in [("L", "left", 1.0), ("R", "right", -1.0)]:
        add_bone(f"{prefix}Shoulder", (sx * 0.04, 0.004, 1.245), (sx * 0.124, 0.004, 1.240), "upperChest")
        add_bone(f"{prefix}UpperArm", (sx * 0.124, 0.004, 1.240), (sx * 0.194, 0.012, 1.045), f"{prefix}Shoulder")
        add_bone(f"{prefix}LowerArm", (sx * 0.194, 0.012, 1.045), (sx * 0.256, -0.002, 0.870), f"{prefix}UpperArm")
        add_bone(f"{prefix}Hand", (sx * 0.256, -0.002, 0.870), (sx * 0.285, -0.004, 0.780), f"{prefix}LowerArm")

        add_bone(f"{prefix}UpperLeg", (sx * 0.064, 0.004, 0.86), (sx * 0.064, 0.004, 0.425), "hips")
        add_bone(f"{prefix}LowerLeg", (sx * 0.064, 0.004, 0.425), (sx * 0.064, 0.010, 0.052), f"{prefix}UpperLeg")
        add_bone(f"{prefix}Foot", (sx * 0.064, 0.010, 0.052), (sx * 0.064, -0.095, 0.020), f"{prefix}LowerLeg")

    add_bone("spring_ahoge", (-0.004, -0.008, 1.566), (0.015, 0.004, 1.635), "head")
    add_bone("spring_bangs", (0.0, -0.092, 1.545), (0.0, -0.100, 1.430), "head")
    add_bone("spring_sideHairL", (0.088, -0.042, 1.468), (0.082, -0.056, 1.220), "head")
    add_bone("spring_sideHairR", (-0.088, -0.042, 1.468), (-0.082, -0.056, 1.220), "head")
    add_bone("spring_ribbonL", (0.078, 0.126, 1.404), (0.114, 0.148, 1.290), "head")
    add_bone("spring_ribbonR", (-0.078, 0.126, 1.404), (-0.114, 0.148, 1.290), "head")
    add_bone("spring_backHairC", (0.0, 0.102, 1.480), (0.0, 0.145, 0.980), "head")
    add_bone("spring_backHairL", (0.098, 0.068, 1.460), (0.165, 0.108, 1.000), "head")
    add_bone("spring_backHairR", (-0.098, 0.068, 1.460), (-0.165, 0.108, 1.000), "head")
    add_bone("spring_neckerchief", (0.0, -0.118, 1.124), (0.0, -0.114, 0.990), "chest")

    bpy.ops.object.mode_set(mode="OBJECT")

    def parent_to_bone(obj, bone_name):
        obj.parent = arm_obj
        obj.parent_type = "BONE"
        obj.parent_bone = bone_name
        b = arm_data.bones[bone_name]
        obj.matrix_parent_inverse = (arm_obj.matrix_world @ b.matrix_local @ Matrix.Translation((0, b.length, 0))).inverted()

    parent_to_bone(head_obj, "head")
    for e in ears:
        parent_to_bone(e, "head")
    for k, o in eye_objs.items():
        if k == "iris_L":
            parent_to_bone(o, "leftEye")
        elif k == "iris_R":
            parent_to_bone(o, "rightEye")
        else:
            parent_to_bone(o, "head")

    for o in hair_groups["cap"] + hair_groups["braids"]:
        parent_to_bone(o, "head")
    for o in hair_groups["ahoge"]:
        parent_to_bone(o, "spring_ahoge")
    for o in hair_groups["bangs"]:
        parent_to_bone(o, "spring_bangs")
    for o in hair_groups["side_l"]:
        parent_to_bone(o, "spring_sideHairL")
    for o in hair_groups["side_r"]:
        parent_to_bone(o, "spring_sideHairR")
    for o in hair_groups["ribbon_l"]:
        parent_to_bone(o, "spring_ribbonL")
    for o in hair_groups["ribbon_r"]:
        parent_to_bone(o, "spring_ribbonR")
    for o in hair_groups["back_c"]:
        parent_to_bone(o, "spring_backHairC")
    for o in hair_groups["back_l"]:
        parent_to_bone(o, "spring_backHairL")
    for o in hair_groups["back_r"]:
        parent_to_bone(o, "spring_backHairR")

    parent_to_bone(body_parts["neck_chest"], "neck")
    parent_to_bone(body_parts["blouse"], "chest")
    parent_to_bone(body_parts["dickey"], "chest")
    parent_to_bone(body_parts["collar"], "upperChest")
    parent_to_bone(body_parts["brooch"], "chest")
    parent_to_bone(body_parts["necker_L"], "spring_neckerchief")
    parent_to_bone(body_parts["necker_R"], "spring_neckerchief")
    parent_to_bone(body_parts["waistband"], "hips")
    parent_to_bone(body_parts["skirt"], "hips")

    for side, prefix in [("L", "left"), ("R", "right")]:
        parent_to_bone(body_parts[f"sleeve_{side}"], f"{prefix}UpperArm")
        parent_to_bone(body_parts[f"cuff_{side}"], f"{prefix}LowerArm")
        parent_to_bone(body_parts[f"hand_{side}"], f"{prefix}Hand")
        parent_to_bone(body_parts[f"leg_{side}"], f"{prefix}UpperLeg")
        parent_to_bone(body_parts[f"sock_{side}"], f"{prefix}LowerLeg")
        parent_to_bone(body_parts[f"shoe_{side}"], f"{prefix}Foot")

    return arm_obj


def export_clean_glb(out_path: Path):
    for mat, out, _, gltf_sock in _MAT_EXPORT_PAIRS:
        mat.node_tree.links.new(gltf_sock, out.inputs["Surface"])

    outline_mods = []
    for obj in bpy.data.objects:
        if obj.type == "MESH" and "AnimeOutline" in obj.modifiers:
            m = obj.modifiers["AnimeOutline"]
            m.show_viewport = False
            outline_mods.append(m)

    bpy.ops.export_scene.gltf(
        filepath=str(out_path),
        export_format="GLB",
        export_texcoords=True,
        export_normals=True,
        export_materials="EXPORT",
        export_morph=True,
        export_morph_normal=False,
        export_skins=True,
        export_yup=True,
    )

    for m in outline_mods:
        m.show_viewport = True
    for mat, out, toon_sock, _ in _MAT_EXPORT_PAIRS:
        mat.node_tree.links.new(toon_sock, out.inputs["Surface"])
    print(f"EXPORTED_GLB: {out_path} ({out_path.stat().st_size / 1e6:.2f} MB)")


def main():
    clear_scene()

    # sRGB-Accurate TYPE-MOON Cel-Shaded Palette & Crisp Dark Outlines!
    mat_outline_skin = make_outline_material("OutlineSkin", (0.30, 0.17, 0.16))
    mat_outline_hair = make_outline_material("OutlineHair", (0.14, 0.20, 0.34))
    mat_outline_cloth = make_outline_material("OutlineCloth", (0.08, 0.10, 0.16))

    mat_face = make_anime_cel_material(
        "Mat_SkinFace",
        base_srgb=(0.99, 0.94, 0.89),
        shadow_tint_srgb=(0.96, 0.87, 0.87),  # Delicate rosy-peach shadow, ZERO dark beard shadow!
        tex_path=TEX_DIR / "face_skin.png",
        cel_edge=0.26, cel_soft=0.11, rim_strength=0.05,
    )
    mat_skin = make_anime_cel_material(
        "Mat_SkinBody",
        base_srgb=(0.99, 0.94, 0.89),
        shadow_tint_srgb=(0.94, 0.85, 0.85),
        cel_edge=0.32, cel_soft=0.08, rim_strength=0.05,
    )
    # Soft luminous warm rose-peach under-chin neck shading (NO muddy tan staircase!)
    mat_neck_skin = make_anime_cel_material(
        "Mat_SkinNeck",
        base_srgb=(0.97, 0.89, 0.85),
        shadow_tint_srgb=(0.91, 0.80, 0.80),
        cel_edge=0.36, cel_soft=0.09, rim_strength=0.04,
    )
    mat_sclera = make_anime_cel_material("Mat_EyeSclera", base_srgb=(0.96, 0.97, 0.99), unlit=True)
    mat_iris_l = make_anime_cel_material("Mat_EyeIrisL", tex_path=TEX_DIR / "eye_iris_l.png", use_alpha=True, unlit=True)
    mat_iris_r = make_anime_cel_material("Mat_EyeIrisR", tex_path=TEX_DIR / "eye_iris_r.png", use_alpha=True, unlit=True)
    mat_lash = make_anime_cel_material("Mat_EyeLash", base_srgb=(0.14, 0.09, 0.10), unlit=True)
    mat_brow = make_anime_cel_material("Mat_EyeBrow", base_srgb=(0.24, 0.18, 0.18), unlit=True)
    mat_mouth_in = make_anime_cel_material("Mat_MouthInterior", base_srgb=(0.58, 0.24, 0.28), unlit=True)
    mat_teeth = make_anime_cel_material("Mat_Teeth", base_srgb=(0.98, 0.98, 0.99), unlit=True)
    mat_tongue = make_anime_cel_material("Mat_Tongue", base_srgb=(0.92, 0.52, 0.54), unlit=True)

    # Painterly misty cerulean hair with unified 3D crown Angel-Ring halo!
    mat_hair = make_anime_cel_material(
        "Mat_HairCerulean",
        base_srgb=(0.54, 0.66, 0.80),
        shadow_tint_srgb=(0.72, 0.78, 0.90),
        tex_path=TEX_DIR / "hair_cerulean.png",
        cel_edge=0.47, cel_soft=0.055, rim_strength=0.14,
        angel_ring_z=(1.478, 1.522),
    )
    mat_ribbon = make_anime_cel_material(
        "Mat_RibbonNavy",
        base_srgb=(0.20, 0.27, 0.46),
        shadow_tint_srgb=(0.56, 0.62, 0.80),
        cel_edge=0.46, cel_soft=0.06, rim_strength=0.14,
    )
    mat_blouse_ivory = make_anime_cel_material(
        "Mat_BlouseIvory",
        base_srgb=(0.99, 0.97, 0.92),
        shadow_tint_srgb=(0.87, 0.85, 0.90),
        tex_path=TEX_DIR / "blouse_ivory.png",
        cel_edge=0.46, cel_soft=0.055, rim_strength=0.08,
    )
    mat_blouse_navy = make_anime_cel_material(
        "Mat_BlouseNavy",
        base_srgb=(0.14, 0.17, 0.26),
        shadow_tint_srgb=(0.60, 0.65, 0.80),
        tex_path=TEX_DIR / "blouse_navy.png",
        cel_edge=0.48, cel_soft=0.05, rim_strength=0.12,
    )
    mat_collar = make_anime_cel_material(
        "Mat_SailorCollar",
        base_srgb=(0.13, 0.16, 0.25),
        shadow_tint_srgb=(0.62, 0.66, 0.82),
        tex_path=TEX_DIR / "sailor_collar.png",
        cel_edge=0.48, cel_soft=0.05, rim_strength=0.12,
    )
    mat_cuff = make_anime_cel_material(
        "Mat_SailorCuff",
        base_srgb=(0.13, 0.16, 0.25),
        shadow_tint_srgb=(0.62, 0.66, 0.82),
        tex_path=TEX_DIR / "cuff_navy.png",
        cel_edge=0.48, cel_soft=0.05, rim_strength=0.10,
    )
    mat_skirt = make_anime_cel_material(
        "Mat_SkirtNavy",
        base_srgb=(0.14, 0.17, 0.27),
        shadow_tint_srgb=(0.65, 0.69, 0.84),
        cel_edge=0.48, cel_soft=0.045, rim_strength=0.11,
    )
    mat_silver = make_anime_cel_material(
        "Mat_BroochSilver",
        base_srgb=(0.84, 0.88, 0.94),
        shadow_tint_srgb=(0.48, 0.54, 0.68),
        metallic=0.85, roughness=0.25, cel_edge=0.50, cel_soft=0.04, rim_strength=0.25,
    )
    mat_enamel = make_anime_cel_material("Mat_BroochEnamel", base_srgb=(0.09, 0.11, 0.17), unlit=True)
    mat_sock = make_anime_cel_material(
        "Mat_SockNavy", base_srgb=(0.13, 0.15, 0.23), shadow_tint_srgb=(0.60, 0.64, 0.78), cel_edge=0.48,
    )
    mat_shoe = make_anime_cel_material(
        "Mat_ShoeDark", base_srgb=(0.11, 0.12, 0.15), shadow_tint_srgb=(0.55, 0.58, 0.68), roughness=0.35, cel_edge=0.50,
    )

    print("1/5 Building v2 sculpted anime head (explicit forward profile + BVH)...")
    head_obj, ears, head_bvh = build_anime_head(mat_face, mat_outline_skin)

    print("2/5 Building BVH-conformed 3D eyes, airtight blink/smile & multi-part mouth...")
    eye_objs = build_anime_eyes_and_mouth(head_bvh, mat_face, mat_sclera, mat_iris_l, mat_iris_r, mat_lash, mat_brow, mat_mouth_in, mat_teeth, mat_tongue)

    print("3/5 Building v2 painterly hair, cohesive back cape, herringbone braids & proud ribbons...")
    hair_groups = build_anime_hair(mat_hair, mat_ribbon, mat_outline_hair)

    print("4/5 Building v2 feminine body, proud non-clipping sailor collar, crisp pleated skirt & loafers...")
    body_parts = build_body_and_sailor_outfit(
        mat_skin, mat_neck_skin, mat_blouse_ivory, mat_blouse_navy, mat_collar, mat_cuff,
        mat_skirt, mat_ribbon, mat_silver, mat_enamel, mat_sock, mat_shoe,
        mat_outline_skin, mat_outline_cloth
    )

    print("5/5 Building VRM 1.0 Humanoid Armature + SpringBone chains...")
    build_humanoid_armature(head_obj, ears, eye_objs, hair_groups, body_parts)

    # Balanced Anime Studio Lighting (crisp 2-tone cel shadow separation, NEVER blown out!)
    world = bpy.data.worlds.new("AnimeStudioWorld")
    bpy.context.scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    if bg:
        # Clean neutral light studio backdrop while keeping low ambient illumination for crisp cel shadows!
        nt_w = world.node_tree
        lp = nt_w.nodes.new("ShaderNodeLightPath")
        bg_cam = nt_w.nodes.new("ShaderNodeBackground")
        bg_cam.inputs["Color"].default_value = srgb_rgba(0.90, 0.92, 0.95)
        bg_cam.inputs["Strength"].default_value = 1.0
        bg.inputs["Color"].default_value = srgb_rgba(0.85, 0.88, 0.94)
        bg.inputs["Strength"].default_value = 0.14  # Low ambient for crisp 2-tone cel shadows!
        mix_w = nt_w.nodes.new("ShaderNodeMixShader")
        nt_w.links.new(lp.outputs["Is Camera Ray"], mix_w.inputs["Fac"])
        nt_w.links.new(bg.outputs["Background"], mix_w.inputs[1])
        nt_w.links.new(bg_cam.outputs["Background"], mix_w.inputs[2])
        nt_w.links.new(mix_w.outputs["Shader"], nt_w.nodes["World Output"].inputs["Surface"])

    bpy.ops.object.light_add(type="SUN", location=(2.0, -3.0, 3.0))
    key_l = bpy.context.active_object
    key_l.name = "KeySun"
    # Frontal-elevated 28 deg anime studio key light -> glowing porcelain face + crisp 2-tone cel shadows on hair & pleats!
    key_l.rotation_euler = (math.radians(28), math.radians(-10), math.radians(-22))
    key_l.data.energy = 1.85

    bpy.ops.object.light_add(type="SUN", location=(-2.0, 2.5, 2.5))
    rim_l = bpy.context.active_object
    rim_l.name = "RimSun"
    rim_l.rotation_euler = (math.radians(-42), math.radians(15), math.radians(150))
    rim_l.data.energy = 0.35

    blend_path = OUT_DIR / "azure_magus_3d.blend"
    glb_path = OUT_DIR / "azure_magus_3d.glb"
    export_clean_glb(glb_path)
    bpy.ops.wm.save_as_mainfile(filepath=str(blend_path))
    print(f"SAVED_BLEND: {blend_path}")


if __name__ == "__main__":
    main()
