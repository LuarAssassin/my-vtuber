"""Build the skinned Azure Magus model, EEVEE preview and exportable GLB."""

import sys
import math
from pathlib import Path


import bpy
from mathutils import Vector


ROOT = Path(r"D:\my-vtuber\vtuber-3d")
sys.path.insert(0, str(ROOT / "blender"))
from sculpt_tripo import refinish
from facial_surfaces import build_features
from fringe import add_locks
from oral_cavity import open_face, add_mouth

TRIPO_GLB = ROOT / "tripo" / "tripo_rigged_vrm.glb"
TEX_DIR = ROOT / "textures"
OUT_DIR = ROOT / "blender"
TEX_DIR.mkdir(parents=True, exist_ok=True)
OUT_DIR.mkdir(parents=True, exist_ok=True)


def srgb_to_lin(c: float) -> float:
    return (c / 12.92) if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def srgb_rgba(r: float, g: float, b: float, a: float = 1.0):
    return (srgb_to_lin(r), srgb_to_lin(g), srgb_to_lin(b), a)


def set_smooth(obj):
    if obj.type != "MESH":
        return
    for p in obj.data.polygons:
        p.use_smooth = True


def make_outline_material(name: str, srgb_color=(0.14, 0.14, 0.22)):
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


def add_inverted_outline(obj, outline_mat, thickness: float = 0.0012):
    obj.data.materials.append(outline_mat)
    mod = obj.modifiers.new("AnimeOutline", "SOLIDIFY")
    mod.thickness = thickness
    mod.offset = 1.0
    mod.use_flip_normals = True
    mod.use_rim = False
    mod.material_offset = len(obj.data.materials) - 1
    return mod


_MAT_EXPORT_PAIRS = []


