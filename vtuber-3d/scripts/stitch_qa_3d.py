from pathlib import Path
from PIL import Image, ImageDraw

QA_DIR = Path(r"D:\my-vtuber\vtuber-3d\qa")
TMP_DIR = QA_DIR / "_tmp"


def make_grid(items, cols, tile_w, tile_h, out_path):
    rows = (len(items) + cols - 1) // cols
    canvas = Image.new("RGB", (cols * tile_w, rows * tile_h), (28, 32, 42))
    draw = ImageDraw.Draw(canvas)
    for idx, (label, path) in enumerate(items):
        r, c = divmod(idx, cols)
        im = Image.open(path).convert("RGB").resize((tile_w, tile_h), Image.Resampling.LANCZOS)
        ox, oy = c * tile_w, r * tile_h
        canvas.paste(im, (ox, oy))
        draw.rectangle(
            [ox + 6, oy + 6, ox + min(tile_w - 12, 14 + len(label) * 7), oy + 26], fill=(16, 20, 32)
        )
        draw.text((ox + 10, oy + 10), label, fill=(242, 248, 255))
        draw.rectangle([ox, oy, ox + tile_w - 1, oy + tile_h - 1], outline=(70, 82, 106), width=1)
    canvas.save(out_path)
    print(f"SAVED: {out_path}")


make_grid(
    [
        ("A: Front (0 deg)", TMP_DIR / "turn_0.png"),
        ("B: 3/4 View (36 deg)", TMP_DIR / "turn_1.png"),
        ("C: Side Profile (90 deg)", TMP_DIR / "turn_2.png"),
        ("D: Back View (180 deg)", TMP_DIR / "turn_3.png"),
    ],
    cols=4,
    tile_w=420,
    tile_h=665,
    out_path=QA_DIR / "qa3d_turnaround.png",
)

make_grid(
    [
        ("A: Front Face Neutral", TMP_DIR / "face_a.png"),
        ("B: 3/4 Face Close-Up", TMP_DIR / "face_b.png"),
        ("C: Side Profile Close-Up", TMP_DIR / "face_c.png"),
        ("D: Calm Blink (Closed)", TMP_DIR / "face_d.png"),
        ("E: Happy Smile + A Mouth", TMP_DIR / "face_e.png"),
        ("F: Navy Outfit + 3D Head Turn + O", TMP_DIR / "face_f.png"),
    ],
    cols=3,
    tile_w=460,
    tile_h=460,
    out_path=QA_DIR / "qa3d_face_expressions.png",
)

make_grid(
    [
        (label, TMP_DIR / f"detail_{idx}.png")
        for idx, label in enumerate(
            ["Rest", "Wink + I", "Low + Happy + E", "Wink + U", "45% blink + A/O", "Profile + blink + A"]
        )
    ],
    3,
    540,
    420,
    QA_DIR / "qa3d_macro.png",
)

make_grid(
    [
        (label, TMP_DIR / f"pose_{i}.png")
        for i, label in enumerate(["-30 deg / A", "-15 deg / I", "0 deg / U", "+15 deg / E", "+30 deg / O"])
    ],
    5,
    380,
    390,
    QA_DIR / "qa3d_head_turn.png",
)
