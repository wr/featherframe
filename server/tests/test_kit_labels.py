"""Kit labels at the bench (W-1259, firmware/tools/bench): the book, the page,
its trip to the printer, and the burn against a stand-in espefuse."""
from __future__ import annotations

import datetime
import http.server
import importlib
import json
import pathlib
import shutil
import struct
import subprocess
import sys
import threading

import numpy as np
import pytest
from PIL import Image, ImageDraw

ROOT = pathlib.Path(__file__).resolve().parents[2]
FONTS = ROOT / "server/featherframe/fonts"
DAY = datetime.date(2026, 12, 23)   # ISO 2026-W52
MAC = "dc:da:0c:01:02:03"
GEO = {"page_in": [8.5, 11], "label_in": [2.5, 1.25], "cols": 3, "rows": 7,
       "first_in": [0.375, 0.75], "pitch_in": [2.625, 1.375], "offset_mm": [0, 0]}


@pytest.fixture(autouse=True)
def tools(monkeypatch):
    monkeypatch.syspath_prepend(str(ROOT / "firmware/tools/bench"))
    names = ("labels", "sheet", "airprint", "bench")
    for n in names:
        globals()[n] = importlib.import_module(n)
    for f in sheet.FIELDS.values():   # Barlow isn't in the repo
        monkeypatch.setitem(f, "font", "Inter-SemiBold.otf")
    yield
    for n in names:
        sys.modules.pop(n, None)


# ---------------------------------------------------------------- the book

def test_the_serial_is_the_mockups():
    assert labels.serial(DAY, "color", 1) == "2652FFC01-001"
    assert labels.serial(DAY, "gray", 1000) == "2652FFG01-1000"
    # 1 Jan 2027 is in 2026's ISO week 53.
    assert labels.serial(datetime.date(2027, 1, 1), "color", 2) == "2653FFC01-002"


def test_the_block_round_trips_and_refuses_what_isnt_ours():
    b = labels.pack_block("2652FFC01-001", "k7m2x9qp")
    assert b == b"\x01" + b"2652FFC01-001\0\0\0" + b"k7m2x9qp" + bytes(7)
    assert labels.unpack_block(b) == ("2652FFC01-001", "k7m2x9qp")
    assert labels.unpack_block(bytes(32)) is None
    for other in (bytes([0x5A]) + bytes(31), b"\x02" + b[1:], b[:-1] + b"\x01"):
        with pytest.raises(ValueError):
            labels.unpack_block(other)
    with pytest.raises(ValueError):
        labels.pack_block("2652FFC01-001", "k7m2x9q0")


def test_one_count_across_kinds_and_a_void_number_is_never_used_again(tmp_path):
    book = labels.Book(tmp_path / "labels.csv")
    rows = book.add_sheet("color", 2, DAY) + book.add_sheet("gray", 2, DAY)
    assert [r.serial for r in rows] == ["2652FFC01-001", "2652FFC01-002", "2652FFG01-003", "2652FFG01-004"]
    assert len({r.password for r in rows}) == 4
    book.void("2652FFG01-004")
    book.mark_burned(rows[0], MAC)
    again = labels.Book(tmp_path / "labels.csv")
    assert again.rows == book.rows
    assert again.next_unburned("color").position == 2
    assert again.add_sheet("gray", 1, DAY)[0].serial == "2652FFG01-005"
    assert (tmp_path / "labels.csv").stat().st_mode & 0o777 == 0o600


# ---------------------------------------------------------------- the page

def _export(box=True, sample=True):
    """A stand-in for the rendered Figma export: a border and the two samples."""
    im = Image.new("L", sheet.LABEL, 255)
    d = ImageDraw.Draw(im)
    if box:
        d.rectangle([0, 0, sheet.LABEL[0] - 1, sheet.LABEL[1] - 1], outline=0, width=8)
    if sample:
        for f in sheet.FIELDS.values():
            x, y = f["x"] * sheet.PT, f["y"] * sheet.PT
            d.rectangle([x, y - 80, x + 300, y], fill=0)
    return im


def test_the_samples_are_cut_out_of_the_art():
    art = sheet.blank_fields(_export())
    assert (np.array(art) == np.array(_export(sample=False).convert("1"))).all()


