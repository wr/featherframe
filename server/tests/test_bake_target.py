"""W-819: the firmware's baked screens at any size. The bake lives with the
firmware (firmware/tools/screens/bake_screens.py) but draws with the server's
own typography, so it is tested here."""
import importlib.util
import os
import shutil
import subprocess

import numpy as np
import pytest
from PIL import Image, ImageDraw

BAKE = os.path.join(os.path.dirname(__file__), "..", "..", "firmware", "tools", "screens",
                    "bake_screens.py")


@pytest.fixture(scope="module")
def bake():
    spec = importlib.util.spec_from_file_location("bake_screens", BAKE)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)          # composes the screens once (a few seconds)
    return mod


def _unpackbits(data: bytes) -> bytes:
    out, i = bytearray(), 0
    while i < len(data):
        n = data[i] - 256 if data[i] > 127 else data[i]
        i += 1
        if n >= 0:
            out += data[i:i + n + 1]; i += n + 1
        elif n != -128:
            out += bytes([data[i]]) * (1 - n); i += 1
    return bytes(out)


def _nibbles(body: bytes, w: int, h: int) -> np.ndarray:
    rows = np.frombuffer(body, dtype=np.uint8).reshape(h, w // 2)
    out = np.empty((h, w), dtype=np.uint8)
    out[:, 0::2], out[:, 1::2] = rows >> 4, rows & 0x0F
    return out


def test_the_ee02_is_the_same_target_it_always_was(bake):
    t = bake.EE02
    assert (t.native_w, t.native_h, t.fmt, t.rotation) == (1200, 1600, "spectra6", 0)
    assert t.sheet == (1200, 1600) and t.at == (0, 0)      # 3:4: only scaled


@pytest.mark.parametrize("rotation", [0, 90, 180, 270])
def test_a_screen_is_the_native_canvas_and_letterboxed_on_paper(bake, rotation, tmp_path):
    t = bake.Target(480, 800, "gray16", rotation, str(tmp_path / "s.h"), "t", [])
    assert (t.native_w, t.native_h) == ((800, 480) if rotation in (90, 270) else (480, 800))
    make, birds = next((m, b) for _, m, b in bake.FULL_SCREENS if m is not None)
    body = _unpackbits(t.screen(t.full(make, birds)))
    assert len(body) == t.bytes == 480 * 800 // 2
    upright = np.rot90(_nibbles(body, t.native_w, t.native_h), k=-(rotation // 90))
    assert upright.shape == (800, 480)
    # 480x800 is narrower than 3:4: the sheet is 480x640, paper above and below.
    assert t.sheet == (480, 640) and t.at == (0, 80)
    assert (upright[:80] == 15).all() and (upright[-80:] == 15).all()
    assert (upright[80:720] < 15).any()


@pytest.mark.parametrize("rotation", [0, 90, 180, 270])
def test_a_stamp_tile_lands_on_its_ink_whichever_way_the_canvas_turns(bake, rotation, tmp_path):
    t = bake.Target(480, 800, "gray16", rotation, str(tmp_path / "s.h"), "t", [])
    canvas = Image.new("L", (bake.W, bake.H), 255)
    bake._draw_toast(ImageDraw.Draw(canvas), "Up to date", "done")
    win = t.window([canvas], bake.PILL_Y - 8, bake.PILL_Y + bake.PILL_H + 8)
    nx, ny, nw, nh = t.native_window(win)
    assert nx % 2 == 0 and nw % 2 == 0                     # a row is whole bytes
    assert 0 <= nx and nx + nw <= t.native_w and 0 <= ny and ny + nh <= t.native_h

    native = np.rot90(t.levels(canvas), k=rotation // 90)
    outside = native.copy()
    outside[ny:ny + nh, nx:nx + nw] = 15
    assert (outside == 15).all()                           # every inked pixel is in the window
    tile = _nibbles(_unpackbits(t.tile(canvas, win)), nw, nh)
    assert np.array_equal(tile, native[ny:ny + nh, nx:nx + nw]) and (tile < 15).any()


def test_a_spectra_screen_is_the_colour_art_under_black_and_white_type(bake, tmp_path, monkeypatch):
    import dataclasses
    from featherframe import panels
    # Stucki is a slow per-pixel loop; any dither proves the point.
    monkeypatch.setattr(panels, "EE02", dataclasses.replace(panels.EE02, dither="bluenoise"))
    t = bake.Target(480, 800, "spectra6", 0, str(tmp_path / "s.h"), "t", [])
    make, birds = next((m, b) for n, m, b in bake.FULL_SCREENS if n == "SETUP")
    screen = t.full(make, birds)
    gray, rgb = np.asarray(make(), dtype=np.int16), np.asarray(screen, dtype=np.int16)
    # Below the art the colour screen IS the gray one (the wordmark), and so
    # is the setup card laid over the limb: black, with white lettering.
    below = slice(bake.LAYOUT["base_crop"][3], None)
    assert np.array_equal(rgb[below], np.repeat(gray[below][..., None], 3, axis=2))
    y0, y1 = bake.SETUP_CARD_Y0, bake.SETUP_CARD_Y0 + bake.SETUP_CARD_H
    card = rgb[y0 + 40:y1 - 40, bake.W // 2 - 200:bake.W // 2 + 200]
    assert (card.max(axis=2) - card.min(axis=2)).max() == 0 and card.min() == 0 and card.max() == 255
    assert (rgb.max(axis=2) - rgb.min(axis=2)).max() > 40      # the wood and leaves kept their colour
    codes = set(np.unique(t.levels(screen)))
    assert codes <= {0x0, 0xF, 0xD, 0x2, 0x6, 0xB} and len(codes) > 2


def test_a_spectra_stamp_tile_is_black_and_white_ink_codes_only(bake, tmp_path):
    t = bake.Target(480, 800, "spectra6", 0, str(tmp_path / "s.h"), "t", [])
    canvas = Image.new("L", (bake.W, bake.H), 255)
    bake._draw_toast(ImageDraw.Draw(canvas), "Up to date", "done")
    assert set(np.unique(t.levels(canvas))) == {0x0, 0xF}   # black and white ink, nothing mixed


def test_the_header_names_what_it_was_baked_for(bake, tmp_path):
    t = bake.Target(480, 800, "gray16", 90, str(tmp_path / "s.h"), "t", ["// t"])
    bake.write_header_full(t)
    text = (tmp_path / "s.h").read_text()
    for line in ("#define FF_NATIVE_W       800", "#define FF_NATIVE_H       480",
                 "#define FF_SCREEN_BYTES   192000", "#define FF_SCREENS_ROTATION 90",
                 "FF_SCR_LOW_BATT", "ff_toast_tiles[FF_TOAST_COUNT]", "ff_corner_tiles[2]"):
        assert line in text


def test_formats_the_firmware_cannot_take_yet_are_refused(bake, tmp_path):
    with pytest.raises(SystemExit):
        bake.Target(480, 800, "mono", 0, str(tmp_path / "s.h"), "t", [])
    with pytest.raises(SystemExit):
        bake.Target(481, 800, "gray16", 0, str(tmp_path / "s.h"), "t", [])


def test_the_firmware_sets_the_splash_version_exactly_as_the_bake_once_drew_it(bake):
    """The version line is the build's own (stampVersion in main.cpp, mirrored
    by bake.stamp_version): its glyphs land pixel for pixel where
    draw_engraved sets the same line (give or take a pixel's rounding of the
    pen on a long one)."""
    from featherframe.render import theme, typography
    splash = dict(bake.SCREENS)["SPLASH"]
    for text, slack in (("v 1.0.1", 0), ("v 0.2.5", 0), ("dev 2026.09.24", 32)):
        drawn = splash.copy()
        typography.draw_engraved(ImageDraw.Draw(drawn), bake.W / 2, bake.VERSION_BASELINE,
                                 text, theme.SUBTITLE_SIZE, 0)
        want = bake._to_native_nibbles(drawn)
        got = bake.stamp_version(bake._to_native_nibbles(splash), text)
        assert (got != want).sum() <= slack, text
        assert (want != bake._to_native_nibbles(splash)).any()      # the baked splash has no line


def test_a_build_names_itself_on_the_splash(bake):
    assert bake.version_line("0.2.5") == "v 0.2.5"
    assert bake.version_line("2026.09.24+abc1234+dirty") == "dev 2026.09.24"
    assert bake.version_line("dev") == "dev"


@pytest.mark.parametrize("rotation", [0, 90, 180, 270])
def test_the_firmware_sets_the_setup_password_in_the_room_left_for_it(bake, rotation, tmp_path):
    """W-1261: ff_stamp_password, compiled from the header it ships in."""
    cxx = shutil.which("c++") or shutil.which("g++")
    if not cxx:
        pytest.skip("no C++ compiler")
    t = bake.Target(480, 640, "gray16", rotation, str(tmp_path / "s.h"), "t", ["// t"])
    bake.write_header_full(t)
    (tmp_path / "t.cpp").write_text("""
        #include <stdio.h>
        #include "s.h"
        static uint8_t body[FF_SCREEN_BYTES], tile[FF_TOAST_W / 2 * FF_TOAST_H];
        int main(int, char** v) {
          const int i = FF_SCR_SETUP_LOCKED;
          ff_unpack(ff_screens[i].data, ff_screens[i].len, body);
          ff_stamp_password(ff_pw_card, body, FF_NATIVE_W / 2, FF_NATIVE_H, ff_pw_at[i][0], ff_pw_at[i][1], v[1]);
          fwrite(body, 1, sizeof body, stdout);
          const FfScreenAsset& p = ff_toast_tiles[FF_TOAST_PORTAL_LOCKED];
          ff_unpack_n(p.data, p.len, tile, sizeof tile);
          ff_stamp_password(ff_pw_pill, tile, FF_TOAST_W / 2, FF_TOAST_H, FF_PW_TOAST_X, FF_PW_TOAST_Y, v[1]);
          fwrite(tile, 1, sizeof tile, stdout);
          return ff_pw_at[FF_SCR_SETUP][0] >= 0;      // an open kit's card has no room for one
        }""")
    subprocess.run([cxx, "-std=c++11", "-w", "-I", str(tmp_path), str(tmp_path / "t.cpp"),
                    "-o", str(tmp_path / "t")], check=True)
    run = lambda pw: subprocess.run([str(tmp_path / "t"), pw], capture_output=True, check=True).stdout  # noqa: E731
    out, blank = run("k7mw2j9t"), run("")
    turn = lambda b, w, h: np.rot90(_nibbles(b, w, h), k=-(rotation // 90))  # noqa: E731
    screen, bare = (turn(b[:t.bytes], t.native_w, t.native_h) for b in (out, blank))

    def typed(at, face, paper):
        """The password as the cells have it, on the panel as it hangs."""
        want, x = np.full((t.h, t.w), paper, np.uint8), 2 * round((t.at[0] + at[0] * t.scale) / 2)
        y = 2 * round((t.at[1] + at[1] * t.scale) / 2)
        cells = dict(zip(bake.PW_CHARS, bake._pw_cells(face, t.scale)))
        for ch in "k7mw2j9t":
            im, step = cells[ch]
            want[y:y + im.height, x:x + im.width] = t._codes(im)
            x += step
        return want

    # The card: black letters in its white table.
    want = typed(bake.PW_AT["SETUP_LOCKED"], "card", 15)
    assert np.array_equal(screen, np.minimum(bare, want)) and (want < 8).sum() > 100
    # The pill: white letters on it, and the rest of the tile as it was baked.
    nx, ny, nw, nh = t.tile_assets()[0]
    pill, plain = (_nibbles(b[t.bytes:], nw, nh) for b in (out, blank))
    want = np.rot90(typed(bake.PW_AT["toast"], "pill", 0), k=rotation // 90)[ny:ny + nh, nx:nx + nw]
    assert np.array_equal(pill, np.maximum(plain, want)) and (want > 8).sum() > 100
    run("m" * 8)                                       # too wide for the pill: cut short, never past it


def test_the_widest_password_stays_in_the_setup_card_table(bake):
    """Its room ends where the network name does."""
    cells = dict(zip(bake.PW_CHARS, bake._pw_cells("card")))
    widest = bake.PW_LEN * max(step for _, step in cells.values())
    from PIL import ImageFont
    name = ImageFont.truetype(bake.SANS, bake.SETUP_VALUE_SIZE).getlength(bake.SETUP_NETWORK[1])
    assert widest <= name


def test_every_label_password_can_be_drawn(bake):
    spec = importlib.util.spec_from_file_location(
        "kit_labels", os.path.join(os.path.dirname(BAKE), "..", "bench", "labels.py"))
    import sys
    labels = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = labels                    # its dataclass looks itself up
    spec.loader.exec_module(labels)
    assert bake.PW_CHARS == labels.ALPHABET and bake.PW_LEN == len(labels.new_password())
