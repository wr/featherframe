#!/usr/bin/env python3
"""Bake the boot + first-time-setup panel screens into firmware/src/ff_screens.h.

Renders 5 screens at the panel's native 1404x1872 and PackBits-compresses them
into a C header the firmware blits. The boot screens compose the bough-and-wren
art (./art/plate_*.png — drawn through the plates' own image pipeline by
boot_art.py, in the Havell manner) with type set by the SERVER's own typography
module — the wordmark is the plate title style (the bundled script at the
plates' auto-fit title size) and the version line is the plates' engraved
capitals — so the boot face always matches the plates. Pills use Inter
(./fonts) for legibility at a glance.
Run after changing the art, copy, or layout:

    server/.venv/bin/python firmware/tools/screens/bake_screens.py [--preview]

--preview also writes contact_sheet.png next to this script for eyeballing.

With --size it bakes ONE header instead, for a panel the firmware was not
written for (W-819, -DFF_GENERIC_PANEL): the EE02's full-refresh set at any
size, letterboxed on paper when the panel is not 3:4.

    bake_screens.py --size 480x800 --format gray16 --rotation 90 \
        --out firmware/src/ff_screens_mine.h [--name LABEL] [--preview]
"""
import json
import os
import sys
import numpy as np
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
sys.path.insert(0, os.path.join(REPO, "server"))

from featherframe.render import system, theme, typography  # noqa: E402  (needs sys.path)

# The panel's 16 gray levels render lighter than the source, so darken the midtones
# before quantizing (gamma > 1). This MUST be a fixed, content-independent curve —
# a mean-based contrast (ImageEnhance) maps the identical birdhouse to different
# values per screen, which would make the whole house diff and flash. Tune on-panel.
WHITE_PT = 246      # anything this light snaps to pure white (the v2 art's ~253 bg
                    # would otherwise quantize to a faint gray box behind the house)
GRAY_GAMMA = 1.4    # >1 darkens the midtones the panel renders too light
def _build_lut():
    lut = []
    for i in range(256):
        v = min(255.0, i * 255.0 / WHITE_PT)      # white-point stretch
        v = (v / 255.0) ** GRAY_GAMMA * 255.0      # darken midtones
        lut.append(min(255, round(v)))
    return lut
_GAMMA_LUT = _build_lut()

def apply_curve(im):
    return im.convert("L").point(_GAMMA_LUT)

# 8x8 ordered (Bayer) dither, POSITION-stable: a given grey at a given (x,y)
# always maps to the same bit no matter what's beside it — so a dithered box
# stays byte-identical wherever the screens share content. Used only where a
# box must be binary (=> DU, no flash) but the art is tonal, like the wren.
_BAYER8 = np.array([
    [ 0, 48, 12, 60,  3, 51, 15, 63],
    [32, 16, 44, 28, 35, 19, 47, 31],
    [ 8, 56,  4, 52, 11, 59,  7, 55],
    [40, 24, 36, 20, 43, 27, 39, 23],
    [ 2, 50, 14, 62,  1, 49, 13, 61],
    [34, 18, 46, 30, 33, 17, 45, 29],
    [10, 58,  6, 54,  9, 57,  5, 53],
    [42, 26, 38, 22, 41, 25, 37, 21],
], dtype=np.float32)