def make_cel_material(
    name: str,
    base_srgb=(0.95, 0.90, 0.86),
    shadow_tint_srgb=(0.88, 0.84, 0.90),
    tex_path: Path | None = None,
    use_alpha: bool = False,
    cel_edge: float = 0.34,
    cel_soft: float = 0.14,
    rim_strength: float = 0.06,
    unlit: bool = False,
):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()

    base_lin = srgb_rgba(*base_srgb)
    sh_lin = srgb_rgba(*shadow_tint_srgb)
    rim_lin = srgb_rgba(0.90, 0.94, 1.0)

    out = nt.nodes.new("ShaderNodeOutputMaterial")
    out.location = (980, 0)

    tex_node = None
    if tex_path and tex_path.exists():
        img = bpy.data.images.load(str(tex_path), check_existing=True)
        img.pack()
        tex_node = nt.nodes.new("ShaderNodeTexImage")
        tex_node.image = img
        tex_node.location = (-520, 150)

    # Clean matte Principled BSDF for glTF/Three.js export (ZERO plastic specular!)
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.location = (480, -320)
    bsdf.inputs["Base Color"].default_value = base_lin
    bsdf.inputs["Roughness"].default_value = 0.92
    bsdf.inputs["Metallic"].default_value = 0.0
    if "Specular IOR Level" in bsdf.inputs:
        bsdf.inputs["Specular IOR Level"].default_value = 0.05
    if tex_node:
        nt.links.new(tex_node.outputs["Color"], bsdf.inputs["Base Color"])
        if use_alpha:
            nt.links.new(tex_node.outputs["Alpha"], bsdf.inputs["Alpha"])

    if unlit:
        em = nt.nodes.new("ShaderNodeEmission")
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
        # A stable directional threshold keeps cast-shadow noise off the painted face.
        geo = nt.nodes.new("ShaderNodeNewGeometry")
        light = nt.nodes.new("ShaderNodeVectorMath")
        light.operation = "DOT_PRODUCT"
        light.inputs[1].default_value = (-0.34, -0.82, 0.46)
        nt.links.new(geo.outputs["Normal"], light.inputs[0])

        ramp = nt.nodes.new("ShaderNodeValToRGB")
        ramp.color_ramp.elements[0].position = max(0.01, cel_edge - cel_soft)
        ramp.color_ramp.elements[0].color = (0.0, 0.0, 0.0, 1.0)
        ramp.color_ramp.elements[1].position = min(0.99, cel_edge + cel_soft)
        ramp.color_ramp.elements[1].color = (1.0, 1.0, 1.0, 1.0)
        nt.links.new(light.outputs["Value"], ramp.inputs["Fac"])

        mul_sh = nt.nodes.new("ShaderNodeMix")
        mul_sh.data_type = "RGBA"
        mul_sh.blend_type = "MULTIPLY"
        mul_sh.inputs["Factor"].default_value = 1.0
        mul_sh.inputs["A"].default_value = base_lin
        mul_sh.inputs["B"].default_value = sh_lin
        if tex_node:
            nt.links.new(tex_node.outputs["Color"], mul_sh.inputs["A"])

        mix_cel = nt.nodes.new("ShaderNodeMix")
        mix_cel.data_type = "RGBA"
        mix_cel.inputs["B"].default_value = base_lin
        nt.links.new(ramp.outputs["Color"], mix_cel.inputs["Factor"])
        nt.links.new(mul_sh.outputs["Result"], mix_cel.inputs["A"])
        if tex_node:
            nt.links.new(tex_node.outputs["Color"], mix_cel.inputs["B"])

        lw = nt.nodes.new("ShaderNodeLayerWeight")
        lw.inputs["Blend"].default_value = 0.20
        rim_ramp = nt.nodes.new("ShaderNodeValToRGB")
        rim_ramp.color_ramp.elements[0].position = 0.74
        rim_ramp.color_ramp.elements[0].color = (0.0, 0.0, 0.0, 1.0)
        rim_ramp.color_ramp.elements[1].position = 0.95
        rim_ramp.color_ramp.elements[1].color = (rim_strength, rim_strength, rim_strength, 1.0)
        nt.links.new(lw.outputs["Facing"], rim_ramp.inputs["Fac"])

        mix_rim = nt.nodes.new("ShaderNodeMix")
        mix_rim.data_type = "RGBA"
        mix_rim.blend_type = "SCREEN"
        mix_rim.inputs["B"].default_value = rim_lin
        nt.links.new(rim_ramp.outputs["Color"], mix_rim.inputs["Factor"])
        nt.links.new(mix_cel.outputs["Result"], mix_rim.inputs["A"])

        em = nt.nodes.new("ShaderNodeEmission")
        em.inputs["Strength"].default_value = 1.0
        nt.links.new(mix_rim.outputs["Result"], em.inputs["Color"])
        if use_alpha and tex_node:
            transp = nt.nodes.new("ShaderNodeBsdfTransparent")
            mix_a = nt.nodes.new("ShaderNodeMixShader")
            nt.links.new(tex_node.outputs["Alpha"], mix_a.inputs["Fac"])
            nt.links.new(transp.outputs["BSDF"], mix_a.inputs[1])
            nt.links.new(em.outputs["Emission"], mix_a.inputs[2])
            toon_out = mix_a.outputs["Shader"]
        else:
            toon_out = em.outputs["Emission"]

    nt.links.new(toon_out, out.inputs["Surface"])
    _MAT_EXPORT_PAIRS.append((mat, out, toon_out, bsdf.outputs["BSDF"]))
    return mat


