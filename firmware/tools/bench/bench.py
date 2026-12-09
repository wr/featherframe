#!/usr/bin/env python3
"""The bench: kit labels, and each board's serial and password (W-1259).

    bench.py art LABEL.pdf               take new artwork from the Figma frame's PDF export
    bench.py align                       a page of outlines, to line the printer up
    bench.py proof                       a sheet of sample labels; nothing goes in the book
    bench.py sheet --kind color|gray     a real sheet: a new serial and password on every label
    bench.py burn --kind color|gray --port /dev/cu.usbmodemNNNN
    bench.py void SERIAL                 a spoiled label; its number is never used again

A sheet prints whole, then each board, plugged in over USB, gets the next
label's serial and password burned into its chip, which can't be undone, and
the tool names the label to stick on. The password locks its setup Wi-Fi.

align, proof and sheet print straight to the AirPrint printer in sheet.json;
--out FILE.pdf writes the page instead, to print at 100 percent.

Everything private lives in --dir, never in a repo: labels.csv (the book: back
it up off this Mac after each sheet and each burn), sheet.json (the label
stock's layout, the printer and its offset), art.png, and the two Barlow Semi
Condensed fonts. Needs Pillow and numpy; art needs Ghostscript; burn needs only
espefuse 5, which PlatformIO has.
"""
from __future__ import annotations

import argparse
import datetime
import json
import pathlib
import re
import subprocess
import sys
import tempfile

sys.path.insert(0, str(pathlib.Path(__file__).parent))
import labels  # noqa: E402

DIR = pathlib.Path.home() / ".config/featherframe/labels"
ESPEFUSE = pathlib.Path.home() / ".platformio/penv/bin/espefuse"
PRINT_DPI = 300
PDF_DPI = 600


class Refused(Exception):
    pass


# ---------------------------------------------------------------- paper

def _geometry(folder) -> dict:
    return json.loads((pathlib.Path(folder) / "sheet.json").read_text())


def _deliver(geo: dict, out, draw) -> None:
    """draw(dpi) -> the page, to the PDF `out` or to the printer."""
    if out:
        draw(PDF_DPI).save(out, "PDF", resolution=PDF_DPI)
    else:
        import airprint
        airprint.send(geo["printer"], draw(PRINT_DPI), PRINT_DPI)


def art(folder, pdf) -> str:
    import sheet
    out = pathlib.Path(folder) / "art.png"
    sheet.import_art(pdf).save(out, dpi=(sheet.ART_DPI, sheet.ART_DPI))
    return f"{out} is the new artwork. Print a proof."


def align(folder, out=None) -> str:
    import sheet
    geo = _geometry(folder)
    _deliver(geo, out, lambda dpi: sheet.alignment(geo, dpi))
    return "Hold the page over a label sheet against a window; put any offset in sheet.json's offset_mm."


def print_labels(folder, kind=None, out=None) -> str:
    """A sheet of `kind`, or with no kind a proof that the book never hears of."""
    from PIL import Image
    import sheet
    folder = pathlib.Path(folder)
    geo, art_ = _geometry(folder), Image.open(folder / "art.png").convert("1")
    n, today = geo["cols"] * geo["rows"], datetime.date.today()
    if not kind:
        rows = [labels.Row(0, i, "color", labels.serial(today, "color", 0), "k7m2x9qp", "") for i in range(1, n + 1)]
        _deliver(geo, out, lambda dpi: sheet.page(geo, art_, folder, rows, dpi))
        return "A proof: these serials and passwords are samples."
    book = labels.Book(folder / "labels.csv")
    rows = book.add_sheet(kind, n, today)
    try:
        _deliver(geo, out, lambda dpi: sheet.page(geo, art_, folder, rows, dpi))
    except BaseException:
        for r in rows:              # it may have half printed: none of these numbers is used again
            book.void(r.serial)
        raise
    return (f"Sheet {rows[0].sheet}: {n} {kind} labels, {rows[0].serial} to {rows[-1].serial}. "
            "Back up labels.csv now.")


# ---------------------------------------------------------------- boards

def _espefuse(cmd, port, *args) -> str:
    r = subprocess.run([str(cmd), "--chip", "esp32s3", "--port", port, *args], capture_output=True, text=True)
    if r.returncode:
        raise Refused("espefuse failed:\n" + r.stdout + r.stderr)
    return r.stdout