def test_art_that_moved_is_refused():
    with pytest.raises(ValueError, match="No sample serial"):
        sheet.blank_fields(_export(sample=False))
    im = _export()
    ImageDraw.Draw(im).line([0, 550, 2999, 550], fill=0, width=8)
    with pytest.raises(ValueError, match="cuts through"):
        sheet.blank_fields(im)
    with pytest.raises(ValueError, match="not a 2.5 x 1.25 in label"):
        sheet.blank_fields(Image.new("L", (3000, 1400), 255))


def test_labels_land_where_the_stock_has_them():
    rows = [labels.Row(1, 5, "color", "2652FFC01-001", "k7m2x9qp", "")]
    im = sheet.page(GEO, sheet.blank_fields(_export()), FONTS, rows, 300)
    assert im.mode == "1" and im.size == (2550, 3300)
    x0, y0, x1, y1 = Image.fromarray(~np.array(im)).getbbox()   # label 5: second across, second down
    assert (x0, y0, x1 - x0, y1 - y0) == (900, round(2.125 * 300), 750, 375)


# ---------------------------------------------------------------- the printer

def _decode(urf: bytes):
    assert urf[:12] == b"UNIRAST\0\0\0\0\x01" and urf[12] == 8
    w, h, dpi = struct.unpack(">III", urf[24:36])
    at, rows = 44, []
    while len(rows) < h:
        repeat, row = urf[at] + 1, b""
        at += 1
        while len(row) < w:
            row += urf[at + 1:at + 2] * (urf[at] + 1)
            at += 2
        rows += [row] * repeat
    assert at == len(urf) and len(rows) == h
    return dpi, Image.frombytes("L", (w, h), b"".join(rows))


@pytest.fixture
def printer():
    class Handler(http.server.BaseHTTPRequestHandler):
        def do_POST(self):
            self.server.got = self.rfile.read(int(self.headers["Content-Length"]))
            self.send_response(200)
            self.end_headers()
            self.wfile.write(struct.pack(">BBHI", 1, 1, self.server.status, 1) + b"\x03")

        def log_message(self, *a):
            pass

    s = http.server.HTTPServer(("127.0.0.1", 0), Handler)
    s.status = 0
    threading.Thread(target=s.serve_forever, daemon=True).start()
    yield s
    s.shutdown()
    s.server_close()


@pytest.fixture
def folder(tmp_path, printer):
    (tmp_path / "sheet.json").write_text(
        json.dumps(dict(GEO, printer=f"ipp://127.0.0.1:{printer.server_port}/ipp/print")))
    sheet.blank_fields(_export()).save(tmp_path / "art.png")
    (tmp_path / "Inter-SemiBold.otf").write_bytes((FONTS / "Inter-SemiBold.otf").read_bytes())
    return tmp_path


def test_a_sheet_reaches_the_printer_dot_for_dot(folder, printer):
    bench.print_labels(folder, "color")
    rows = labels.Book(folder / "labels.csv").rows
    assert len(rows) == 21 and not any(r.void for r in rows)
    dpi, got = _decode(printer.got[printer.got.index(b"UNIRAST"):])
    want = sheet.page(GEO, Image.open(folder / "art.png"), folder, rows, 300)
    assert dpi == 300 and (np.array(got) == np.array(want.convert("L"))).all()


def test_a_proof_stays_out_of_the_book(folder):
    bench.print_labels(folder)
    assert not (folder / "labels.csv").exists()


def test_a_refused_sheet_voids_its_numbers(folder, printer):
    printer.status = 0x0506
    with pytest.raises(OSError):
        bench.print_labels(folder, "gray")
    assert all(r.void for r in labels.Book(folder / "labels.csv").rows)


# ---------------------------------------------------------------- the burn

class Chip:
    """Stands in for bench._espefuse: one board's user block."""
    def __init__(self, mac=MAC):
        self.block, self.mac, self.burns, self.dies = bytes(32), mac, 0, False

    def __call__(self, cmd, port, *args):
        if "dump" in args:
            if self.dies and self.burns:
                raise bench.Refused("espefuse failed")
            pathlib.Path(args[-1].replace("blk.bin", "blk3.bin")).write_bytes(self.block)
        elif "burn-block-data" in args:
            self.block = pathlib.Path(args[-1]).read_bytes()
            self.burns += 1
        # espefuse 5.2's own layout: the address is on the line after the name.
        return f"MAC (BLOCK1)                  MAC address\n   = {self.mac} (OK) R/W\n"


