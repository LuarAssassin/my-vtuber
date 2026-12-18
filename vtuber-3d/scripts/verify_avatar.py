"""Offline integrity checks for the exported skeleton, weights, face binds and published files."""

import hashlib
import json
from pathlib import Path
import numpy as np
from pack_vrm import IN_GLB, OUT_VRM, read_glb, VRM_BONE_MAP

ROOT = Path(__file__).resolve().parents[1]


def verify():
    doc, blob = read_glb(OUT_VRM)
    base, glb_blob = read_glb(IN_GLB)
    assert blob == glb_blob and doc["meshes"] == base["meshes"]
    rig = doc["extensions"]["VRMC_vrm"]
    assert rig["specVersion"] == "1.0"
    bones = rig["humanoid"]["humanBones"]
    joints = doc["skins"][0]["joints"]
    assert len(joints) == len(set(joints)) == 55
    for name, key in VRM_BONE_MAP.items():
        idx = bones[key]["node"]
        assert idx in joints and doc["nodes"][idx]["name"] == name
    presets = rig["expressions"]["preset"]
    assert len(presets) == 10
    for preset in presets.values():
        binds = preset["morphTargetBinds"]
        assert binds
        for bind in binds:
            node = doc["nodes"][bind["node"]]
            mesh = doc["meshes"][node["mesh"]]
            for prim in mesh["primitives"]:
                assert 0 <= bind["index"] < len(prim["targets"])
    node_mesh = {n["name"]: doc["meshes"][n["mesh"]] for n in doc["nodes"] if "mesh" in n}

    def vector_data(index):
        accessor = doc["accessors"][index]
        view = doc["bufferViews"][accessor["bufferView"]]
        assert accessor["componentType"] == 5126 and accessor["type"] == "VEC3"
        return np.ndarray(
            (accessor["count"], 3),
            dtype="<f4",
            buffer=blob,
            offset=view.get("byteOffset", 0) + accessor.get("byteOffset", 0),
            strides=(view.get("byteStride", 12), 4),
        ).astype(float)

    # Reconstruct the Studio/Blender slide from the exported morph deltas.
    # Remove the rest translation before testing the authored corneal radius.
    translation = next(n["translation"] for n in doc["nodes"] if n.get("name") == "Armature")
    arc_error = {}
    for side in ("L", "R"):
        upper = node_mesh["Azure_upper_" + side]
        prim = upper["primitives"][0]
        targets = upper["extras"]["targetNames"]
        rest = vector_data(prim["attributes"]["POSITION"]) - translation
        blink = vector_data(prim["targets"][targets.index("blink_" + side)]["POSITION"])
        arc = vector_data(prim["targets"][targets.index("arc_blink_" + side)]["POSITION"])
        mid = 1.3706 + 0.0022 * ((abs(rest[:, 0] + 0.0015) - 0.045) / 0.0235)
        for weight in (0.25, 0.5, 0.75):
            pose = rest + weight * blink + 4 * weight * (1 - weight) * arc
            rise = np.sqrt(0.061**2 - (pose[:, 1] - mid) ** 2) - np.sqrt(0.061**2 - (rest[:, 1] - mid) ** 2)
            error = np.max(abs(pose[:, 2] - rest[:, 2] - 0.14 * (pose[:, 1] - rest[:, 1]) - rise))
            assert error < 0.000002
            arc_error[f"{side}_{weight:.2f}"] = round(float(error) * 1000, 6)
        assert all(not prim.get("targets") for prim in node_mesh["Azure_iris_" + side]["primitives"])
        for part in ("upper", "under", "lash", "brow"):
            keys = node_mesh[f"Azure_{part}_{side}"]["extras"]["targetNames"]
            assert "blink_" + side in keys and "happy_" + side in keys
            if part != "brow":
                assert "arc_blink_" + side in keys and "arc_happy_" + side in keys
    oral = node_mesh["Azure_OralCavity"]
    materials = {doc["materials"][prim["material"]]["name"] for prim in oral["primitives"]}
    assert {"Mat_Throat", "Mat_Tongue", "Mat_Teeth", "Mat_Mucosa", "Mat_LipSkin"} <= materials
    body = node_mesh["AzureMagusBody"]
    jaw = {}
    for vowel in ("aa", "ih", "ou", "ee", "oh"):
        index = body["extras"]["targetNames"].index(vowel)
        jaw[vowel] = round(
            -1000
            * min(
                doc["accessors"][prim["targets"][index]["POSITION"]]["min"][1] for prim in body["primitives"]
            ),
            3,
        )
        assert jaw[vowel] > 0 and vowel in oral["extras"]["targetNames"]
    assert len(set(jaw.values())) == 5
    vertices = 0
    for mesh in doc["meshes"]:
        for prim in mesh["primitives"]:
            attrs = prim["attributes"]
            assert "JOINTS_0" in attrs
            acc = doc["accessors"][attrs["WEIGHTS_0"]]
            view = doc["bufferViews"][acc["bufferView"]]
            assert acc["componentType"] == 5126 and acc["type"] == "VEC4"
            weights = np.ndarray(
                (acc["count"], 4),
                dtype="<f4",
                buffer=blob,
                offset=view.get("byteOffset", 0) + acc.get("byteOffset", 0),
                strides=(view.get("byteStride", 16), 4),
            )
            assert np.isfinite(weights).all() and weights.min() >= 0
            assert np.allclose(weights.sum(1), 1, atol=1e-5)
            vertices += len(weights)
    hashes = {}
    for path in [IN_GLB, OUT_VRM, *(ROOT / "textures").glob("tripo_albedo_*.png")]:
        folder = "textures" if path.suffix == ".png" else "model"
        published = ROOT / "studio/public" / folder / path.name
        assert path.read_bytes() == published.read_bytes()
        hashes[path.name] = hashlib.sha256(path.read_bytes()).hexdigest()
    result = dict(
        joints=len(joints),
        humanoid=len(bones),
        presets=len(presets),
        normalized_vertices=vertices,
        iris_blink_morphs=0,
        studio_upper_lid_max_arc_error_mm=arc_error,
        jaw_drop_mm=jaw,
        public_sha256=hashes,
    )
    (ROOT / "qa/qa3d_integrity.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    print("AVATAR_CHECK", result)


if __name__ == "__main__":
    verify()