def read_block(cmd, port) -> bytes:
    """The chip's user block, its bytes in the order burn-block-data takes them."""
    with tempfile.TemporaryDirectory() as d:
        _espefuse(cmd, port, "dump", "--format", "split", "--file-name", f"{d}/blk.bin")
        return pathlib.Path(d, "blk3.bin").read_bytes()


def read_mac(cmd, port) -> str:
    # The summary puts the address on the line after "MAC (BLOCK1)".
    m = re.search(r"^MAC \(BLOCK1\).*?=\s*([0-9a-f]{2}(?::[0-9a-f]{2}){5})", _espefuse(cmd, port, "summary"),
                  re.M | re.S)
    if not m:
        raise Refused("Can't find the board's MAC address in espefuse's summary.")
    return m.group(1)


def ask() -> bool:
    return input("Burn it? It can't be undone. [y/N] ").strip().lower() == "y"


def burn(folder, kind, port, cmd=ESPEFUSE, confirm=ask) -> str:
    """Burns the next unused label of `kind` into the board on `port`."""
    book = labels.Book(pathlib.Path(folder) / "labels.csv")
    mac = read_mac(cmd, port)
    try:
        got = labels.unpack_block(read_block(cmd, port))
    except ValueError as e:
        raise Refused(f"{e}. Nothing burned.")
    if got:
        row = book.by_serial(got[0])
        if not row:
            return f"{got[0]} (already burned, not in this book)"
        if row.mac == "burning":                     # a burn cut short last time
            book.mark_burned(row, mac)
        return f"Sheet {row.sheet}, label {row.position}: {row.serial} (already burned)"

    row = book.next_unburned(kind)
    if not row:
        raise Refused(f"No unused {kind} labels. Print a sheet first.")
    print(f"Board {mac}: sheet {row.sheet}, label {row.position}, {row.serial}")
    if not confirm():
        raise Refused("Nothing burned.")
    block = labels.pack_block(row.serial, row.password)
    # Taken before the burn: if anything after it fails, this label never goes to another board.
    book.mark_burned(row, "burning")
    with tempfile.TemporaryDirectory() as d:
        f = pathlib.Path(d) / "block.bin"
        f.write_bytes(block)
        _espefuse(cmd, port, "--do-not-confirm", "burn-block-data", "BLOCK_USR_DATA", str(f))
    if read_block(cmd, port) != block:
        raise Refused("The chip reads back something else. Don't stick a label on: check it first.")
    book.mark_burned(row, mac)
    return (f"Sheet {row.sheet}, label {row.position}: {row.serial}. Stick it on, unplug the board and plug it "
            f"back in, then run register_kit.py with --serial {row.serial}, and box_kit.py last. Back up labels.csv.")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dir", default=DIR, help="the private folder (default %(default)s)")
    sub = ap.add_subparsers(dest="cmd", required=True, metavar="COMMAND")
    sub.add_parser("art").add_argument("pdf")
    for name in ("align", "proof", "sheet"):
        p = sub.add_parser(name)
        p.add_argument("--out", help="write this PDF instead of printing")
        if name == "sheet":
            p.add_argument("--kind", choices=labels.KINDS, required=True)
    p = sub.add_parser("burn")
    p.add_argument("--kind", choices=labels.KINDS, required=True)
    p.add_argument("--port", required=True)
    p.add_argument("--espefuse", default=ESPEFUSE)
    sub.add_parser("void").add_argument("serial")
    a = ap.parse_args()
    try:
        if a.cmd == "art":
            print(art(a.dir, a.pdf))
        elif a.cmd == "align":
            print(align(a.dir, a.out))
        elif a.cmd == "proof":
            print(print_labels(a.dir, None, a.out))
        elif a.cmd == "sheet":
            print(print_labels(a.dir, a.kind, a.out))
        elif a.cmd == "burn":
            print(burn(a.dir, a.kind, a.port, a.espefuse))
        else:
            labels.Book(pathlib.Path(a.dir) / "labels.csv").void(a.serial)
            print(f"{a.serial} is void; its number won't be used again.")
    except (Refused, ValueError, KeyError, OSError) as e:
        print(e.args[0] if isinstance(e, KeyError) else e, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
