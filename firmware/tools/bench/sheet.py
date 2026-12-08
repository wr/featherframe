"""The label's art, from Figma's PDF, and a page of labels (W-1259).

Everything is drawn at 1200 dpi in black and white and cut down to the
printer's dots here: a dot is black when half of it is. Nothing is ever gray,
which a laser printer would screen into dots; the 4 pt small print shows it.
"""
from __future__ import annotations

import pathlib
import subprocess
import tempfile

import numpy as np
from PIL import Image, ImageDraw, ImageFont

ART_DPI = 1200
PT = ART_DPI / 72
LABEL = (3000, 1500)   # 2.5 x 1.25 in, in art dots

# The two fields each label has of its own, in points from its top left:
# left edge, baseline, type size, letter spacing, font; and the box around the
# sample the Figma frame shows there, which is cut out of the art.
FIELDS = {
    "serial": {"x": 4, "y": 36, "pt": 7.4, "track": 0.148, "font": "BarlowSemiCondensed-Bold.ttf",
               "box": (3.4, 28.4, 60, 38.9)},
    "password": {"x": 87, "y": 36, "pt": 7.4, "track": 0, "font": "BarlowSemiCondensed-Medium.ttf",
                 "box": (86.4, 28.4, 120, 38.9)},
}


def import_art(pdf) -> Image.Image:
    """The Figma frame exported as PDF -> the art with both fields blank."""
    with tempfile.TemporaryDirectory() as d:
        png = pathlib.Path(d) / "label.png"
        subprocess.run(["gs", "-q", "-dSAFER", "-dNOPAUSE", "-dBATCH", "-sDEVICE=pnggray", f"-r{ART_DPI}",
                        f"-sOutputFile={png}", str(pdf)], check=True)
        return blank_fields(Image.open(png))


def blank_fields(im: Image.Image) -> Image.Image:
    if im.size != LABEL:
        raise ValueError(f"The art is {im.size[0]} x {im.size[1]} dots, not a 2.5 x 1.25 in label")
    ink = np.array(im.convert("L")) < 128
    for name, f in FIELDS.items():
        x0, y0, x1, y1 = (round(v * PT) for v in f["box"])
        box = ink[y0:y1, x0:x1]
        if not box.any():
            raise ValueError(f"No sample {name} where the label should have one: export it showing, or fix FIELDS")
        if box[0].any() or box[-1].any() or box[:, 0].any() or box[:, -1].any():
            raise ValueError(f"The {name} box cuts through something: the artwork moved, so fix FIELDS")
        box[:] = False
    return Image.fromarray(~ink)


def label(art: Image.Image, fonts, serial: str, password: str) -> Image.Image:
    im = art.copy()
    draw = ImageDraw.Draw(im)
    for name, text in (("serial", serial), ("password", password)):
        f = FIELDS[name]
        font = ImageFont.truetype(str(pathlib.Path(fonts) / f["font"]), round(f["pt"] * PT))
        for i, ch in enumerate(text):
            # Placed by the width of everything before it, so kerning is kept.
            x = f["x"] * PT + font.getlength(text[:i + 1]) - font.getlength(ch) + i * f["track"] * PT
            draw.text((round(x), round(f["y"] * PT)), ch, font=font, fill=0, anchor="ls")
    return im


def reduce(im: Image.Image, dpi: int) -> Image.Image:
    k = ART_DPI // dpi
    ink = ~np.array(im)
    h, w = ink.shape
    return Image.fromarray(ink.reshape(h // k, k, w // k, k).sum(axis=(1, 3)) * 2 < k * k)


def _page(geo: dict, dpi: int) -> Image.Image:
    return Image.new("1", tuple(round(v * dpi) for v in geo["page_in"]), 1)


def corner(geo: dict, position: int, dpi: int) -> tuple[int, int]:
    """The top-left dot of label `position` (1 is top left, across then down)."""
    row, col = divmod(position - 1, geo["cols"])
    return tuple(round((geo["first_in"][a] + n * geo["pitch_in"][a] + geo["offset_mm"][a] / 25.4) * dpi)
                 for a, n in enumerate((col, row)))


def page(geo: dict, art: Image.Image, fonts, rows, dpi: int) -> Image.Image:
    im = _page(geo, dpi)
    for r in rows:
        im.paste(reduce(label(art, fonts, r.serial, r.password), dpi), corner(geo, r.position, dpi))
    return im


def alignment(geo: dict, dpi: int) -> Image.Image:
    """Every label's outline and a cross at its middle, to hold over a label sheet."""
    im = _page(geo, dpi)
    draw = ImageDraw.Draw(im)
    w, h = (round(v * dpi) for v in geo["label_in"])
    arm = dpi // 10
    for p in range(1, geo["cols"] * geo["rows"] + 1):
        x, y = corner(geo, p, dpi)
        cx, cy = x + w // 2, y + h // 2
        draw.rectangle([x, y, x + w - 1, y + h - 1], outline=0)
        draw.line([cx - arm, cy, cx + arm, cy], fill=0)
        draw.line([cx, cy - arm, cx, cy + arm], fill=0)
    return im
