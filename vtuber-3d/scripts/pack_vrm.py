"""Pack and verify 55 skin joints, 54 humanoid mappings and 10 VRM presets."""

import json
import struct
from pathlib import Path

ROOT = Path(r"D:\my-vtuber\vtuber-3d\blender")
IN_GLB = ROOT / "azure_magus_3d.glb"
OUT_VRM = ROOT / "azure_magus_3d.vrm"

# UniRig VRM bone name -> VRM 1.0 standard humanoid bone key
VRM_BONE_MAP = {
    "J_Bip_C_Hips": "hips",
    "J_Bip_C_Spine": "spine",
    "J_Bip_C_Chest": "chest",
    "J_Bip_C_UpperChest": "upperChest",
    "J_Bip_C_Neck": "neck",
    "J_Bip_C_Head": "head",
    "J_Adj_L_FaceEye": "leftEye",
    "J_Adj_R_FaceEye": "rightEye",
    "J_Bip_L_Shoulder": "leftShoulder",
    "J_Bip_L_UpperArm": "leftUpperArm",
    "J_Bip_L_LowerArm": "leftLowerArm",
    "J_Bip_L_Hand": "leftHand",
    "J_Bip_R_Shoulder": "rightShoulder",
    "J_Bip_R_UpperArm": "rightUpperArm",
    "J_Bip_R_LowerArm": "rightLowerArm",
    "J_Bip_R_Hand": "rightHand",
    "J_Bip_L_UpperLeg": "leftUpperLeg",
    "J_Bip_L_LowerLeg": "leftLowerLeg",
    "J_Bip_L_Foot": "leftFoot",
    "J_Bip_L_ToeBase": "leftToes",
    "J_Bip_R_UpperLeg": "rightUpperLeg",
    "J_Bip_R_LowerLeg": "rightLowerLeg",
    "J_Bip_R_Foot": "rightFoot",
    "J_Bip_R_ToeBase": "rightToes",
    "J_Bip_L_Thumb1": "leftThumbMetacarpal",
    "J_Bip_L_Thumb2": "leftThumbProximal",
    "J_Bip_L_Thumb3": "leftThumbDistal",
    "J_Bip_L_Index1": "leftIndexProximal",
    "J_Bip_L_Index2": "leftIndexIntermediate",
    "J_Bip_L_Index3": "leftIndexDistal",
    "J_Bip_L_Middle1": "leftMiddleProximal",
    "J_Bip_L_Middle2": "leftMiddleIntermediate",
    "J_Bip_L_Middle3": "leftMiddleDistal",
    "J_Bip_L_Ring1": "leftRingProximal",
    "J_Bip_L_Ring2": "leftRingIntermediate",
    "J_Bip_L_Ring3": "leftRingDistal",
    "J_Bip_L_Little1": "leftLittleProximal",
    "J_Bip_L_Little2": "leftLittleIntermediate",
    "J_Bip_L_Little3": "leftLittleDistal",
    "J_Bip_R_Thumb1": "rightThumbMetacarpal",
    "J_Bip_R_Thumb2": "rightThumbProximal",
    "J_Bip_R_Thumb3": "rightThumbDistal",
    "J_Bip_R_Index1": "rightIndexProximal",
    "J_Bip_R_Index2": "rightIndexIntermediate",
    "J_Bip_R_Index3": "rightIndexDistal",
    "J_Bip_R_Middle1": "rightMiddleProximal",
    "J_Bip_R_Middle2": "rightMiddleIntermediate",
    "J_Bip_R_Middle3": "rightMiddleDistal",
    "J_Bip_R_Ring1": "rightRingProximal",
    "J_Bip_R_Ring2": "rightRingIntermediate",
    "J_Bip_R_Ring3": "rightRingDistal",
    "J_Bip_R_Little1": "rightLittleProximal",
    "J_Bip_R_Little2": "rightLittleIntermediate",
    "J_Bip_R_Little3": "rightLittleDistal",
}


def read_glb(path: Path):
    data = path.read_bytes()
    magic, version, total_len = struct.unpack_from("<III", data, 0)
    assert magic == 0x46546C67 and version == 2
    offset = 12
    json_chunk = bin_chunk = None
    while offset < total_len:
        chunk_len, chunk_type = struct.unpack_from("<II", data, offset)
        offset += 8
        chunk_data = data[offset : offset + chunk_len]
        offset += chunk_len
        if chunk_type == 0x4E4F534A:
            json_chunk = json.loads(chunk_data.decode("utf-8"))
        elif chunk_type == 0x004E4942:
            bin_chunk = chunk_data
    assert json_chunk is not None and bin_chunk is not None
    return json_chunk, bin_chunk


