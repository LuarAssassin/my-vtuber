"""
Alibaba Cloud Bailian (DashScope) Tripo-H3.1 Ultra + Tripo-AutoRig (VRM) Pipeline.
Reads DashScope API key from DASHSCOPE_API_KEY env var (or DASHSCOPE_API_KEY_FILE).
"""
import base64
import json
import os
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
VIEWS_DIR = ROOT / "refs" / "views"
OUT_DIR = ROOT / "tripo"
OUT_DIR.mkdir(parents=True, exist_ok=True)

BASE_GEN_URL = "https://dashscope.aliyuncs.com/api/v1/services/aigc/video-generation/3d-generation"
BASE_TASK_URL = "https://dashscope.aliyuncs.com/api/v1/tasks"


def get_api_key() -> str:
    if os.environ.get("DASHSCOPE_API_KEY"):
        return os.environ["DASHSCOPE_API_KEY"].strip()
    key_file = os.environ.get("DASHSCOPE_API_KEY_FILE")
    if key_file:
        return Path(key_file).read_text(encoding="utf-8").strip()
    raise RuntimeError("Set DASHSCOPE_API_KEY or DASHSCOPE_API_KEY_FILE environment variable.")


def img_to_data_uri(path: Path) -> str:
    ext = path.suffix.lower().lstrip(".")
    mime = "image/png" if ext == "png" else "image/jpeg"
    b64 = base64.b64encode(path.read_bytes()).decode("ascii")
    return f"data:{mime};base64,{b64}"


def post_async(payload: dict) -> dict:
    key = get_api_key()
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        BASE_GEN_URL,
        data=data,
        headers={
            "Authorization": f"Bearer {key}",
            "Content-Type": "application/json",
            "X-DashScope-Async": "enable",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8", "ignore")
        raise RuntimeError(f"HTTP {e.code}: {body}") from e


def poll_task(task_id: str, interval: float = 8.0, max_wait: float = 600.0) -> dict:
    key = get_api_key()
    t0 = time.time()
    while True:
        req = urllib.request.Request(
            f"{BASE_TASK_URL}/{task_id}",
            headers={"Authorization": f"Bearer {key}"},
        )
        with urllib.request.urlopen(req, timeout=30) as r:
            res = json.loads(r.read().decode("utf-8"))
        out = res.get("output", {})
        status = out.get("task_status", "UNKNOWN")
        elapsed = int(time.time() - t0)
        print(f"  [{elapsed:3d}s] task={task_id} status={status}", flush=True)
        if status in ("SUCCEEDED", "FAILED", "CANCELED", "UNKNOWN"):
            return res
        if time.time() - t0 > max_wait:
            raise TimeoutError(f"Task {task_id} timed out after {max_wait}s")
        time.sleep(interval)


def download_file(url: str, dest: Path):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=180) as r:
        dest.write_bytes(r.read())
    print(f"DOWNLOADED: {dest} ({dest.stat().st_size / 1e6:.2f} MB)", flush=True)


def run_generate(mode: str = "multiview_fb"):
    front_uri = img_to_data_uri(VIEWS_DIR / "front.png")
    back_uri = img_to_data_uri(VIEWS_DIR / "back.png")

    if mode == "single_front":
        inp = {"image": front_uri}
    elif mode == "multiview_4":
        left_uri = img_to_data_uri(VIEWS_DIR / "side_facing_right.png")
        right_uri = img_to_data_uri(VIEWS_DIR / "side_facing_left.png")
        inp = {"images": [front_uri, left_uri, back_uri, right_uri]}
    elif mode == "multiview_fb_empty":
        inp = {"images": [front_uri, "", back_uri, ""]}
    else:
        inp = {"images": [front_uri, None, back_uri, None]}

    payload = {
        "model": "Tripo/Tripo-H3.1",
        "input": inp,
        "parameters": {
            "geometry_quality": "ultra",
            "texture_quality": "detailed",
            "texture_alignment": "original_image",
            "texture": True,
            "pbr": True,
            "face_limit": 100000,
        },
    }
    print(f"Submitting Tripo/Tripo-H3.1 ({mode})...", flush=True)
    resp = post_async(payload)
    task_id = resp["output"]["task_id"]
    print(f"GEN_TASK_ID: {task_id}", flush=True)

    result = poll_task(task_id, interval=8.0, max_wait=600.0)
    meta_path = OUT_DIR / f"gen_{mode}_result.json"
    meta_path.write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")

    out = result.get("output", {})
    if out.get("task_status") != "SUCCEEDED":
        print("GEN_FAILED:", json.dumps(result, ensure_ascii=False), flush=True)
        sys.exit(1)

    print("GEN_SUCCEEDED:", json.dumps(out, ensure_ascii=False), flush=True)
    # Extract model URLs cleanly regardless of Bailian nesting format
    results = out.get("results") or []
    urls = {}
    if isinstance(results, list) and results:
        urls = results[0] if isinstance(results[0], dict) else {}
    elif isinstance(out, dict):
        urls = out

    for k in ("pbr_model_url", "base_model_url", "model_url", "model"):
        u = urls.get(k) or out.get(k)
        if isinstance(u, str) and u.startswith("http"):
            download_file(u, OUT_DIR / f"tripo_{mode}_{k}.glb")
    for k in ("rendered_image_url", "rendered_image"):
        u = urls.get(k) or out.get(k)
        if isinstance(u, str) and u.startswith("http"):
            ext = ".webp" if ".webp" in u.lower() else ".png"
            download_file(u, OUT_DIR / f"tripo_{mode}_preview{ext}")


def run_autorig(original_task_id: str, spec: str = "vrm", model_version: str = "v3.0-20260909"):
    payload = {
        "model": "Tripo/Tripo-AutoRig",
        "input": {
            "original_model_task_id": original_task_id,
        },
        "parameters": {
            "rig_type": "biped",
            "spec": spec,
            "out_format": "glb",
            "model_version": model_version,
        },
    }
    print(f"Submitting Tripo/Tripo-AutoRig (spec={spec}, ver={model_version}) for {original_task_id}...", flush=True)
    resp = post_async(payload)
    task_id = resp["output"]["task_id"]
    print(f"RIG_TASK_ID: {task_id}", flush=True)

    result = poll_task(task_id, interval=8.0, max_wait=600.0)
    meta_path = OUT_DIR / f"rig_{spec}_result.json"
    meta_path.write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")

    out = result.get("output", {})
    if out.get("task_status") != "SUCCEEDED":
        print("RIG_FAILED:", json.dumps(result, ensure_ascii=False), flush=True)
        sys.exit(1)

    print("RIG_SUCCEEDED:", json.dumps(out, ensure_ascii=False), flush=True)
    results = out.get("results") or []
    urls = results[0] if (isinstance(results, list) and results and isinstance(results[0], dict)) else out
    for k in ("model_url", "pbr_model_url", "model", "rigged_model_url"):
        u = urls.get(k) or out.get(k)
        if isinstance(u, str) and u.startswith("http"):
            download_file(u, OUT_DIR / f"tripo_rigged_{spec}.glb")
            break


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "gen"
    if cmd == "gen":
        mode = sys.argv[2] if len(sys.argv) > 2 else "multiview_fb"
        run_generate(mode)
    elif cmd == "rig":
        tid = sys.argv[2]
        spec = sys.argv[3] if len(sys.argv) > 3 else "vrm"
        ver = sys.argv[4] if len(sys.argv) > 4 else "v3.0-20260909"
        run_autorig(tid, spec, ver)