def export_semantic_uv_masks(mesh_obj, out_json: Path, face_flags):
    """
    Export exact 3D-projected semantic UV triangle groups from the 98K-face Tripo mesh so Python PIL
    can perform surgical, commercial-grade anime texture refinement:
      - `face_skin`: smooth spotless porcelain skin (removes AI-scan mottling & cheek speck!)
      - `eyes`: sharpen & cool-shift irises to TYPE-MOON obsidian black + crisp catchlights!
      - `legs_skin`: smooth vertical side-profile seam streaks on thighs/knees!
      - `blouse_navy`: strictly blouse bodice & sleeves ONLY (strictly EXCLUDING silver brooch,
        sailor collar + white stripes, neckerchief, skin, and crisp ivory inner chest dickey!)
    """
    import json

    deps = bpy.context.evaluated_depsgraph_get()
    em = mesh_obj.evaluated_get(deps)
    me = em.to_mesh()
    uv_l = me.uv_layers.active.data
    mw = em.matrix_world

    groups = {
        "face_skin": [],
        "eyes": [],
        "legs_skin": [],
        "ivory_sleeves_shoulders": [],
        "blouse_navy": [],
        "collar_cuff": [],
        "brooch": [],
    }

    def add_poly(key: str, poly):
        uvs = [uv_l[li].uv for li in poly.loop_indices]
        if len(uvs) == 3:
            groups[key].append(
                [
                    (round(uvs[0].x, 5), round(uvs[0].y, 5)),
                    (round(uvs[1].x, 5), round(uvs[1].y, 5)),
                    (round(uvs[2].x, 5), round(uvs[2].y, 5)),
                ]
            )
        elif len(uvs) == 4:
            groups[key].append(
                [
                    (round(uvs[0].x, 5), round(uvs[0].y, 5)),
                    (round(uvs[1].x, 5), round(uvs[1].y, 5)),
                    (round(uvs[2].x, 5), round(uvs[2].y, 5)),
                ]
            )
            groups[key].append(
                [
                    (round(uvs[0].x, 5), round(uvs[0].y, 5)),
                    (round(uvs[2].x, 5), round(uvs[2].y, 5)),
                    (round(uvs[3].x, 5), round(uvs[3].y, 5)),
                ]
            )

    for poly in me.polygons:
        c = Vector((0.0, 0.0, 0.0))
        for vi in poly.vertices:
            c += mw @ me.vertices[vi].co
        c /= len(poly.vertices)

        if face_flags[poly.index] and c.z > 1.27:
            add_poly("face_skin", poly)
        if 1.35 < c.z < 1.40 and face_flags[poly.index]:
            add_poly("eyes", poly)

        # 2) Full 360-degree Exposed Legs & Knees Skin (includes 90-deg side-facing thigh/knee seams!)
        if 0.345 < c.z < 0.625 and abs(c.x) < 0.165:
            add_poly("legs_skin", poly)

        # 3) Silver Diamond Brooch at Sternum (keep gleaming silver on Winter Navy!)
        in_brooch = abs(c.x + 0.003) < 0.013 and 1.098 < c.z < 1.131 and c.y < -0.070
        if in_brooch:
            add_poly("brooch", poly)

        # 4) Explicit Sailor Collar & Wrist Cuffs mask (ONLY place white double stripes live!)
        in_front_collar = (c.y < 0.030 and c.z > 1.152 and abs(c.x) < 0.170) or (
            c.y < -0.035 and c.z > 1.108 and abs(c.x) < 0.105
        )
        in_back_collar = c.y > 0.030 and c.z > 1.075 and abs(c.x) < 0.160
        in_wrist_cuffs = 0.840 < c.z < 0.915 and abs(c.x) > 0.155 and abs(c.x) < 0.34
        if in_front_collar or in_back_collar or in_wrist_cuffs:
            add_poly("collar_cuff", poly)

        # 5) Ivory Sleeves & Shoulders cleanup mask (removes vertical side-profile sleeve line & black shoulder ink specks!)
        in_ivory_sleeve = 0.898 < c.z < 1.265 and abs(c.x) >= 0.110 and abs(c.x) < 0.34
        if in_ivory_sleeve and not in_wrist_cuffs:
            add_poly("ivory_sleeves_shoulders", poly)

        # 6) Blouse Bodice & Sleeves for Winter Navy (extends cleanly up under collar/neckerchief -> ZERO white under-collar fringe!)
        in_torso = 0.945 < c.z < 1.285 and abs(c.x) < 0.155
        in_sleeves = 0.858 < c.z < 1.275 and abs(c.x) >= 0.120 and abs(c.x) < 0.34
        in_dickey_or_neck = c.y < -0.020 and c.z > 1.132 and abs(c.x) < 0.068
        if (in_torso or in_sleeves) and not in_dickey_or_neck and not in_back_collar:
            add_poly("blouse_navy", poly)

    em.to_mesh_clear()
    out_json.write_text(json.dumps(groups), encoding="utf-8")
    print("EXPORTED_SEMANTIC_UV_MASKS:", {k: len(v) for k, v in groups.items()})


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version = 0
    bpy.context.scene.view_settings.view_transform = "Standard"
    bpy.ops.import_scene.gltf(filepath=str(TRIPO_GLB))

    # Remove helper Icosphere bone shape object if imported
    for o in list(bpy.data.objects):
        if o.type == "MESH" and o.parent is None:
            bpy.data.objects.remove(o, do_unlink=True)

    arm = bpy.data.objects["Armature"]
    char_mesh = [o for o in bpy.data.objects if o.type == "MESH" and o.parent == arm][0]
    char_mesh.name = "AzureMagusBody"

    # Normalize to 1.58m tall, feet at z=0.0, facing -Y (Blender front -> glTF +Z front!)
    arm.rotation_mode = "XYZ"
    arm.rotation_euler = (0.0, 0.0, -math.pi * 0.5)
    arm.scale = (1.61, 1.61, 1.61)
    bpy.context.view_layer.update()

    # Apply rotation & scale cleanly onto BOTH Armature & Mesh so bones & mesh share clean 1.58m meters!
    bpy.ops.object.select_all(action="DESELECT")
    arm.select_set(True)
    char_mesh.select_set(True)
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
    bpy.context.view_layer.update()

    set_smooth(char_mesh)
    flags, inner = refinish(char_mesh)
    if "--prepare" in sys.argv:
        export_semantic_uv_masks(char_mesh, ROOT / "tripo" / "semantic_uv_masks.json", flags)
        return

    # Replace glossy Tripo PBR material with crisp Matte-Anime 2-tone Cel-Shading + delicate dark ink outline!
    ivory_tex = TEX_DIR / "tripo_albedo_ivory.png"
    use_tex = ivory_tex if ivory_tex.exists() else (ROOT / "tripo" / "albedo_ivory_raw.png")

    mat_char = make_cel_material(
        "Mat_TripoAnimeBody",
        base_srgb=(1.0, 1.0, 1.0),
        shadow_tint_srgb=(0.91, 0.87, 0.92),  # Soft anime cool-lilac shadow, ZERO muddy dark gray!
        tex_path=use_tex,
        cel_edge=0.17,
        cel_soft=0.14,
        rim_strength=0.025,
    )
    mat_outline = make_outline_material("OutlineAnime", (0.14, 0.14, 0.22))
    char_mesh.data.materials.clear()
    char_mesh.data.materials.append(mat_char)
    set_smooth(char_mesh)
    # Omit the inverted hull over internal eye sockets; keep the jaw silhouette.
    face_material = make_cel_material("Mat_Porcelain", tex_path=use_tex, unlit=True)
    char_mesh.data.materials.append(face_material)
    for poly in char_mesh.data.polygons:
        if inner[poly.index]:
            poly.material_index = 1
    boundary = open_face(char_mesh, flags)
    add_inverted_outline(char_mesh, mat_outline, thickness=0.00077)
    clear = bpy.data.materials.new("NoInnerHull")
    clear.use_nodes = True
    nodes = clear.node_tree.nodes
    clear.node_tree.links.new(
        nodes.new("ShaderNodeBsdfTransparent").outputs[0], nodes.get("Material Output").inputs[0]
    )
    char_mesh.data.materials.append(clear)

    overlay_objs = []

    def register_feature(obj):
        # Facial overlays MUST NEVER cast drop-shadows onto the cheek behind them (kills oval Band-Aid shadow ring!)
        obj.visible_shadow = False
        overlay_objs.append(obj)

    def apply_exact_skin_weights(obj):
        """
        Skin overlay mesh to Armature using EXACT transferred UniRig vertex weights from AzureMagusBody!
        Uses a temporary keyless copy in the neutral pose so `obj`'s shape keys are
        NEVER mutated or corrupted by modifier_apply!
        """
        obj.parent = arm
        if obj.name != "Azure_Diamond":
            group = obj.vertex_groups.new(name="J_Bip_C_Head")
            group.add(list(range(len(obj.data.vertices))), 1.0, "REPLACE")
            obj.modifiers.new("Armature", "ARMATURE").object = arm
            return
        char_mesh.modifiers["AnimeOutline"].show_viewport = False

        # Sample on the neutral surface, before animation.
        tmp_mesh = bpy.data.meshes.new(f"_tmp_wt_{obj.name}")
        active_coords = [v.co.copy() for v in obj.data.vertices]
        faces = [tuple(p.vertices) for p in obj.data.polygons]
        tmp_mesh.from_pydata(active_coords, [], faces)
        tmp_obj = bpy.data.objects.new(f"_tmp_wt_{obj.name}", tmp_mesh)
        bpy.context.collection.objects.link(tmp_obj)

        bpy.ops.object.select_all(action="DESELECT")
        tmp_obj.select_set(True)
        bpy.context.view_layer.objects.active = tmp_obj
        dt = tmp_obj.modifiers.new("TransferSkinWeights", "DATA_TRANSFER")
        dt.object = char_mesh
        dt.use_vert_data = True
        dt.data_types_verts = {"VGROUP_WEIGHTS"}
        dt.vert_mapping = "POLYINTERP_NEAREST"
        bpy.ops.object.datalayout_transfer(modifier=dt.name)
        bpy.ops.object.modifier_apply(modifier=dt.name)

        # Copy transferred vertex groups & weights cleanly onto obj (NEVER touches obj.data.shape_keys!)
        vg_names = [g.name for g in tmp_obj.vertex_groups]
        for gname in vg_names:
            if gname not in obj.vertex_groups:
                obj.vertex_groups.new(name=gname)
        for vi, v in enumerate(tmp_obj.data.vertices):
            for g in v.groups:
                if g.weight > 1e-4:
                    obj.vertex_groups[vg_names[g.group]].add([vi], g.weight, "REPLACE")

        bpy.data.objects.remove(tmp_obj, do_unlink=True)
        bpy.data.meshes.remove(tmp_mesh, do_unlink=True)
        char_mesh.modifiers["AnimeOutline"].show_viewport = True

        am = obj.modifiers.new("Armature", "ARMATURE")
        am.object = arm

    add_locks(make_cel_material, register_feature, TEX_DIR)
    build_features(make_cel_material, register_feature, TEX_DIR)
    add_mouth(make_cel_material, register_feature, boundary)

    # Transfer from a keyless rest copy to preserve expression deltas.
    for ov in overlay_objs:
        apply_exact_skin_weights(ov)

    # Balanced Frontal-Elevated Anime Studio Lighting (crisp anime tones, ZERO harsh clay shadow!)
    world = bpy.data.worlds.new("AnimeStudioWorld")
    bpy.context.scene.world = world
    world.use_nodes = True
    nt_w = world.node_tree
    bg = nt_w.nodes.get("Background")
    if bg:
        lp = nt_w.nodes.new("ShaderNodeLightPath")
        bg_cam = nt_w.nodes.new("ShaderNodeBackground")
        bg_cam.inputs["Color"].default_value = srgb_rgba(0.90, 0.92, 0.96)
        bg_cam.inputs["Strength"].default_value = 1.0
        bg.inputs["Color"].default_value = srgb_rgba(0.90, 0.92, 0.96)
        bg.inputs["Strength"].default_value = 0.25
        mix_w = nt_w.nodes.new("ShaderNodeMixShader")
        nt_w.links.new(lp.outputs["Is Camera Ray"], mix_w.inputs["Fac"])
        nt_w.links.new(bg.outputs["Background"], mix_w.inputs[1])
        nt_w.links.new(bg_cam.outputs["Background"], mix_w.inputs[2])
        nt_w.links.new(mix_w.outputs["Shader"], nt_w.nodes["World Output"].inputs["Surface"])

    bpy.ops.object.light_add(type="SUN", location=(2.0, -3.0, 3.0))
    key_l = bpy.context.active_object
    key_l.name = "KeySun"
    key_l.rotation_euler = (math.radians(28), math.radians(-10), math.radians(-22))
    key_l.data.energy = 1.85

    # Guarantee ALL non-Basis shape keys start at 0.0 in .blend and glTF/VRM weights!
    for obj in bpy.data.objects:
        if obj.type == "MESH" and obj.data.shape_keys:
            for kb in obj.data.shape_keys.key_blocks:
                if kb.name != "Basis":
                    kb.value = 0.0

    # Export clean glTF 2.0 GLB (temporarily swap to Principled BSDF & hide Blender solidify outline for Three.js)
    for mat, out, _, gltf_sock in _MAT_EXPORT_PAIRS:
        mat.node_tree.links.new(gltf_sock, out.inputs["Surface"])
    char_mesh.modifiers["AnimeOutline"].show_viewport = False

    glb_out = OUT_DIR / "azure_magus_3d.glb"
    bpy.ops.export_scene.gltf(
        filepath=str(glb_out),
        export_format="GLB",
        export_texcoords=True,
        export_normals=True,
        export_materials="EXPORT",
        export_morph=True,
        export_morph_normal=False,
        export_skins=True,
        export_yup=True,
    )

    # glTF skins already reference the skeleton. Avoid a second parent transform.
    sys.path.insert(0, str(ROOT / "scripts"))
    from pack_vrm import read_glb, write_glb

    document, blob = read_glb(glb_out)
    # Match authored emission-only facial features in standalone glTF / VRM viewers too.
    unlit_names = {mat.name for mat, _, socket, _ in _MAT_EXPORT_PAIRS if socket.node.type == "EMISSION"}
    used = document.setdefault("extensionsUsed", [])
    if "KHR_materials_unlit" not in used:
        used.append("KHR_materials_unlit")
    for exported in document["materials"]:
        if exported.get("name") in unlit_names and exported["name"] != "Mat_TripoAnimeBody":
            extensions = exported.setdefault("extensions", {})
            extensions.pop("KHR_materials_specular", None)
            extensions["KHR_materials_unlit"] = {}
            exported["doubleSided"] = exported["name"] != "Mat_ProfileInk"
    scene = document["scenes"][document.get("scene", 0)]
    rig_node = next(node for node in document["nodes"] if node.get("name") == "Armature")
    for index in list(rig_node["children"]):
        if "skin" in document["nodes"][index]:
            rig_node["children"].remove(index)
            scene["nodes"].append(index)
    write_glb(glb_out, document, blob)
    char_mesh.modifiers["AnimeOutline"].show_viewport = True
    for mat, out, toon_sock, _ in _MAT_EXPORT_PAIRS:
        mat.node_tree.links.new(toon_sock, out.inputs["Surface"])

    blend_out = OUT_DIR / "azure_magus_tripo.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(blend_out))
    print(f"EXPORTED_TRIPO_VTUBER_GLB: {glb_out} ({glb_out.stat().st_size / 1e6:.2f} MB)")
    print(f"SAVED_BLEND: {blend_out}")


if __name__ == "__main__":
    main()