def write_glb(path: Path, gltf: dict, bin_data: bytes):
    j_bytes = json.dumps(gltf, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    j_bytes += b" " * ((4 - (len(j_bytes) % 4)) % 4)
    b_bytes = bin_data + b"\x00" * ((4 - (len(bin_data) % 4)) % 4)
    total_len = 12 + 8 + len(j_bytes) + 8 + len(b_bytes)
    out = bytearray()
    out += struct.pack("<III", 0x46546C67, 2, total_len)
    out += struct.pack("<II", len(j_bytes), 0x4E4F534A)
    out += j_bytes
    out += struct.pack("<II", len(b_bytes), 0x004E4942)
    out += b_bytes
    path.write_bytes(bytes(out))


def pack_vrm():
    gltf, bin_data = read_glb(IN_GLB)
    nodes = gltf.get("nodes", [])
    meshes = gltf.get("meshes", [])

    name_to_node = {n.get("name"): i for i, n in enumerate(nodes) if n.get("name")}
    human_bones = {}
    for src_name, vrm_key in VRM_BONE_MAP.items():
        if src_name in name_to_node:
            human_bones[vrm_key] = {"node": name_to_node[src_name]}

    morph_map: dict[str, list[tuple[int, int]]] = {}
    for idx, n in enumerate(nodes):
        if "mesh" not in n:
            continue
        m = meshes[n["mesh"]]
        tnames = m.get("extras", {}).get("targetNames", [])
        for ti, tn in enumerate(tnames):
            morph_map.setdefault(tn, []).append((idx, ti))

    def binds_for(target_names: list[str], weight: float = 1.0):
        out = []
        for tn in target_names:
            for n_idx, t_idx in morph_map.get(tn, []):
                out.append({"node": n_idx, "index": t_idx, "weight": weight})
        return out

    def make_expr(binds):
        return {
            "morphTargetBinds": binds,
            "isBinary": False,
            "overrideBlink": "none",
            "overrideLookAt": "none",
            "overrideMouth": "none",
        }

    expressions_preset = {
        "blink": make_expr(binds_for(["blink_L", "blink_R"])),
        "blinkLeft": make_expr(binds_for(["blink_L"])),
        "blinkRight": make_expr(binds_for(["blink_R"])),
        "happy": make_expr(binds_for(["happy_L", "happy_R", "happy"])),
        "surprised": make_expr(binds_for(["oh"])),
        "aa": make_expr(binds_for(["aa"])),
        "ih": make_expr(binds_for(["ih"])),
        "ou": make_expr(binds_for(["ou"])),
        "ee": make_expr(binds_for(["ee"])),
        "oh": make_expr(binds_for(["oh"])),
    }

    expressions_preset["happy"]["overrideBlink"] = "block"
    for name in ("happy", "surprised"):
        expressions_preset[name]["overrideMouth"] = "block"
    assert len(human_bones) == 54 and len(gltf["skins"][0]["joints"]) == 55
    assert all(e["morphTargetBinds"] for e in expressions_preset.values())
    ext_used = gltf.setdefault("extensionsUsed", [])
    if "VRMC_vrm" not in ext_used:
        ext_used.append("VRMC_vrm")

    gltf.setdefault("extensions", {})["VRMC_vrm"] = {
        "specVersion": "1.0",
        "meta": {
            "name": "Azure Magus 3D (Tripo-H3.1 TYPE-MOON Sailor Heroine)",
            "version": "2.0.0",
            "authors": ["my-vtuber Studio"],
            "licenseUrl": "https://vrm.dev/licenses/1.0/",
            "avatarPermission": "everyone",
            "allowExcessivelyViolentUsage": False,
            "allowExcessivelySexualUsage": False,
            "commercialUsage": "personalNonProfit",
            "allowPoliticalOrReligiousUsage": False,
            "allowAntisocialOrHateUsage": False,
            "creditNotation": "unnecessary",
            "allowRedistribution": True,
            "modification": "allowModificationRedistribution",
        },
        "humanoid": {"humanBones": human_bones},
        "firstPerson": {
            "meshAnnotations": [
                {
                    "node": i,
                    "type": (
                        "auto"
                        if node["name"] == "AzureMagusBody"
                        else "both" if node["name"] == "Azure_Diamond" else "thirdPersonOnly"
                    ),
                }
                for i, node in enumerate(nodes)
                if "mesh" in node
            ]
        },
        "lookAt": {
            "offsetFromHeadBone": [0.0, 0.04, 0.0],
            "type": "bone",
            "rangeMapHorizontalInner": {"inputMaxValue": 90.0, "outputScale": 12.0},
            "rangeMapHorizontalOuter": {"inputMaxValue": 90.0, "outputScale": 12.0},
            "rangeMapVerticalDown": {"inputMaxValue": 90.0, "outputScale": 8.0},
            "rangeMapVerticalUp": {"inputMaxValue": 90.0, "outputScale": 8.0},
        },
        "expressions": {"preset": expressions_preset},
    }

    write_glb(OUT_VRM, gltf, bin_data)
    print(
        f"PACKED_VRM_1_0: {OUT_VRM} ({OUT_VRM.stat().st_size / 1e6:.2f} MB) | humanoid_bones={len(human_bones)} | expressions={len(expressions_preset)}"
    )


if __name__ == "__main__":
    pack_vrm()