def to_1bit(im, phase=(0, 0)):
    """Grey L image -> 0/255 via ordered dither. `phase` = the crop's top-left
    in canvas coords, so a cropped region dithers exactly as it would in situ."""
    a = np.asarray(im.convert("L"), dtype=np.float32)
    h, w = a.shape
    thresh = (_BAYER8 + 0.5) / 64.0 * 255.0
    ty, tx = phase[1] % 8, phase[0] % 8
    tile = np.tile(thresh, ((h + 15) // 8, (w + 15) // 8))[ty:ty + h, tx:tx + w]
    bw = (a > tile).astype(np.uint8) * 255      # 255 = white
    return Image.fromarray(bw, mode="L")

ART = os.path.join(HERE, "art")
FONTS = os.path.join(REPO, "server", "featherframe", "fonts")
OUT_H = os.path.join(REPO, "firmware", "src", "ff_screens.h")

W, H = 1404, 1872
ROMAN = os.path.join(FONTS, "EBGaramond[wght].ttf")
ITALIC = os.path.join(FONTS, "EBGaramond-Italic[wght].ttf")
SANS = os.path.join(HERE, "fonts", "Inter-Medium.otf")

# The splash's version line is not baked: the firmware sets its own
# FF_FW_VERSION there at boot from these glyphs (version_glyphs), so the line
# is always the build on the glass. "v 0.2.4" for a release, "dev 2026.09.24"
# for a dev build.
VERSION_CHARS = "vde0123456789. "

def font(size, italic=False, weight=None):
    f = ImageFont.truetype(ITALIC if italic else ROMAN, size)
    if weight:
        try: f.set_variation_by_axes([weight])
        except Exception: pass
    return f

def sans(size):
    return ImageFont.truetype(SANS, size)

def text_v(draw, x, yc, s, fnt, fill=0):
    asc, desc = fnt.getmetrics()
    draw.text((x, yc - (asc + desc) / 2), s, font=fnt, fill=fill)

def diamond(draw, cx, cy, r, fill=0):
    draw.polygon([(cx, cy - r), (cx + r, cy), (cx, cy + r), (cx - r, cy)], fill=fill)

def wifi_glyph(draw, cx, cy, s, fill=0):
    for rad in (s, s * 0.62, s * 0.30):
        draw.arc([cx - rad, cy - rad, cx + rad, cy + rad], 225, 315,
                 fill=fill, width=max(3, int(s * 0.12)))
    draw.ellipse([cx - s * 0.07, cy - s * 0.07, cx + s * 0.07, cy + s * 0.07], fill=fill)

def check(draw, cx, cy, s, fill=255, width=6):
    draw.line([(cx - s * 0.5, cy), (cx - s * 0.1, cy + s * 0.45), (cx + s * 0.6, cy - s * 0.55)],
              fill=fill, width=width, joint="curve")

# -- the loading mark --------------------------------------------------------
# Three small diamonds (the splash footer's separator motif): the active one is
# solid, the others hollow rings. The firmware sweeps the solid diamond left to
# right as a fast DU partial (pure black/white, so no flash) — motion, not a
# blink, is what reads as "loading, not stuck" on a panel this slow. Frame k of
# FF_LOADER_FRAMES lights diamond k; the baked screens carry frame 0.
LOADER_R = 9          # half-height of one diamond
LOADER_PITCH = 30     # diamond center-to-center
LOADER_SLOT_W = LOADER_PITCH * 2 + LOADER_R * 2
LOADER_FRAMES = 3

def draw_loader_mark(draw, cx, cy, frame=0):
    for k in range(3):
        x = cx + (k - 1) * LOADER_PITCH
        diamond(draw, x, cy, LOADER_R, fill=255)
        if k != frame:
            diamond(draw, x, cy, LOADER_R - 3.5, fill=0)

def new_canvas():
    c = Image.new("L", (W, H), 255)
    return c, ImageDraw.Draw(c)

# The setup card's steps (W-1262), in Wells's words. It stops where the Wi-Fi
# page takes over: that page has its own instructions, and the frame shows a
# code after it. Step 1 is there because e-paper keeps its picture with the
# power off. Only a kit Wells built is sure to have the status LED, and only
# those have a label's password: an open kit's card leaves the LED out.
SETUP_STEPS = ["Plug in your frame.",
               "Join the following Wi-Fi network\nfrom your phone or computer:",
               "A setup screen should appear on\nyour phone. If not, visit the following\n"
               "URL in your device\u2019s browser:"]
SETUP_LED = "\nThe status LED will pulse blue."
SETUP_NETWORK = ("Network", "Featherframe-Setup")
SETUP_PASSWORD = "Password"
SETUP_PAGE = ("URL", "192.168.4.1")          # Android often opens no page (W-614)
# A kit with a password burned into its chip locks the hotspot with it, and
# shows it (W-1261). Every kit's is its own, so the bake leaves room for eight
# letters and the firmware sets them there (ff_stamp_password): white on black
# in the pill, black on white and larger on the setup card. Each letter is a
# cell of one size, laid over the empty end of the one before it, so the
# spacing is the typeface's own: even cells read as if the password had spaces
# in it.
PW_CHARS = "abcdefghjkmnpqrstuvwxyz23456789"   # firmware/tools/bench/labels.py's ALPHABET
PW_LEN = 8
SETUP_VALUE_SIZE = 44                # what the owner reads off the card and types
# name: (type size, cell w, h: sheet px, holds an m; the baseline down from the
# cell's top; space ahead of each letter, inside its cell; ink, paper)
PW_FACES = {"pill": (34, 32, 40, 30, 2, 255, 0),                    # the pills' own type (PILL_TEXT_SIZE)
            "card": (SETUP_VALUE_SIZE, 42, 52, 38, 2, 0, 255)}
# The pill's room: 8 letters come to 171 px or so, and the pill's end takes
# what a password full of m's runs over.
PW_ROOM = 192
PW_AT = {}                           # screen name, or "toast": the first cell's left and top

def _pw_face(place):
    return "pill" if place == "toast" else "card"

def _pw_place(name, x, baseline):
    PW_AT[name] = (2 * round(x / 2), 2 * round((baseline - PW_FACES[_pw_face(name)][3]) / 2))

def _pw_cells(face, scale=1.0):
    """Every letter's cell, upright, at a panel's scale, and the step to the
    next letter. All of it even px: a native row is whole bytes."""
    even = lambda v: 2 * round(v / 2)
    pt, w, h, base, track, ink, paper = PW_FACES[face]
    size, fnt = (even(w * scale), even(h * scale)), sans(pt * scale)
    cells = []
    for ch in PW_CHARS:
        im = Image.new("L", size, paper)
        ImageDraw.Draw(im).text((track * scale, base * scale), ch, font=fnt, fill=ink, anchor="ls")
        cells.append((im, even(fnt.getlength(ch) + track * scale)))
    return cells

def screen_setup(bare=None, locked=False):
    # First-run instructions. The splash's own setting, pixel for pixel —
    # the limb full-bleed off the right edge and the wordmark beneath it —
    # with the card laid over the lower half of the art (W-742), so the
    # handover to the boot flow keeps the art where it was. A paper halo
    # keeps the card's shape where its edge crosses the limb's own black.
    # Everything the owner types or looks for on their phone is in a white
    # table under its step, in the pills' Inter (W-1262).
    # `bare` (a gray level) draws everything but the art, on that gray: see
    # on_color_art.
    if bare is None:
        c = Image.new("RGBA", (W, H), (255, 255, 255, 255))
        c.alpha_composite(BASE, BASE_XY)
        im = c.convert("L")
    else:
        im = Image.new("L", (W, H), bare)
    draw_wordmark(im)
    d = ImageDraw.Draw(im)
    fnt = font(46, weight=600)   # semibold: reversed type on e-ink loses weight
    numf = font(34, weight=600)
    labelf, valuef = font(38, weight=600), sans(SETUP_VALUE_SIZE)
    steps = [SETUP_STEPS[0] + (SETUP_LED if locked else ""), *SETUP_STEPS[1:]]
    tables = [[], [SETUP_NETWORK] + ([(SETUP_PASSWORD, None)] if locked else []), [SETUP_PAGE]]
    cap = lambda f: -f.getbbox("H", anchor="ls")[1]
    # One label column for both tables, as wide as its widest label.
    labelw = max(d.textlength(k, font=labelf) for t in tables for k, _ in t)
    # The tables run the width of the widest step.
    tablew = int(max(d.textlength(ln, font=fnt) for s in steps for ln in s.split("\n")))
    cardw = SETUP_TEXT_X + tablew + 74
    cardh = (2 * SETUP_PAD_Y + sum(cap(fnt) + s.count("\n") * SETUP_LEAD for s in steps)
             + sum(SETUP_TABLE_GAP + SETUP_ROW_H * len(t) for t in tables if t)
             + SETUP_STEP_GAP * (len(steps) - 1))
    x0, y0 = (W - cardw) // 2, SETUP_CARD_CY - cardh // 2
    halo = SETUP_CARD_HALO
    d.rounded_rectangle([x0 - halo, y0 - halo, x0 + cardw + halo, y0 + cardh + halo],
                        radius=24 + halo, fill=255)
    d.rounded_rectangle([x0, y0, x0 + cardw, y0 + cardh], radius=24, fill=0)
    R, tx = 28, x0 + SETUP_TEXT_X
    y = y0 + SETUP_PAD_Y
    for i, (step, table) in enumerate(zip(steps, tables), 1):
        cy = y + cap(fnt) / 2                     # the number sits on the step's first line
        d.ellipse([x0 + 60, cy - R, x0 + 60 + 2 * R, cy + R], fill=255)
        d.text((x0 + 60 + R, cy), str(i), font=numf, fill=0, anchor="mm")
        for n, line in enumerate(step.split("\n")):
            base = y + cap(fnt) + n * SETUP_LEAD
            d.text((tx, base), line, font=fnt, fill=255, anchor="ls")
        y = base
        if table:
            y += SETUP_TABLE_GAP
            d.rounded_rectangle([tx, y, tx + tablew, y + SETUP_ROW_H * len(table)], radius=16, fill=255)
            for n, (label, value) in enumerate(table):
                if n:
                    d.rectangle([tx + SETUP_PAD_X, y - 1, tx + tablew - SETUP_PAD_X, y + 1], fill=0)
                base, vx = y + SETUP_ROW_H / 2 + cap(valuef) / 2, tx + SETUP_PAD_X + labelw + 56
                d.text((tx + SETUP_PAD_X, base), label, font=labelf, fill=0, anchor="ls")
                if value:
                    d.text((vx, base), value, font=valuef, fill=0, anchor="ls")
                else:
                    _pw_place("SETUP_LOCKED", vx - PW_FACES["card"][4], base)
                y += SETUP_ROW_H
        y += SETUP_STEP_GAP
    return im

# The four boot/loading screens compose the Audubon-manner bough from
# boot_art.py at native size — the cut step already resampled the sheets to
# screen scale, and the perch patch only lands on its twig pixel-for-pixel if
# nothing here rescales. plate_layout.json carries where the flying and the
# perched wren sit, in plate_base.png pixel space.
BASE  = Image.open(os.path.join(ART, "plate_base.png")).convert("RGBA")
FLY   = Image.open(os.path.join(ART, "plate_fly.png")).convert("RGBA")
PERCH = Image.open(os.path.join(ART, "plate_perch.png")).convert("RGBA")
with open(os.path.join(ART, "plate_layout.json")) as _f:
    LAYOUT = json.load(_f)
# The second wren (the pair) joins on the download screen, if the cut made one.
SECOND = (Image.open(os.path.join(ART, "plate_second.png")).convert("RGBA")
          if LAYOUT.get("second_at") else None)

# Layout (portrait 1404x1872): the plate's own. The art is full-bleed from
# the top of the panel to the caption gap above the wordmark, exactly the
# art box a single-species plate gets (compose.render_single with no legend
# lines and the title where the wordmark sits); the limb is cut flush at the
# sheet's edges like a plate's stems. Art + wordmark are identical on every
# screen, so only the bird boxes and the pill ever repaint.
BASE_XY  = (0, 0)
FLY_XY   = (BASE_XY[0] + LAYOUT["fly_at"][0],   BASE_XY[1] + LAYOUT["fly_at"][1])
PERCH_XY = (BASE_XY[0] + LAYOUT["perch_at"][0], BASE_XY[1] + LAYOUT["perch_at"][1])
SECOND_XY = ((BASE_XY[0] + LAYOUT["second_at"][0], BASE_XY[1] + LAYOUT["second_at"][1])
             if SECOND else None)

# The wordmark is the plate title, verbatim: the script at the plates' auto-fit
# title size (theme.SCRIPT_TITLE_SIZE), drawn by the server's own draw_script so
# any future plate-title change re-bakes into the boot face. The baseline keeps
# the descenders (the script f's) well clear of the pill.
WORDMARK_BASELINE = 1534
# The setup card (W-742) sits over the limb, clear of the wordmark below it
# (its capitals start at 1437). The halo is the paper ring around it.
SETUP_CARD_CY = 918
SETUP_CARD_HALO = 10
SETUP_PAD_Y = 72                          # card's top edge to the first capitals, last table to its bottom edge
SETUP_TEXT_X = 152                        # card's left edge to the steps and tables
SETUP_LEAD = 58                           # a step's line to the next
SETUP_TABLE_GAP = 32                      # a step's last baseline to its table
SETUP_STEP_GAP = 62                       # a step's end to the next one's capitals
SETUP_ROW_H, SETUP_PAD_X = 80, 32         # a table's row, and its inner margin
# Splash footer: a hedera between the wordmark and the version line (the same
# ornament the plates' date line uses), then the version in the plates'
# engraved capitals (IM Fell Double Pica SC, theme.SUBTITLE_SIZE).
HEDERA_BASELINE  = 1632
VERSION_BASELINE = 1718

def draw_wordmark(im):
    if not typography.has_script_font():
        sys.exit("the bundled script font is missing; the wordmark must be the plates' script")
    size = typography.fit_script_title("Featherframe", theme.CONTENT_W)
    typography.draw_script(im, W / 2, WORDMARK_BASELINE, "Featherframe", size, 0,
                           stroke=theme.TITLE_STROKE)

def draw_version(im):
    """The hedera over the version line; the line itself is the firmware's."""
    d = ImageDraw.Draw(im)
    d.text((W / 2, HEDERA_BASELINE), theme.DATE_ORNAMENT,
           font=font(36, italic=True, weight=500), fill=0, anchor="ms")

def _engraved_font():
    f = typography.engraved(theme.SUBTITLE_SIZE)
    if f is None:
        sys.exit("the engraved capitals are missing; the version line must be the plates' face")
    return f

def version_glyphs():
    """The version line's characters, each set as draw_engraved sets it on the
    baseline and cut as a native tile the firmware lays into the splash body
    (darkest wins, so neighbours may overlap). Returns the band's portrait
    rows (y0, height: both even, so a row is whole bytes), the tracking and
    each glyph's (ch, dx, advance, tile) — dx and advance in portrait px,
    the advance ×16, the tile w×bh portrait as native nibbles (bytes)."""
    fnt = _engraved_font()
    size = theme.SUBTITLE_SIZE
    ox = 200                                     # a pen origin on a scratch canvas
    cuts = []
    for ch in VERSION_CHARS:
        im = Image.new("L", (W, H), 255)
        ImageDraw.Draw(im).text((ox, VERSION_BASELINE), ch, font=fnt, fill=0, anchor="ls")
        cuts.append((ch, im))
    a = np.stack([np.asarray(im) for _, im in cuts]).min(axis=0)
    rows = np.where((a < 250).any(axis=1))[0]
    y0 = (int(rows.min()) - 2) & ~1
    y1 = (int(rows.max()) + 4) & ~1
    glyphs = []
    for ch, im in cuts:
        cols = np.where((np.asarray(im)[y0:y1] < 250).any(axis=0))[0]
        adv = round(fnt.getlength(ch) * 16)
        if not len(cols):
            glyphs.append((ch, 0, adv, b""))
            continue
        x0, x1 = int(cols.min()) - 1, int(cols.max()) + 2
        tile = _pack_nibbles(_to_native_nibbles(im.crop((x0, y0, x1, y1))))
        glyphs.append((ch, x0 - ox, adv, tile))
    return y0, y1 - y0, round(size * theme.SUBTITLE_TRACKING * 16), glyphs

def version_line(fw):
    """What the firmware sets for FF_FW_VERSION (the same rule as
    splashVersion() in main.cpp), for the contact sheet and the check."""
    if "+" in fw:
        return "dev " + fw.split("+")[0]
    if fw and all(c.isdigit() or c == "." for c in fw):
        return "v " + fw
    return "dev"

def stamp_version(native, text):
    """stampVersion() in main.cpp, step for step: lay `text` into a splash's
    native nibbles (uint8 [NATIVE_H, NATIVE_W], 0 = black), darkest wins."""
    y0, bh, track16, glyphs = version_glyphs()
    by = {g[0]: g for g in glyphs}
    chars = [by[c] for c in text if c in by]
    total16 = sum(g[2] for g in chars) + track16 * max(0, len(chars) - 1)
    pen16 = (W // 2) * 16 - total16 // 2
    out = native.copy()
    for _ch, dx, adv, tile in chars:
        px = (pen16 + 8) // 16 + dx
        if tile:
            w = len(tile) * 2 // bh
            t = np.frombuffer(tile, dtype=np.uint8).reshape(w, bh // 2)
            nib = np.empty((w, bh), dtype=np.uint8)
            nib[:, 0::2], nib[:, 1::2] = t >> 4, t & 15
            r0 = W - px - w                      # portrait columns -> native rows
            out[r0:r0 + w, y0:y0 + bh] = np.minimum(out[r0:r0 + w, y0:y0 + bh], nib)
        pen16 += adv + track16
    return out

PILL_TEXT = {
    "wifi":     "Connecting to Wi-Fi",
    "birdnet":  "Connecting to server",
    "download": "Downloading image",
}

# One pill everywhere (25 Sep 2026): the server's footnote pill, on the
# footer line between the corner marks. A plate is drawn on the sheet and then
# shrunk into the frame's mat; these screens are full-bleed, so they carry the
# pill where that line lands under a reference mat (REF_INSET). The firmware
# moves a toast by the frame's own mat (FF_REF_INSET, FF_FOOT_CY). The loading
# mark sits in a slot at the left, the text after it, in Inter. Drawn pure
# black/white so the window refreshes flash-less with DU.
REF_INSET = 4.0
REF_SCALE = 1 - 2 * REF_INSET / 100
PILL_CY = (H - round(H * REF_SCALE)) // 2 + system.NOTE_CY * REF_SCALE
# The footnote, as that mat shrinks it: the offline mark is this size, in the
# plate number's place.
NOTE_H = round(system.NOTE_H * REF_SCALE)
NOTE_Y = round(PILL_CY - NOTE_H / 2)
# The frame's own pills are read across a room, so their type is 34 px, the
# toasts' size before the pills were one (at 22 px the 10.3" glass made them
# too small, Wells 27 Sep 2026): the footnote pill scaled up to it. The footer
# line is ~36 px over the mat's edge, so the pill stands on the footnote's
# bottom edge rather than centring on the line and running under the mat.
PILL_TEXT_SIZE = 34
_GROW = PILL_TEXT_SIZE / system.NOTE_TEXT
PILL_H = round(system.NOTE_H * _GROW)
PILL_PAD = round(system.NOTE_PAD * _GROW)
PILL_GAP = round(PILL_PAD * 0.6)
PILL_Y = NOTE_Y + NOTE_H - PILL_H
ICON_S = round(PILL_H * system.ICON_OF_PILL)   # an icon's half-size in the pill
# A whole screen's own pill stands higher: on the color kit the mat reaches
# PILL_Y's bottom edge (Wells, 8 Dec 2026). A toast over a picture, and the gray
# boot pills it shares a window with, stay on the footer line.
SCREEN_PILL_Y = PILL_Y - 42
icon = system.draw_icon                  # the server's icons, so both sides match

def band(y0, y1):
    """An upright row band widened to whole 8 px: under the gray panel's turn
    its rows are native columns, and a window must start on a whole byte."""
    return y0 & ~7, (y1 + 7) & ~7

def draw_pill(im, text, mark=True, y=PILL_Y):
    # Returns the loading mark's portrait center so the bake can emit its
    # native panel coords for the firmware to animate (see FfLoader).
    # `mark` False: the text alone, on a screen that waits for a person.
    d = ImageDraw.Draw(im)
    fnt = sans(PILL_TEXT_SIZE)
    tw = d.textlength(text, font=fnt)
    slot = LOADER_SLOT_W + PILL_GAP if mark else 0
    pillw = int(PILL_PAD + slot + tw + PILL_PAD + 4)
    px = int(W / 2 - pillw / 2)
    cy = y + PILL_H / 2
    d.rounded_rectangle([px, y, px + pillw, y + PILL_H], radius=PILL_H / 2, fill=0)
    lcx = px + PILL_PAD + LOADER_SLOT_W / 2
    if mark:
        draw_loader_mark(d, lcx, cy)
    # Optically center the text on its cap height (metric centering sits low —
    # Inter's tall ascent/descent box isn't where the ink is).
    capbox = fnt.getbbox("H")
    baseline = cy + (capbox[3] - capbox[1]) / 2
    d.text((px + PILL_PAD + slot, baseline), text, font=fnt, fill=255, anchor="ls")
    return (lcx, cy)

LOADER_AT = {}      # screen name -> loading mark's portrait center (cx, cy)

def _compose(name, bare=None):
    arts = []
    if name == "wifi":
        arts = [(FLY, FLY_XY)]                     # the wren arrives on the wing
    elif name == "birdnet":
        arts = [(PERCH, PERCH_XY)]                 # and settles on the bough
    elif name == "download":
        arts = [(PERCH, PERCH_XY)]                 # its mate joins it
        if SECOND:
            arts.append((SECOND, SECOND_XY))
    if bare is not None:                           # the type alone, on that gray: see on_color_art
        c, arts = Image.new("L", (W, H), bare), []
    else:
        c = Image.new("RGBA", (W, H), (255, 255, 255, 255))
        c.alpha_composite(BASE, BASE_XY)
    for art, xy in arts:
        c.alpha_composite(art, xy)
    im = c.convert("L")
    for art, (x0, y0) in arts:
        # The bird boxes go binary so their windows refresh with DU (no
        # flash) both coming and going. The engraved wren is tonal (wash over
        # line), so a hard threshold would blob it; ordered dither instead —
        # the gamma curve first, so the stipple density matches the gray it
        # replaces. A perch box takes its bit of twig with it, and that twig
        # re-dithers identically on every screen the box appears on.
        x1, y1 = x0 + art.width, y0 + art.height
        box = to_1bit(apply_curve(im.crop((x0, y0, x1, y1))), phase=(x0, y0))
        im.paste(box, (x0, y0))
    draw_wordmark(im)
    if name == "splash":
        draw_version(im)
    else:
        LOADER_AT[name] = draw_pill(im, PILL_TEXT[name])
    # Keep the art in 16-level gray (packed() applies the panel gamma + quantize):
    # smooth grayscale reads far better than a hard threshold. The bird box above
    # and the pills are the exception — binary on purpose, so their windows take
    # the non-flashing DU waveform. House + wordmark are identical across screens,
    # so only the bird/wren/pill boxes ever repaint.
    return im

# A frame in its box (W-1262): the bench puts this on the glass last, and
# e-paper keeps it there until the owner plugs the frame in.
WELCOME_TEXT = "Welcome! Plug in to begin setup"

def screen_welcome(bare=None):
    """The pair on their bough. A whole gray refresh, so the birds keep their
    tones (no DU window here, unlike _compose's)."""
    if bare is None:
        c = Image.new("RGBA", (W, H), (255, 255, 255, 255))
        for art, xy in ((BASE, BASE_XY), (PERCH, PERCH_XY), (SECOND, SECOND_XY)):
            c.alpha_composite(art, xy)
        im = c.convert("L")
    else:
        im = Image.new("L", (W, H), bare)
    draw_wordmark(im)
    draw_pill(im, WELCOME_TEXT, mark=False, y=SCREEN_PILL_Y)
    return im

SCREENS = [
    ("SPLASH",        _compose("splash")),
    ("BOOT_WIFI",     _compose("wifi")),        # wren flies in
    ("BOOT_BIRDNET",  _compose("birdnet")),     # wren perched
    ("BOOT_DOWNLOAD", _compose("download")),    # the pair: second wren joins
    ("SETUP",         screen_setup()),
    ("SETUP_LOCKED",  screen_setup(locked=True)),   # a kit with a password on its label
    ("WELCOME",       screen_welcome()),            # a frame in its box
]

def packbits(data: bytes) -> bytes:
    out = bytearray(); i = 0; n = len(data)
    while i < n:
        run = 1
        while i + run < n and data[i + run] == data[i] and run < 128:
            run += 1
        if run >= 2:
            out.append(257 - run); out.append(data[i]); i += run
        else:
            j = i; lit = bytearray()
            while j < n and len(lit) < 128:
                r = 1
                while j + r < n and data[j + r] == data[j] and r < 3:
                    r += 1
                if r >= 2:
                    break
                lit.append(data[j]); j += 1
            out.append(len(lit) - 1); out.extend(lit); i = j
    return bytes(out)

# Native panel orientation (the panel canvas is fixed landscape and can't rotate
# itself, so we rotate into native like the server pipeline does: np.rot90 CCW by
# panel_rotation/90). 4bpp: 2 px/byte, high nibble = left, 0=black 15=white.
NATIVE_W, NATIVE_H = H, W                 # 1872 x 1404
GRAY_BYTES = NATIVE_W * NATIVE_H // 2     # 1,314,144
PANEL_ROTATION = 90

def _to_native_nibbles(im: Image.Image) -> np.ndarray:
    a = np.asarray(apply_curve(im), dtype=np.uint8)
    idx = (a.astype(np.uint16) * 15 // 255).astype(np.uint8)  # 16 levels, 0..15
    return np.rot90(idx, k=(PANEL_ROTATION // 90) % 4)

def _pack_nibbles(native: np.ndarray) -> bytes:
    hi = native[:, 0::2].astype(np.uint8) << 4
    lo = native[:, 1::2].astype(np.uint8)
    return (hi | lo).tobytes()

def packed(im: Image.Image) -> bytes:
    body = _pack_nibbles(_to_native_nibbles(im))
    assert len(body) == GRAY_BYTES, len(body)
    return packbits(body)

# Loader animation tiles. For each screen with a loading mark, cut a fixed-size
# window around the mark out of the baked screen and re-draw it once per frame
# (the sweep position changes, everything else in the tile — the black pill —
# stays). The firmware pushes one tile per step as a windowed DU update. Tile
# coords go through the SAME rot90 as packed() and the SAME X-mirror the
# firmware's showScreen() uses (mx = FF_NATIVE_W - nx - nw); portrait-8-aligned
# corners stay 8-aligned through both (all dims are multiples of 8).
TILE_W, TILE_H = 112, 40      # portrait px, multiples of 8

def loader_tiles(im: Image.Image, cx, cy):
    px0 = (int(cx) - TILE_W // 2) & ~7
    py0 = (int(cy) - TILE_H // 2) & ~7
    tiles = []
    for k in range(LOADER_FRAMES):
        t = im.crop((px0, py0, px0 + TILE_W, py0 + TILE_H)).copy()
        d = ImageDraw.Draw(t)
        mx, my = cx - px0, cy - py0
        d.rectangle([mx - LOADER_SLOT_W / 2 - 2, my - LOADER_R - 2,
                     mx + LOADER_SLOT_W / 2 + 2, my + LOADER_R + 2], fill=0)
        draw_loader_mark(d, mx, my, frame=k)
        tiles.append(_pack_nibbles(_to_native_nibbles(t)))
    # Portrait -> native -> mirrored native, as in showScreen().
    mask = np.zeros((H, W), dtype=np.uint8)
    mask[py0:py0 + TILE_H, px0:px0 + TILE_W] = 1
    nat = np.rot90(mask, k=(PANEL_ROTATION // 90) % 4)
    rows, cols = np.any(nat, axis=1), np.any(nat, axis=0)
    ny0 = int(np.argmax(rows)); nx0 = int(np.argmax(cols))
    nw, nh = TILE_H, TILE_W                      # portrait w/h swap under rot90
    mx0 = NATIVE_W - nx0 - nw                    # firmware mirrors X
    return (mx0, ny0), tiles

# -- error states ------------------------------------------------------------
# When a connect/fetch attempt dead-ends, the firmware swaps the pill band in
# place (windowed DU): true errors get an OUTLINED pill with a slashed icon —
# unmistakably not the loading state — while "waiting for the first bird"
# (HTTP 503: server up, no detection yet) keeps the normal solid pill with the
# mark parked. A "Trying again …" line sits in its own band beneath, swapped
# separately so the three backoff stages don't multiply the pill tiles. Over a
# painted plate the firmware shows only a small slashed glyph in the margin
# corner (see FF_CORNER_*). All tiles are pure black/white on white => DU.
ERR_TEXTS = [("Can't reach Wi-Fi", "wifi"), ("Can't reach server", "server")]
WAIT_TEXT = "Waiting for the first image"
# The server serves one frame; another waits for its owner to switch to it.
PENDING_TEXT = "Add this frame on the Featherframe webapp"
RETRY_TEXTS = ["Trying again in 1 minute", "Trying again in 5 minutes",
               "Trying again in 15 minutes", "Trying again shortly"]
ERR_ICON_SLOT = round(PILL_H * 0.68)
RETRY_SIZE = 28
# The physical mat covers ~4% per edge (both kits' Panel.mat_inset_pct): the
# plate pipeline scales its whole render to clear it, but boot screens push
# full-bleed — so art may bleed under the mat, type must stay inside
# (usable bottom ≈ 1797, right ≈ 1348).
RETRY_BASELINE = PILL_Y - 18          # over the pill: the pill is on the footer line
# Where to read more, over the retry line, on the two "Can't reach" screens
# (W-614): a short URL the marketing site redirects to Troubleshooting.
HELP_TEXT = "Help: featherframe.app/help/wifi"
HELP_BASELINE = RETRY_BASELINE - 44

# The offline mark: the black pill as a circle, in the plate number's place
# on the footer line, over a white box as wide as the widest plate number.
CORNER_R = (W - round(W * REF_SCALE)) // 2 + (W - theme.CORNER_INSET) * REF_SCALE
CORNER_PILL_W = round(NOTE_H * 1.25)
CORNER_BOX = (round(CORNER_R - typography.plate_mark_max_width() * REF_SCALE - 10),
              round(CORNER_R + 6))

def _draw_corner(d, kind):
    d.rectangle([CORNER_BOX[0], NOTE_Y - 6, CORNER_BOX[1], NOTE_Y + NOTE_H + 6], fill=255)
    d.rounded_rectangle([CORNER_R - CORNER_PILL_W, NOTE_Y, CORNER_R, NOTE_Y + NOTE_H],
                        radius=NOTE_H / 2, fill=0)
    icon(d._image, kind, CORNER_R - CORNER_PILL_W / 2, NOTE_Y + NOTE_H / 2,
         round(NOTE_H * system.ICON_OF_PILL), 255)

def _corner_assets(window):
    corners = [_canvas(lambda d: _draw_corner(d, "wifi")), _canvas(lambda d: _draw_corner(d, "cloud"))]
    return corners, window(corners, *band(NOTE_Y - 6, NOTE_Y + NOTE_H + 6), span=CORNER_BOX)

def _draw_error_pill(d, text, kind, y=PILL_Y):
    fnt = sans(PILL_TEXT_SIZE)
    tw = d.textlength(text, font=fnt)
    pillw = int(PILL_PAD + ERR_ICON_SLOT + PILL_GAP + tw + PILL_PAD + 4)
    px = int(W / 2 - pillw / 2)
    cy = y + PILL_H / 2
    d.rounded_rectangle([px, y, px + pillw, y + PILL_H],
                        radius=PILL_H / 2, fill=0)
    icon(d._image, "wifi" if kind == "wifi" else "cloud", px + PILL_PAD + ERR_ICON_SLOT / 2, cy, ICON_S, 255)
    capbox = fnt.getbbox("H")
    d.text((px + PILL_PAD + ERR_ICON_SLOT + PILL_GAP, cy + (capbox[3] - capbox[1]) / 2),
           text, font=fnt, fill=255, anchor="ls")

def _draw_wait_pill(d, text=None, y=PILL_Y):
    text = text or WAIT_TEXT
    fnt = sans(PILL_TEXT_SIZE)
    tw = d.textlength(text, font=fnt)
    pillw = int(PILL_PAD + LOADER_SLOT_W + PILL_GAP + tw + PILL_PAD + 4)
    px = int(W / 2 - pillw / 2)
    cy = y + PILL_H / 2
    d.rounded_rectangle([px, y, px + pillw, y + PILL_H], radius=PILL_H / 2, fill=0)
    draw_loader_mark(d, px + PILL_PAD + LOADER_SLOT_W / 2, cy, frame=-1)   # parked
    capbox = fnt.getbbox("H")
    d.text((px + PILL_PAD + LOADER_SLOT_W + PILL_GAP, cy + (capbox[3] - capbox[1]) / 2),
           text, font=fnt, fill=255, anchor="ls")

def _canvas(fn):
    im = Image.new("L", (W, H), 255)
    fn(ImageDraw.Draw(im))
    return im

def _ink_cols(im, ry0, ry1):
    a = np.asarray(im)[ry0:ry1, :]
    cols = np.where((a < 250).any(axis=0))[0]
    return (int(cols.min()), int(cols.max())) if len(cols) else (W // 2, W // 2)

def _aligned_region(canvases, ry0, ry1, pad=8, span=None):
    """The window over the canvases' ink in these rows, or over `span`
    (x0, x1) for a tile whose white is part of it."""
    x0, x1 = span if span else (min(_ink_cols(c, ry0, ry1)[0] for c in canvases),
                                max(_ink_cols(c, ry0, ry1)[1] for c in canvases))
    x0, x1 = x0 - pad, x1 + pad
    x0 &= ~7; x1 = (x1 + 8) & ~7
    return x0, ry0, x1 - x0, ry1 - ry0

def _region_tiles(region, canvases):
    x0, y0, rw, rh = region
    tiles = [_pack_nibbles(_to_native_nibbles(c.crop((x0, y0, x0 + rw, y0 + rh))))
             for c in canvases]
    mask = np.zeros((H, W), dtype=np.uint8)
    mask[y0:y0 + rh, x0:x0 + rw] = 1
    nat = np.rot90(mask, k=(PANEL_ROTATION // 90) % 4)
    ny0 = int(np.argmax(np.any(nat, axis=1)))
    nx0 = int(np.argmax(np.any(nat, axis=0)))
    nw, nh = rh, rw                                # portrait w/h swap under rot90
    return (NATIVE_W - nx0 - nw, ny0, nw, nh), tiles

def error_assets():
    # The pill band must also ERASE whichever normal pill it replaces, so its
    # union includes the three boot screens' own pill rows.
    boot = [im for name, im in SCREENS
            if name in ("BOOT_WIFI", "BOOT_BIRDNET", "BOOT_DOWNLOAD")]
    pills = [_canvas(lambda d, t=t, k=k: _draw_error_pill(d, t, k)) for t, k in ERR_TEXTS]
    pills.append(_canvas(_draw_wait_pill))
    pills.append(_canvas(lambda d: _draw_wait_pill(d, PENDING_TEXT)))
    band_ = _aligned_region(boot + pills, *band(PILL_Y - 4, PILL_Y + PILL_H + 4))
    err_geo, err_tiles = _region_tiles(band_, pills)

    retries = [_canvas(lambda d, t=t: d.text((W / 2, RETRY_BASELINE), t,
                                             font=sans(RETRY_SIZE), fill=0, anchor="ms"))
               for t in RETRY_TEXTS]
    rband = _aligned_region(retries, *band(RETRY_BASELINE - RETRY_SIZE, RETRY_BASELINE + RETRY_SIZE // 3))
    retry_geo, retry_tiles = _region_tiles(rband, retries + [Image.new("L", (W, H), 255)])

    corners, cband = _corner_assets(_aligned_region)
    corner_geo, corner_tiles = _region_tiles(cband, corners + [Image.new("L", (W, H), 255)])

    helps = [_canvas(lambda d: d.text((W / 2, HELP_BASELINE), HELP_TEXT, font=sans(RETRY_SIZE), fill=0, anchor="ms"))]
    hband = _aligned_region(helps, *band(HELP_BASELINE - 22, HELP_BASELINE + 6))
    help_geo, help_tiles = _region_tiles(hband, helps + [Image.new("L", (W, H), 255)])
    return ((err_geo, err_tiles), (retry_geo, retry_tiles), (corner_geo, corner_tiles), (help_geo, help_tiles))

# -- button toasts ------------------------------------------------------------
# The button-press pills (check now / collage / status) used to be drawn by the
# firmware in a stock GFX font — rough, and refreshed through the 1-bit path.
# They are now baked exactly like the boot pills (Inter, same geometry) at the
# toast position over the plate's bottom margin, pushed as windowed DU tiles:
# in-progress toasts carry the loading mark (the firmware sweeps it), success
# carries a check, failures a slashed icon. Every pill is black (one style).
TOAST_Y = PILL_Y          # the boot pills' own line
LOW_BATTERY_TEXT = "Low battery"
TOASTS = [
    ("CHECKING",       "Loading image",         "progress"),
    ("COLLAGE",        "Loading collage",       "progress"),
    ("STATUS",         "Loading status page",   "progress"),
    ("UP_TO_DATE",     "Already up-to-date", "done"),
    ("NO_COLLAGE",     "No collage yet", "plain"),
    ("CHECK_FAILED",   "Check failed",   "fail"),
    ("COLLAGE_FAILED", "Collage failed", "fail"),
    ("STATUS_FAILED",  "Status failed",  "fail"),
    ("PORTAL",         "Join Featherframe-Setup", "wifi"),
    # Not a button toast: painted once when the cell crosses the low-battery
    # threshold, and left on the glass through the hold (W-736).
    ("LOW_BATTERY",    LOW_BATTERY_TEXT, "battery"),
    # PORTAL on a kit with a password, which the firmware sets after the name.
    ("PORTAL_LOCKED",  "Join Featherframe-Setup", "wifi-password"),
]

def _draw_toast(d, text, style, y=TOAST_Y):
    fnt = sans(PILL_TEXT_SIZE)
    tw = d.textlength(text, font=fnt)
    cy = y + PILL_H / 2
    capbox = fnt.getbbox("H")
    baseline = cy + (capbox[3] - capbox[1]) / 2
    if style == "fail":
        pillw = int(PILL_PAD + ERR_ICON_SLOT + PILL_GAP + tw + PILL_PAD + 4)
        px = int(W / 2 - pillw / 2)
        d.rounded_rectangle([px, y, px + pillw, y + PILL_H],
                            radius=PILL_H / 2, fill=0)
        icon(d._image, "cloud", px + PILL_PAD + ERR_ICON_SLOT / 2, cy, ICON_S, 255)
        d.text((px + PILL_PAD + ERR_ICON_SLOT + PILL_GAP, baseline), text, font=fnt, fill=255, anchor="ls")
        return None
    if style == "battery":
        # A standing state, not an action: a nearly empty cell where a
        # failure's slashed cloud sits.
        pillw = int(PILL_PAD + ERR_ICON_SLOT + PILL_GAP + tw + PILL_PAD + 4)
        px = int(W / 2 - pillw / 2)
        d.rounded_rectangle([px, y, px + pillw, y + PILL_H],
                            radius=PILL_H / 2, fill=0)
        icon(d._image, "battery", px + PILL_PAD + ERR_ICON_SLOT / 2, cy, ICON_S, 255)
        d.text((px + PILL_PAD + ERR_ICON_SLOT + PILL_GAP, baseline), text, font=fnt, fill=255, anchor="ls")
        return None
    if style in ("wifi", "wifi-password"):
        # The setup-portal announcement over a plate: the setup card's hotspot
        # chip, inverted.
        slot = round(PILL_H * 0.58)
        room = PILL_GAP + PW_ROOM if style == "wifi-password" else 0
        pillw = int(PILL_PAD + slot + PILL_GAP + tw + room + PILL_PAD + 4)
        px = int(W / 2 - pillw / 2)
        d.rounded_rectangle([px, y, px + pillw, y + PILL_H],
                            radius=PILL_H / 2, fill=0)
        wifi_glyph(d, px + PILL_PAD + slot / 2, cy + PILL_H * 0.1, PILL_H * 0.23, fill=255)
        d.text((px + PILL_PAD + slot + PILL_GAP, baseline), text, font=fnt,
               fill=255, anchor="ls")
        if room:
            _pw_place("toast", px + PILL_PAD + slot + PILL_GAP + tw + PILL_GAP, baseline)
        return None
    if style == "plain":
        pillw = int(PILL_PAD + tw + PILL_PAD + 8)
        px = int(W / 2 - pillw / 2)
        d.rounded_rectangle([px, y, px + pillw, y + PILL_H],
                            radius=PILL_H / 2, fill=0)
        d.text((px + PILL_PAD + 4, baseline), text, font=fnt, fill=255, anchor="ls")
        return None
    pillw = int(PILL_PAD + LOADER_SLOT_W + PILL_GAP + tw + PILL_PAD + 4)
    px = int(W / 2 - pillw / 2)
    d.rounded_rectangle([px, y, px + pillw, y + PILL_H],
                        radius=PILL_H / 2, fill=0)
    if style == "done":
        check(d, px + PILL_PAD + LOADER_SLOT_W / 2, cy, PILL_H * 0.32, width=max(3, round(PILL_H * 0.07)))
    else:
        draw_loader_mark(d, px + PILL_PAD + LOADER_SLOT_W / 2, cy)
    d.text((px + PILL_PAD + LOADER_SLOT_W + PILL_GAP, baseline), text,
           font=fnt, fill=255, anchor="ls")
    return (px + PILL_PAD + LOADER_SLOT_W / 2, cy) if style == "progress" else None

def toast_assets():
    canvases, centers = [], []
    for _, text, style in TOASTS:
        im = Image.new("L", (W, H), 255)
        centers.append(_draw_toast(ImageDraw.Draw(im), text, style))
        canvases.append(im)
    geo, tiles = _region_tiles(_aligned_region(canvases, *band(PILL_Y - 4, PILL_Y + PILL_H + 4)),
                               canvases + [Image.new("L", (W, H), 255)])
    loaders = [loader_tiles(c, *ctr) if ctr else None
               for c, ctr in zip(canvases, centers)]
    return geo, tiles, loaders

def _mat_macros(up_w, up_h, foot_cy, foot_rx, native):
    """Where the footer line is and how an upright shift lands in native
    coords, so the firmware can move a toast by the frame's own mat. `native`
    maps an upright window (x, y, w, h) to its native one."""
    cx, cy = up_w // 2 & ~7, up_h // 2 & ~7
    base, sx, sy = native((cx, cy, 8, 8)), native((cx + 8, cy, 8, 8)), native((cx, cy + 8, 8, 8))
    unit = lambda a, b: (b - a) // 8
    return ["// The footer line toasts sit on, and the mat that moves it (X-FF-Mat).",
            "// A toast is baked where the line lands under FF_REF_INSET; the firmware",
            "// shifts the window by where it lands under the frame's own mat.",
            f"#define FF_REF_INSET      {REF_INSET:.1f}f",
            f"#define FF_UP_W           {up_w}   // upright panel px, as the mat is applied",
            f"#define FF_UP_H           {up_h}",
            f"#define FF_FOOT_CY        {foot_cy:.2f}f   // footer line centre, no mat",
            f"#define FF_FOOT_RX        {foot_rx:.2f}f   // the plate number's right edge, no mat",
            "// An upright step of +1 x / +1 y, in native x and y.",
            f"#define FF_UPX_NX         {unit(base[0], sx[0])}",
            f"#define FF_UPX_NY         {unit(base[1], sx[1])}",
            f"#define FF_UPY_NX         {unit(base[0], sy[0])}",
            f"#define FF_UPY_NY         {unit(base[1], sy[1])}", ""]

def _password_lines(names, native, toast, faces):
    """The setup password's letters and where they go. `native` gives a
    place's first cell in the body's own coords (no mirror); `toast` is the
    same inside the pill's tile. `faces`: PW_FACES name -> (packed, step) per
    letter."""
    L = ["// The setup password (W-1261), set by the firmware into the room the bake",
         "// leaves: a cell a letter, in ff_pw_chars' order, native 4bpp, each laid",
         "// over the empty end of the one before. step: upright px to the next.",
         f"#define FF_PW_LEN         {PW_LEN}",
         "// The first letter's cell inside FF_TOAST_PORTAL_LOCKED's tile.",
         f"#define FF_PW_TOAST_X     {toast[0]}",
         f"#define FF_PW_TOAST_Y     {toast[1]}",
         f'static const char ff_pw_chars[] = "{PW_CHARS}";']
    for face, cells in faces.items():
        nw, nh = native("toast" if face == "pill" else "SETUP_LOCKED")[2:]
        assert all(len(g) == nw // 2 * nh for g, _ in cells)
        L += [f"static const uint8_t ff_pw_{face}_step[] = {{ {', '.join(str(step) for _, step in cells)} }};",
              f"static const uint8_t ff_pw_{face}_cells[] = {{"]
        L += ["  " + ",".join(map(str, g)) + "," for g, _ in cells]
        L += ["};"]
        faces[face] = (nw, nh)
    L += ["struct FfPwFace { uint8_t w, h; const uint8_t* step; const uint8_t* cells; };   // w, h: a cell, native",
          "// White on black in the pill, black on white on the setup card."]
    L += [f"static const FfPwFace ff_pw_{face} = {{ {nw}, {nh}, ff_pw_{face}_step, ff_pw_{face}_cells }};"
          for face, (nw, nh) in faces.items()]
    L += ["// The first letter's cell on each screen; x < 0: no password on it.",
          "static const int16_t ff_pw_at[FF_SCR_COUNT][2] = {"]
    for name in names:
        x, y = native(name)[:2] if name in PW_AT else (-1, -1)
        assert x < 0 or x % 2 == 0
        L.append(f"  {{ {x}, {y} }},")
    return L + ["};",
         "// Into a buffer of `rows` rows; stops short of writing outside it.",
         "static inline void ff_stamp_password(const FfPwFace& f, uint8_t* buf, int stride, int rows, int x, int y,",
         "                                     const char* pw) {",
         "  for (int i = 0; i < FF_PW_LEN && pw[i]; i++) {",
         "    int c = 0;",
         "    while (ff_pw_chars[c] && ff_pw_chars[c] != pw[i]) c++;",
         "    if (!ff_pw_chars[c]) continue;",
         "    if (x < 0 || y < 0 || x + f.w > stride * 2 || y + f.h > rows) return;",
         "    const uint8_t* cell = f.cells + c * (f.w / 2 * f.h);",
         "    for (int r = 0; r < f.h; r++)",
         "      for (int b = 0; b < f.w / 2; b++)",
         "        buf[(y + r) * stride + x / 2 + b] = cell[r * (f.w / 2) + b];",
         "    x += f.step[c] * FF_UPX_NX;",
         "    y += f.step[c] * FF_UPX_NY;",
         "  }",
         "}", ""]

def _gray_password_lines():
    # Upright (x, y) is native (y, W - x - w): stampVersion's turn.
    def native(name):
        x, y = PW_AT[name]
        w, h = PW_FACES[_pw_face(name)][1:3]
        return y, W - x - w, h, w
    canvases = [_canvas(lambda d, t=t, s=s: _draw_toast(d, t, s)) for _, t, s in TOASTS]
    x0, y0, rw, _rh = _aligned_region(canvases, *band(PILL_Y - 4, PILL_Y + PILL_H + 4))
    x, y = PW_AT["toast"]
    return _password_lines([n for n, _ in SCREENS], native, (y - y0, rw - (x - x0) - PW_FACES["pill"][1]),
                           {face: [(_pack_nibbles(_to_native_nibbles(im)), step) for im, step in _pw_cells(face)]
                            for face in PW_FACES})

def write_header():
    screens = {name: im for name, im in SCREENS}
    (err_geo, err_tiles), (retry_geo, retry_tiles), (corner_geo, corner_tiles), (help_geo, help_tiles) = error_assets()
    toast_geo, toast_tiles, toast_loaders = toast_assets()
    max_tile = max(len(t) for t in
                   err_tiles + retry_tiles + corner_tiles + toast_tiles + help_tiles)
    loaders = {name: loader_tiles(screens[name], cx, cy)
               for name, (cx, cy) in
               (("BOOT_WIFI", LOADER_AT["wifi"]),
                ("BOOT_BIRDNET", LOADER_AT["birdnet"]),
                ("BOOT_DOWNLOAD", LOADER_AT["download"]))}
    L = ["// GENERATED by firmware/tools/screens/bake_screens.py — do not edit by hand.",
         "// Boot + first-time-setup panel screens, baked as 16-level gray in the",
         "// panel's native 1872x1404 orientation (4bpp), pushed via the same gray",
         "// path as the bird plates — the panel's 1-bit path can't render the full",
         "// width, so these use gray. PackBits-compressed; ff_unpack expands one.",
         "#pragma once", "#include <stdint.h>", "",
         f"#define FF_NATIVE_W       {NATIVE_W}", f"#define FF_NATIVE_H       {NATIVE_H}",
         f"#define FF_SCREEN_BYTES   {GRAY_BYTES}   // decoded 4bpp body, per screen", "",
         "// Loading-mark animation: per-screen window tiles in native mirrored",
         "// panel coords (see loader_tiles). The firmware sweeps the frames as",
         "// fast DU partials while it connects/downloads — the tiles are pure",
         "// black/white so the sweep never flashes. Frame 0 == the baked screen.",
         f"#define FF_LOADER_FRAMES  {LOADER_FRAMES}",
         f"#define FF_LOADER_NW      {TILE_H}   // native px (portrait h)",
         f"#define FF_LOADER_NH      {TILE_W}   // native px (portrait w)",
         "#define FF_LOADER_BYTES   (FF_LOADER_NW / 2 * FF_LOADER_NH)", "",
         "// Error-state tiles (see the error-states section of the bake).",
         "// ff_err_tiles: 0 = can't reach Wi-Fi (slashed wifi),",
         "// 1 = can't reach server (slashed server), 2 = waiting",
         "// for the first bird (solid pill, parked mark), 3 = add this frame on",
         "// the server page (the server serves another frame). The window also",
         "// erases whichever normal pill it replaces.",
         f"#define FF_ERR_X          {err_geo[0]}",
         f"#define FF_ERR_Y          {err_geo[1]}",
         f"#define FF_ERR_W          {err_geo[2]}",
         f"#define FF_ERR_H          {err_geo[3]}",
         "// ff_retry_tiles: 0/1/2 = trying again in 1/5/15 minutes, 3 =",
         "// 'shortly' (always-awake), 4 = blank (erases the line).",
         f"#define FF_RETRY_X        {retry_geo[0]}",
         f"#define FF_RETRY_Y        {retry_geo[1]}",
         f"#define FF_RETRY_W        {retry_geo[2]}",
         f"#define FF_RETRY_H        {retry_geo[3]}",
         "// ff_help_tiles: 0 = the help line (the two can't-reach screens), 1 = blank.",
         f"#define FF_HELP_X         {help_geo[0]}",
         f"#define FF_HELP_Y         {help_geo[1]}",
         f"#define FF_HELP_W         {help_geo[2]}",
         f"#define FF_HELP_H         {help_geo[3]}",
         "// ff_corner_tiles: 0 = slashed wifi, 1 = slashed server, 2 = blank",
         "// (erase). Shown over a painted plate in the bottom-right margin.",
         f"#define FF_CORNER_X       {corner_geo[0]}",
         f"#define FF_CORNER_Y       {corner_geo[1]}",
         f"#define FF_CORNER_W       {corner_geo[2]}",
         f"#define FF_CORNER_H       {corner_geo[3]}", "",
         "// Button toasts, baked in the boot-pill style at the toast position",
         "// over the plate's bottom margin. FF_TOAST_BLANK erases the band.",
         *_mat_macros(W, H, system.NOTE_CY, W - theme.CORNER_INSET, lambda r: _region_tiles(r, [])[0]),
         f"#define FF_TOAST_X        {toast_geo[0]}",
         f"#define FF_TOAST_Y        {toast_geo[1]}",
         f"#define FF_TOAST_W        {toast_geo[2]}",
         f"#define FF_TOAST_H        {toast_geo[3]}", "",
         f"#define FF_MAX_TILE_BYTES {max_tile}   // largest uncompressed tile",
         "", "enum FfToast {"]
    for i, (tname, _, _) in enumerate(TOASTS):
        L.append(f"  FF_TOAST_{tname} = {i},")
    L += [f"  FF_TOAST_BLANK = {len(TOASTS)},",
          f"  FF_TOAST_COUNT = {len(TOASTS) + 1},", "};", ""]
    L += ["enum FfScreen {"]
    for i, (name, _) in enumerate(SCREENS):
        L.append(f"  FF_SCR_{name} = {i},")
    L += [f"  FF_SCR_COUNT = {len(SCREENS)},", "};", ""]

    def emit_array(arr_name, data, comment=None):
        if comment:
            L.append(f"// {comment}")
        L.append(f"static const uint8_t {arr_name}[] = {{")
        row = "  "
        for b in data:
            row += f"{b},"
            if len(row) >= 116:
                L.append(row); row = "  "
        if row.strip():
            L.append(row)
        L.extend(["};", ""])

    refs = []
    for name, im in SCREENS:
        pb = packed(im); arr = f"ff_scr_{name.lower()}"; refs.append((arr, len(pb)))
        emit_array(arr, pb, f"{name}: {len(pb)} bytes packed")
    for name, (_, tiles) in loaders.items():
        for k, t in enumerate(tiles):
            emit_array(f"ff_ldr_{name.lower()}_{k}", t)
    for k, t in enumerate(err_tiles):
        emit_array(f"ff_err_{k}", t)
    for k, t in enumerate(retry_tiles):
        emit_array(f"ff_retry_{k}", t)
    for k, t in enumerate(help_tiles):
        emit_array(f"ff_help_{k}", t)
    for k, t in enumerate(corner_tiles):
        emit_array(f"ff_corner_{k}", t)
    for k, t in enumerate(toast_tiles):
        emit_array(f"ff_toast_{k}", t)
    for i, ld in enumerate(toast_loaders):
        if ld:
            for k, t in enumerate(ld[1]):
                emit_array(f"ff_tldr_{i}_{k}", t)
    vy0, vbh, vtrack, glyphs = version_glyphs()
    for k, (_ch, _dx, _adv, t) in enumerate(glyphs):
        if t:
            emit_array(f"ff_ver_{k}", t)
    L += ["// The splash's version line, set by the firmware from FF_FW_VERSION",
          "// (splashVersion): glyphs in the plates' engraved capitals, centred on",
          "// FF_VER_CX (portrait px) and laid darkest-wins into the decoded body. A",
          "// glyph's tile is w x FF_VER_BH portrait, stored native: w rows of",
          "// FF_VER_BH/2 bytes, row 0 = its rightmost portrait column; its band",
          "// starts at native byte column FF_VER_Y0/2. dx: ink left of the pen;",
          "// adv and FF_VER_TRACK16 in 1/16 px.",
          f"#define FF_VER_CX         {W // 2}",
          f"#define FF_VER_Y0         {vy0}",
          f"#define FF_VER_BH         {vbh}",
          f"#define FF_VER_TRACK16    {vtrack}",
          "struct FfGlyph { char ch; int8_t dx; uint8_t w; uint16_t adv16; const uint8_t* data; };",
          f"#define FF_VER_GLYPHS     {len(glyphs)}",
          "static const FfGlyph ff_ver_glyphs[FF_VER_GLYPHS] = {"]
    for k, (ch, dx, adv, t) in enumerate(glyphs):
        w = len(t) * 2 // vbh if t else 0
        L.append(f"  {{ '{ch}', {dx}, {w}, {adv}, {f'ff_ver_{k}' if t else 'nullptr'} }},")
    L += ["};", ""]
    L += ["struct FfScreenAsset { const uint8_t* data; uint32_t len; };",
          "static const FfScreenAsset ff_screens[FF_SCR_COUNT] = {"]
    for arr, ln in refs:
        L.append(f"  {{ {arr}, {ln} }},")
    L += ["};", "",
          "// Loading-mark window per screen (x,y = native mirrored top-left;",
          "// x < 0 = this screen has no animated mark).",
          "struct FfLoader { int16_t x, y; const uint8_t* frames[FF_LOADER_FRAMES]; };",
          "static const FfLoader ff_loader[FF_SCR_COUNT] = {"]
    for name, _ in SCREENS:
        if name in loaders:
            (x, y), _tiles = loaders[name]
            fr = ", ".join(f"ff_ldr_{name.lower()}_{k}" for k in range(LOADER_FRAMES))
            L.append(f"  {{ {x}, {y}, {{ {fr} }} }},")
        else:
            L.append("  { -1, -1, { 0 } },")
    L += ["};", "",
          "static const uint8_t* const ff_err_tiles[4] = { ff_err_0, ff_err_1, ff_err_2, ff_err_3 };",
          "static const uint8_t* const ff_retry_tiles[5] = { ff_retry_0, ff_retry_1, ff_retry_2, ff_retry_3, ff_retry_4 };",
          "static const uint8_t* const ff_help_tiles[2] = { ff_help_0, ff_help_1 };",
          "static const uint8_t* const ff_corner_tiles[3] = { ff_corner_0, ff_corner_1, ff_corner_2 };",
          "static const uint8_t* const ff_toast_tiles[FF_TOAST_COUNT] = {",
          "  " + ", ".join(f"ff_toast_{k}" for k in range(len(toast_tiles))) + " };",
          "// Loading-mark window per toast (in-progress toasts only).",
          "static const FfLoader ff_toast_loader[" + str(len(TOASTS)) + "] = {"] + [
          (f"  {{ {ld[0][0]}, {ld[0][1]}, {{ " +
           ", ".join(f"ff_tldr_{i}_{k}" for k in range(LOADER_FRAMES)) + " } },")
          if ld else "  { -1, -1, { 0 } },"
          for i, ld in enumerate(toast_loaders)] + ["};", "",
          *_gray_password_lines(),
          "// PackBits decode into a caller buffer of FF_SCREEN_BYTES. Returns bytes written.",
          "static inline uint32_t ff_unpack(const uint8_t* src, uint32_t len, uint8_t* dst) {",
          "  uint32_t si = 0, di = 0;",
          "  while (si < len && di < FF_SCREEN_BYTES) {",
          "    int8_t n = (int8_t)src[si++];",
          "    if (n >= 0) {                       // 1+n literal bytes",
          "      for (int k = 0; k <= n && di < FF_SCREEN_BYTES && si < len; k++) dst[di++] = src[si++];",
          "    } else if (n != -128) {             // 1-n repeats of one byte",
          "      uint8_t v = src[si++];",
          "      for (int k = 0; k < 1 - n && di < FF_SCREEN_BYTES; k++) dst[di++] = v;",
          "    }",
          "  }",
          "  return di;",
          "}", ""]
    with open(OUT_H, "w") as f:
        f.write("\n".join(L))
    total = sum(ln for _, ln in refs)
    print(f"wrote {OUT_H}: {len(SCREENS)} gray screens + "
          f"{len(loaders)}x{LOADER_FRAMES} loader tiles, {total/1024:.0f}K packed")

def write_preview():
    cols, rows, pad, tw = 4, 2, 30, 520
    th = int(tw * H / W)
    sheet = Image.new("L", (cols * tw + (cols + 1) * pad, rows * (th + 70) + pad), 235)
    sd = ImageDraw.Draw(sheet)
    for idx, (name, im) in enumerate(SCREENS):
        g = apply_curve(im)
        g = g.point(lambda p: (p * 15 // 255) * 255 // 15)   # simulate 16 gray levels
        if name == "SPLASH":                                  # as a release sets it
            nat = stamp_version(_to_native_nibbles(im), version_line("1.2.3"))
            g = Image.fromarray((np.rot90(nat, k=-(PANEL_ROTATION // 90)) * 17).astype(np.uint8), "L")
        one = g.resize((tw, th), Image.LANCZOS)
        r, cc = divmod(idx, cols)
        x = pad + cc * (tw + pad); y = pad + r * (th + 70)
        sheet.paste(one, (x, y)); sd.rectangle([x, y, x + tw, y + th], outline=0)
        sd.text((x + 6, y + th + 8), f"{idx} {name}", font=font(30, weight=600), fill=0)
    out = os.path.join(HERE, "contact_sheet.png"); sheet.save(out)
    print("wrote", out)

# -- EE02 (13.3" Spectra 6 colour panel) ---------------------------------------
# No partial refresh and ~15 s per full one, so the EE02 build bakes only the
# screens that say something a plate can't: the setup steps, the three error
# states (the gray build's pill bands, promoted to whole screens) and ONE boot
# screen — the gray build's splash and three stage pills would each cost a
# refresh longer than the stage it names, so a healthy boot says "Connecting"
# once and only a failure gets specific (W-817). The firmware shows BOOT_WIFI
# for every boot stage; a screen with no data is never painted.
# The art is monochrome, so the screens use black and white ink only
# (dithered by the server's own six-ink finish, which keeps neutrals to those
# two). Native portrait
# 1200x1600, no rotation; nibbles are Seeed_GFX's colour-sprite codes.
_WHITE_LUT = [min(255, round(i * 255.0 / WHITE_PT)) for i in range(256)]

def _error_screen(draw_pill_fn, retry=None, help=None):
    """A whole screen as `make(bare=None)`: the perched wren's screen with its
    own pill (and a retry line, and a help line over it)."""
    def make(bare=None):
        im = _compose("birdnet", bare).copy()
        d = ImageDraw.Draw(im)
        d.rectangle([0, SCREEN_PILL_Y, W, PILL_Y + PILL_H + 10], fill=255)  # the stage pill's band
        draw_pill_fn(d, SCREEN_PILL_Y)
        # Set closer than the gray bands: the pill is higher, and the wordmark
        # comes down to 1581.
        if retry:
            d.text((W / 2, SCREEN_PILL_Y - 16), retry, font=sans(RETRY_SIZE), fill=0, anchor="ms")
        if help:
            d.text((W / 2, SCREEN_PILL_Y - 54), help, font=sans(RETRY_SIZE), fill=0, anchor="ms")
        return im
    return make

BOOT_TEXT = "Connecting"

# (name, make, the birds on its bough); make is None for a screen these panels
# do not show.
FULL_SCREENS = [
    ("SPLASH", None, ()),
    ("BOOT_WIFI", _error_screen(lambda d, y: _draw_wait_pill(d, BOOT_TEXT, y)), ("perch",)),
    ("BOOT_BIRDNET", None, ()), ("BOOT_DOWNLOAD", None, ()),
    ("SETUP", screen_setup, ()),
    ("ERR_WIFI", _error_screen(lambda d, y: _draw_error_pill(d, *ERR_TEXTS[0], y), RETRY_TEXTS[3], HELP_TEXT), ("perch",)),
    ("ERR_SERVER", _error_screen(lambda d, y: _draw_error_pill(d, *ERR_TEXTS[1], y), RETRY_TEXTS[3], HELP_TEXT), ("perch",)),
    ("WAITING", _error_screen(lambda d, y: _draw_wait_pill(d, y=y)), ("perch",)),
    ("PENDING", _error_screen(lambda d, y: _draw_wait_pill(d, PENDING_TEXT, y)), ("perch",)),
    # The gray build's low-battery pill (TOASTS), promoted to a whole screen.
    ("LOW_BATT", _error_screen(lambda d, y: _draw_toast(d, LOW_BATTERY_TEXT, "battery", y)), ("perch",)),
    # Last, so every index above stays put.
    ("SETUP_LOCKED", lambda bare=None: screen_setup(bare, locked=True), ()),
    ("WELCOME", lambda bare=None: screen_welcome(bare), ("perch", "second")),
]


# A colour panel gets the same screens over the art's colour twin (boot_art.py
# cuts both from the same draws). The type is only ever drawn in gray, so it is
# drawn twice with no art, on black and on white: what differs between the two
# is how much of the art shows through each pixel, which lays the type (the
# setup card's white lettering and paper halo included) over the colour exactly
# as the gray screen lays it over the gray.
COLOR_ART = {"base": ("plate_base_color.png", BASE_XY), "perch": ("plate_perch_color.png", PERCH_XY),
             "second": ("plate_second_color.png", SECOND_XY)}

def on_color_art(make, birds):
    art = Image.new("RGB", (W, H), (255, 255, 255))
    for part in ("base",) + tuple(birds):
        name, xy = COLOR_ART[part]
        art.paste(Image.open(os.path.join(ART, name)).convert("RGB"), xy)
    lo = np.asarray(make(0), dtype=np.float32)[..., None]
    hi = np.asarray(make(255), dtype=np.float32)[..., None]
    out = lo + (hi - lo) / 255.0 * np.asarray(art, dtype=np.float32)
    return Image.fromarray(np.clip(np.round(out), 0, 255).astype(np.uint8), "RGB")


# -- any full-refresh panel (W-819) ---------------------------------------------
# The EE02 set is the right model for a panel the bake has never met: whole
# screens plus stamp tiles, every change one full refresh, nothing windowed. A
# Target bakes that set at any size — the sheet scaled to the panel as it
# hangs, letterboxed on paper when the panel is not 3:4 (the server's
# pipeline._fit_to_panel), turned into the native canvas by the server's
# rotation — in the panel's wire format:
#   spectra6  black and white ink only, Seeed colour-sprite codes (0x0 / 0xF)
#   gray16    16 levels through the gray bake's own curve, 0 = black
# Both are 4bpp, high nibble = left pixel.
#
#   bake_screens.py --size 480x800 --format gray16 --rotation 90 \
#       --out firmware/src/ff_screens_mine.h [--name "my panel"] [--preview]
FORMATS = ("gray16", "spectra6")


class Target:
    def __init__(self, width, height, fmt, rotation, out, title, about):
        if fmt not in FORMATS:
            raise SystemExit(f"--format must be one of {', '.join(FORMATS)} (W-819: gray2 and mono "
                             "screens are not baked until a panel needs them)")
        if rotation not in (0, 90, 180, 270):
            raise SystemExit("--rotation must be 0, 90, 180 or 270")
        if width % 2 or height % 2:
            raise SystemExit("--size must be even in both directions (4bpp rows are whole bytes)")
        self.w, self.h, self.fmt, self.rotation, self.out = width, height, fmt, rotation, out
        self.title, self.about = title, about
        self.native_w, self.native_h = (height, width) if rotation in (90, 270) else (width, height)
        self.bytes = self.native_w * self.native_h // 2
        # The sheet on the panel: scale, and the paper either side of it.
        self.scale = min(width / W, height / H)
        sw, sh = round(W * self.scale), round(H * self.scale)
        if abs(sw - width) <= 1 and abs(sh - height) <= 1:
            sw, sh = width, height                       # 3:4, give or take a pixel
        self.sheet = (sw, sh)
        self.at = ((width - sw) // 2, (height - sh) // 2)

    def _fit(self, im):
        small = im.resize(self.sheet, Image.LANCZOS)
        if self.sheet == (self.w, self.h):
            return small
        paper = Image.new(im.mode, (self.w, self.h), "white")
        paper.paste(small, self.at)
        return paper

    def full(self, make, birds):
        """A whole screen for this panel: over the colour art where the panel
        has colour, the gray screen otherwise."""
        return on_color_art(make, birds) if self.fmt == "spectra6" else make()

    def levels(self, im):
        """The sheet as this panel's upright pixel codes (uint8 [h, w])."""
        if self.fmt == "spectra6":
            from featherframe import panels
            from featherframe.render import spectra
            if im.mode == "RGB":                         # a whole screen, as the server draws a plate
                return spectra.to_wire(spectra.to_inks(self._fit(im), panels.EE02.dither,
                                                       spectra.SATURATION))
            return self._codes(self._fit(im.convert("L").point(_WHITE_LUT)))   # a stamp tile
        a = np.asarray(self._fit(apply_curve(im)), dtype=np.uint16)
        return (a * 15 // 255).astype(np.uint8)

    def _codes(self, im):
        """Black and white type, already at the panel's size, as its pixel codes."""
        if self.fmt == "spectra6":
            from featherframe.render import spectra
            inks = spectra.to_inks(im.convert("RGB"))
            assert set(np.unique(inks)) <= {spectra.BLACK, spectra.WHITE}
            return spectra.to_wire(inks)
        return (np.asarray(apply_curve(im), dtype=np.uint16) * 15 // 255).astype(np.uint8)

    def look(self, im):
        """What the glass shows, upright, for the contact sheet."""
        if self.fmt == "spectra6":
            from featherframe.render import spectra
            ink_of = np.zeros(16, dtype=np.uint8)
            ink_of[spectra.WIRE_NIBBLE] = np.arange(len(spectra.WIRE_NIBBLE))
            return spectra.inks_to_image(ink_of[self.levels(im)])
        return Image.fromarray((self.levels(im).astype(np.uint16) * 17).astype(np.uint8), "L").convert("RGB")

    def _turn(self, arr):
        return np.rot90(arr, k=(self.rotation // 90) % 4)

    def screen(self, im):
        body = _pack_nibbles(self._turn(self.levels(im)))
        assert len(body) == self.bytes, len(body)
        return packbits(body)

    # The gray build's windowed tiles, for a panel with no windowed update: the
    # firmware blits one into its retained copy of the plate and repaints the
    # whole glass (W-817). Same canvases and copy as the gray tiles, scaled with
    # the sheet. A window is byte-aligned in the NATIVE canvas (even x, even
    # width) so a row lands with one memcpy. The in-progress toasts are not
    # baked: on a slow panel they would land after the answer they announce.
    def window(self, canvases, ry0, ry1, pad=8, span=None):
        x0, y0, w, h = _aligned_region(canvases, ry0, ry1, pad, span)
        s, (ox, oy) = self.scale, self.at
        ex0, ey0 = (ox + int(x0 * s)) & ~1, oy + int(y0 * s)
        ex1, ey1 = (ox + int(np.ceil((x0 + w) * s)) + 1) & ~1, oy + int(np.ceil((y0 + h) * s))
        return ex0, ey0, ex1 - ex0, ey1 - ey0

    def native_window(self, win):
        """An upright window as the native canvas has it, still byte-aligned."""
        x, y, w, h = win
        mask = np.zeros((self.h, self.w), dtype=bool)
        mask[y:y + h, x:x + w] = True
        rows, cols = np.where(self._turn(mask))
        nx0, nx1 = int(cols.min()) & ~1, (int(cols.max()) + 2) & ~1
        return nx0, int(rows.min()), nx1 - nx0, int(rows.max()) + 1 - int(rows.min())

    def tile(self, canvas, win):
        nx, ny, nw, nh = self.native_window(win)
        return packbits(_pack_nibbles(self._turn(self.levels(canvas))[ny:ny + nh, nx:nx + nw]))

    def password_lines(self, twin):
        s, (ox, oy) = self.scale, self.at
        faces = {face: _pw_cells(face, s) for face in PW_FACES}

        def native(name):
            x, y = PW_AT[name]
            w, h = faces[_pw_face(name)][0][0].size
            return self.native_window((2 * round((ox + x * s) / 2), 2 * round((oy + y * s) / 2), w, h))

        tx, ty = native("toast")[:2]
        return _password_lines([n for n, *_ in FULL_SCREENS], native, (tx - twin[0], ty - twin[1]),
                               {face: [(_pack_nibbles(self._turn(self._codes(im))), step) for im, step in cells]
                                for face, cells in faces.items()})

    def tile_assets(self):
        toasts = []
        for _, text, style in TOASTS:
            im = Image.new("L", (W, H), 255)
            _draw_toast(ImageDraw.Draw(im), text, style)
            toasts.append(None if style == "progress" else im)
        drawn = [c for c in toasts if c is not None]
        twin = self.window(drawn, PILL_Y - 8, PILL_Y + PILL_H + 8)
        corners, cwin = _corner_assets(self.window)
        return (self.native_window(twin), [c and self.tile(c, twin) for c in toasts],
                self.native_window(cwin), [self.tile(c, cwin) for c in corners])


EE02 = Target(1200, 1600, "spectra6", 0, os.path.join(REPO, "firmware", "src", "ff_screens_ee02.h"),
              "EE02 (13.3\" Spectra 6) screens",
              ["// EE02 (13.3\" Spectra 6) screens: boot, setup, the error states and low battery, black and",
               "// white ink only, native portrait 1200x1600, 4bpp Seeed colour-sprite codes",
               "// (0x0 white, 0xF black). PackBits-compressed; a screen with no data is one",
               "// this panel does not show (every screen is a ~15 s full refresh)."])

def _c_array(L, name, data):
    L.append(f"static const uint8_t {name}[] = {{")
    row = "  "
    for b in data:
        row += f"{b},"
        if len(row) >= 116:
            L.append(row); row = "  "
    if row.strip():
        L.append(row)
    L += ["};", ""]

def write_header_full(t):
    L = ["// GENERATED by firmware/tools/screens/bake_screens.py — do not edit by hand."]
    L += t.about
    L += ["#pragma once", "#include <stdint.h>", "",
          f"#define FF_NATIVE_W       {t.native_w}", f"#define FF_NATIVE_H       {t.native_h}",
          f"#define FF_SCREEN_BYTES   {t.bytes}   // decoded 4bpp body, per screen",
          f"#define FF_SCREENS_ROTATION {t.rotation}   // the server rotation these are baked at", "",
          "// Toast ids, shared with the gray build's call sites.",
          "enum FfToast {"]
    L += [f"  FF_TOAST_{name} = {i}," for i, (name, *_rest) in enumerate(TOASTS)]
    L += [f"  FF_TOAST_BLANK = {len(TOASTS)},", f"  FF_TOAST_COUNT = {len(TOASTS) + 1},", "};", "",
          "enum FfScreen {"]
    L += [f"  FF_SCR_{name} = {i}," for i, (name, *_rest) in enumerate(FULL_SCREENS)]
    L += [f"  FF_SCR_COUNT = {len(FULL_SCREENS)},", "};", ""]
    refs = []
    for name, make, birds in FULL_SCREENS:
        if make is None:
            refs.append(("nullptr", 0)); continue
        pb = t.screen(t.full(make, birds))
        arr = f"ff_scr_{name.lower()}"; refs.append((arr, len(pb)))
        L.append(f"// {name}: {len(pb)} bytes packed")
        _c_array(L, arr, pb)
    L += ["struct FfScreenAsset { const uint8_t* data; uint32_t len; };",
          "static const FfScreenAsset ff_screens[FF_SCR_COUNT] = {"]
    L += [f"  {{ {arr}, {ln} }}," for arr, ln in refs]
    L += ["};", ""]

    # Stamp tiles: blitted into the retained plate, then one full refresh.
    twin, toasts, cwin, corners = t.tile_assets()
    L += ["// Stamp tiles (PackBits, black/white ink codes, native coords): the firmware",
          "// blits one into its retained plate and repaints the glass. A toast with no",
          "// data (the in-progress ones) is not drawn on this panel.",
          *_mat_macros(t.w, t.h, t.at[1] + system.NOTE_CY * t.scale,
                       t.at[0] + (W - theme.CORNER_INSET) * t.scale, t.native_window),
          f"#define FF_TOAST_X        {twin[0]}", f"#define FF_TOAST_Y        {twin[1]}",
          f"#define FF_TOAST_W        {twin[2]}", f"#define FF_TOAST_H        {twin[3]}",
          "// ff_corner_tiles: 0 = slashed wifi, 1 = slashed server",
          f"#define FF_CORNER_X       {cwin[0]}", f"#define FF_CORNER_Y       {cwin[1]}",
          f"#define FF_CORNER_W       {cwin[2]}", f"#define FF_CORNER_H       {cwin[3]}",
          f"#define FF_MAX_TILE_BYTES {max(twin[2] * twin[3], cwin[2] * cwin[3]) // 2}", ""]
    trefs = []
    for (name, *_rest), pb in zip(TOASTS, toasts):
        if pb is None:
            trefs.append(("nullptr", 0)); continue
        arr = f"ff_toast_{name.lower()}"; trefs.append((arr, len(pb)))
        _c_array(L, arr, pb)
    trefs.append(("nullptr", 0))                       # FF_TOAST_BLANK: a clean repaint instead
    crefs = []
    for i, pb in enumerate(corners):
        arr = f"ff_corner_{i}"; crefs.append((arr, len(pb)))
        _c_array(L, arr, pb)
    L += ["static const FfScreenAsset ff_toast_tiles[FF_TOAST_COUNT] = {"]
    L += [f"  {{ {arr}, {ln} }}," for arr, ln in trefs]
    L += ["};", "static const FfScreenAsset ff_corner_tiles[2] = {"]
    L += [f"  {{ {arr}, {ln} }}," for arr, ln in crefs]
    L += ["};", "", *t.password_lines(twin),
          "// PackBits decode into a caller buffer of `cap` bytes. Returns bytes written.",
          "static inline uint32_t ff_unpack_n(const uint8_t* src, uint32_t len, uint8_t* dst, uint32_t cap) {",
          "  uint32_t si = 0, di = 0;",
          "  while (si < len && di < cap) {",
          "    int8_t n = (int8_t)src[si++];",
          "    if (n >= 0) {                       // 1+n literal bytes",
          "      for (int k = 0; k <= n && di < cap && si < len; k++) dst[di++] = src[si++];",
          "    } else if (n != -128) {             // 1-n repeats of one byte",
          "      uint8_t v = src[si++];",
          "      for (int k = 0; k < 1 - n && di < cap; k++) dst[di++] = v;",
          "    }",
          "  }",
          "  return di;",
          "}",
          "static inline uint32_t ff_unpack(const uint8_t* src, uint32_t len, uint8_t* dst) {",
          "  return ff_unpack_n(src, len, dst, FF_SCREEN_BYTES);",
          "}", ""]
    with open(t.out, "w") as f:
        f.write("\n".join(L))
    print(f"wrote {t.out}: {sum(1 for _, make, _b in FULL_SCREENS if make is not None)} {t.fmt} screens "
          f"at {t.native_w}x{t.native_h} native, {sum(ln for _, ln in refs)/1024:.0f}K packed")


def write_preview_full(t, out):
    shown = [(n, t.full(make, birds)) for n, make, birds in FULL_SCREENS if make is not None]
    tw, pad = 450, 24
    th = tw * t.h // t.w
    sheet = Image.new("RGB", (len(shown) * (tw + pad) + pad, th + 2 * pad), (235, 235, 235))
    for i, (name, im) in enumerate(shown):
        sheet.paste(t.look(im).resize((tw, th), Image.LANCZOS), (pad + i * (tw + pad), pad))
    sheet.save(out)
    print("wrote", out)


def _custom_target(argv):
    """--size WxH --format F --rotation N --out PATH [--name LABEL]: one panel
    the bake does not know, instead of the two it does."""
    import argparse
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--size", metavar="WxH", help="the panel as it hangs, e.g. 480x800")
    ap.add_argument("--format", default="gray16", choices=FORMATS)
    ap.add_argument("--rotation", type=int, default=0,
                    help="the server rotation that turns the hung panel into its native canvas "
                         "(the first of the firmware's FF_PANEL_ROTATIONS)")
    ap.add_argument("--out", help="the header to write, e.g. firmware/src/ff_screens_mine.h")
    ap.add_argument("--name", default=None, help="a label for the header's comment")
    ap.add_argument("--preview", action="store_true")
    args = ap.parse_args(argv)
    if not args.size:
        return None, args
    if not args.out:
        ap.error("--size needs --out")
    try:
        w, h = (int(v) for v in args.size.lower().split("x"))
    except ValueError:
        ap.error("--size is WxH, e.g. 480x800")
    label = args.name or f"{w}x{h} {args.format}"
    t = Target(w, h, args.format, args.rotation, os.path.abspath(args.out), label,
               [f"// {label}: boot, setup, the error states and low battery for a panel with no",
                f"// windowed update. {w}x{h} as it hangs, native {'x'.join(map(str, (h, w) if args.rotation in (90, 270) else (w, h)))}"
                f" at server rotation {args.rotation}, 4bpp {args.format}.",
                "// PackBits-compressed; a screen with no data is one this panel does not show."])
    return t, args


if __name__ == "__main__":
    custom, args = _custom_target(sys.argv[1:])
    if custom is not None:
        write_header_full(custom)
        if args.preview:
            write_preview_full(custom, os.path.splitext(custom.out)[0] + "_contact_sheet.png")
        sys.exit(0)
    write_header()
    write_header_full(EE02)
    if args.preview:
        write_preview()
        write_preview_full(EE02, os.path.join(HERE, "contact_sheet_ee02.png"))