def _burn(folder, chip, monkeypatch, yes=True):
    monkeypatch.setattr(bench, "_espefuse", chip)
    return bench.burn(folder, "color", "/dev/null", confirm=lambda: yes)


@pytest.fixture
def book(tmp_path):
    labels.Book(tmp_path / "labels.csv").add_sheet("color", 2, DAY)
    return tmp_path


def test_a_blank_board_gets_the_next_label_once(book, monkeypatch):
    chip = Chip()
    assert "label 1: 2652FFC01-001" in _burn(book, chip, monkeypatch)
    row = labels.Book(book / "labels.csv").rows[0]
    assert row.mac == MAC and labels.unpack_block(chip.block) == (row.serial, row.password)
    assert "already burned" in _burn(book, chip, monkeypatch) and chip.burns == 1


def test_nothing_burns_without_a_yes_or_over_something_else(book, monkeypatch):
    chip = Chip()
    with pytest.raises(bench.Refused):
        _burn(book, chip, monkeypatch, yes=False)
    chip.block = bytes([0x5A]) + bytes(31)
    with pytest.raises(bench.Refused):
        _burn(book, chip, monkeypatch)
    assert chip.burns == 0 and not labels.Book(book / "labels.csv").rows[0].mac


def test_a_burn_cut_short_never_hands_its_label_to_the_next_board(book, monkeypatch):
    first = Chip()
    first.dies = True                       # USB drops right after the burn
    with pytest.raises(bench.Refused):
        _burn(book, first, monkeypatch)
    assert "label 2: 2652FFC01-002" in _burn(book, Chip("dc:da:0c:0a:0b:0c"), monkeypatch)
    first.dies = False
    assert "label 1: 2652FFC01-001 (already burned)" in _burn(book, first, monkeypatch)
    assert labels.Book(book / "labels.csv").rows[0].mac == MAC


# ---------------------------------------------------------------- the firmware

def test_the_firmware_reads_what_the_bench_burns(tmp_path):
    """ff_label.h (W-1261), compiled here and held to pack_block/unpack_block."""
    cxx = shutil.which("c++") or shutil.which("g++")
    if not cxx:
        pytest.skip("no C++ compiler")
    (tmp_path / "t.cpp").write_text("""
        #include <stdio.h>
        #include "ff_label.h"
        int main() {
          uint8_t b[FF_LABEL_BLOCK]; FfLabel l;
          while (fread(b, 1, sizeof b, stdin) == sizeof b) {
            int r = ffLabelParse(b, &l);
            printf("%d|%s|%s\\n", r, l.serial, l.password);
          }
        }""")
    subprocess.run([cxx, "-std=c++11", "-Wall", "-Werror", "-I", str(ROOT / "firmware/src"),
                    str(tmp_path / "t.cpp"), "-o", str(tmp_path / "t")], check=True)
    good = labels.pack_block("2652FFC01-001", "abcd2345")
    blocks = [bytes(32), good, labels.pack_block("S" * 16, "zzzz9999"), labels.pack_block("G", labels.ALPHABET[-8:])]
    for i, c in ((0, 2), (0, 0), (1, 0), (1, 0x20), (5, 0), (16, 0x41), (17, 0), (20, ord("0")),
                 (24, ord("A")), (24, 0x80), (25, 1), (31, 0xFF)):
        blocks.append(good[:i] + bytes([c]) + good[i + 1:])
    blocks.append(b"\xff" * 32)
    want = []
    for b in blocks:
        try:
            pair = labels.unpack_block(b)
            want.append("0||" if pair is None else f"1|{pair[0]}|{pair[1]}")
        except ValueError:
            want.append("-1||")
    got = subprocess.run([str(tmp_path / "t")], input=b"".join(blocks), capture_output=True, check=True)
    assert got.stdout.decode().splitlines() == want
    assert want[:2] == ["0||", "1|2652FFC01-001|abcd2345"] and set(want[4:]) == {"-1||"}
