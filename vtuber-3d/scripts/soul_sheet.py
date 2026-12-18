"""One scale-matched plate from Blender and native 1280x720 live frames."""

from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
import numpy as np

root = Path(__file__).resolve().parents[1]
qa = root / "qa"
tmp = qa / "_tmp"
sheet = Image.new("RGB", (2560, 1800), "#131b2d")
draw = ImageDraw.Draw(sheet)
font = ImageFont.truetype("C:/Windows/Fonts/segoeuib.ttf", 23)
small = ImageFont.truetype("C:/Windows/Fonts/segoeui.ttf", 20)


def label(x, y, text):
    draw.text((x, y), text, font=font, fill="#c2defb")


def place(image, x, y, w, h, title=""):
    if not isinstance(image, Image.Image):
        image = Image.open(tmp / image)
    sheet.paste(image.convert("RGB").resize((w, h), Image.Resampling.LANCZOS), (x, y))
    if title:
        draw.rectangle((x + 6, y + 6, x + 22 + draw.textlength(title, font=small), y + 36), fill="#171e30")
        draw.text((x + 14, y + 6), title, font=small, fill="white")


label(12, 6, "01    Ivory    /    matched crown to chin")
ref = Image.open(root.parent / "assets/master/master_ivory.jpg")
place(ref.crop((228, 67, 636, 475)), 0, 44, 408, 408, "Master")
front = Image.open(tmp / "face_a.png")
# Crown on either side of the antenna. Locate the chin where skin meets neck shadow.
rgb = np.array(front.convert("RGB"), dtype=float)
crown = int(np.where((rgb[49:120, 264:296, 0] < 200).sum(1) > 12)[0][0] + 49)
chin = int(np.where((rgb[335:399, 269, 1] < 160))[0][0] + 335)
scale = (chin - crown) / 325
box = (270 - 204 * scale, crown - 61 * scale, 270 + 204 * scale, crown + 347 * scale)
place(
    front.transform((408, 408), Image.Transform.EXTENT, box, Image.Resampling.BICUBIC),
    412,
    44,
    408,
    408,
    "3D",
)
label(840, 6, "02    Lid travel    /    fixed iris")
for i in range(5):
    place(f"slide_{i}.png", 836 + (i % 3) * 575, 44 + (i // 3) * 207, 571, 205, f"{25*i}%")
place(
    Image.open(root.parent / "assets/master/master_navy.jpg").crop((188, 461, 676, 837)),
    1986,
    251,
    266,
    205,
    "Navy",
)
place(Image.open(tmp / "knot.png").crop((36, 119, 564, 480)), 2256, 251, 300, 205, "3D")
label(12, 462, "03    Oral depth    /    A and O")
for j, vowel in enumerate(("aa", "oh")):
    for i, a in enumerate((0, 45, 90)):
        place(
            Image.open(tmp / f"oral_{vowel}_{a}.png").crop((0, 18, 480, 337)),
            i * 405,
            501 + j * 270,
            401,
            266,
            f"{vowel[0].upper()}   {a}°",
        )
label(1230, 462, "04    Low angle    /    expression linkage")
for i, (name, title) in enumerate([("smile", "Happy + smile"), ("wink", "Wink + I")]):
    place(Image.open(tmp / f"low_{name}.png").crop((0, 55, 500, 461)), 1226 + i * 669, 501, 665, 536, title)
label(12, 1042, "05    Midnight Mansion    /    live 1280 x 720    /    Ivory and Winter Navy")
for i, outfit in enumerate(("ivory", "navy")):
    place(Image.open(qa / f"_tmp_live/broadcast_{outfit}.png"), i * 1280, 1080, 1280, 720)
sheet.save(qa / "qa3d_soul_acceptance.png")
print("Crown, chin and matched scale", crown, chin, scale)
