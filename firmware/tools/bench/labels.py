"""Serials, passwords and the book of labels (W-1259).

Every label on a printed sheet gets a serial and a password. The book (a CSV
kept private, never in a repo) records them, and which board each one was
burned into. Serials are one running count across color and gray kits, given
out as a sheet prints; a void label's number is never used again.
"""
from __future__ import annotations

import csv
import dataclasses
import datetime
import os
import pathlib
import re
import secrets
import tempfile

ALPHABET = "abcdefghjkmnpqrstuvwxyz23456789"   # no 0, o, 1, l, i
KINDS = {"color": "C", "gray": "G"}            # the EE02, the EE03
REV = "01"


def serial(day: datetime.date, kind: str, count: int) -> str:
    """2652FFC01-001: ISO year and week, FF, the kind, the revision, the count."""
    year, week, _ = day.isocalendar()
    return f"{year % 100:02d}{week:02d}FF{KINDS[kind]}{REV}-{count:03d}"


def count_of(s: str) -> int:
    return int(s.rsplit("-", 1)[1])


def new_password() -> str:
    return "".join(secrets.choice(ALPHABET) for _ in range(8))


def pack_block(ser: str, pw: str) -> bytes:
    """The 32 bytes burned into the chip's user block (EFUSE_BLK3): a 1, the
    serial in 16 bytes, the password in 8, zeros. AirWriter's layout."""
    if not re.fullmatch(r"[\x21-\x7e]{1,16}", ser):
        raise ValueError(f"serial {ser!r} won't fit the block")
    if len(pw) != 8 or set(pw) - set(ALPHABET):
        raise ValueError("the password isn't 8 characters from the alphabet")
    return b"\x01" + ser.encode().ljust(16, b"\0") + pw.encode() + bytes(7)


def unpack_block(b: bytes) -> tuple[str, str] | None:
    """(serial, password) from a burned block, None from a blank one."""
    if not any(b):
        return None
    ser = b[1:17].rstrip(b"\0").decode("ascii", "replace")
    pw = b[17:25].decode("ascii", "replace")
    try:
        ours = pack_block(ser, pw) == b
    except ValueError:
        ours = False
    if not ours:
        raise ValueError("The chip's user block holds something else")
    return ser, pw


@dataclasses.dataclass
class Row:
    sheet: int
    position: int
    kind: str
    serial: str
    password: str
    printed: str
    mac: str = ""
    void: str = ""


class Book:
    def __init__(self, path):
        self.path = pathlib.Path(path)
        self.rows: list[Row] = []
        if self.path.exists():
            with self.path.open(newline="") as f:
                for r in csv.DictReader(f):
                    self.rows.append(Row(**{**r, "sheet": int(r["sheet"]), "position": int(r["position"])}))

    def save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        fd, tmp = tempfile.mkstemp(dir=self.path.parent, prefix=".labels-")   # mode 600
        with os.fdopen(fd, "w", newline="") as f:
            w = csv.DictWriter(f, [x.name for x in dataclasses.fields(Row)])
            w.writeheader()
            w.writerows(dataclasses.asdict(r) for r in self.rows)
        os.replace(tmp, self.path)

    def add_sheet(self, kind: str, n: int, day: datetime.date) -> list[Row]:
        sheet = max((r.sheet for r in self.rows), default=0) + 1
        count = max((count_of(r.serial) for r in self.rows), default=0)
        new = [Row(sheet, i, kind, serial(day, kind, count + i), new_password(), day.isoformat())
               for i in range(1, n + 1)]
        self.rows += new
        self.save()
        return new

    def next_unburned(self, kind: str) -> Row | None:
        free = [r for r in self.rows if r.kind == kind and not r.mac and not r.void]
        return min(free, key=lambda r: (r.sheet, r.position), default=None)

    def by_serial(self, s: str) -> Row | None:
        return next((r for r in self.rows if r.serial == s), None)

    def mark_burned(self, row: Row, mac: str) -> None:
        row.mac = mac
        self.save()

    def void(self, s: str) -> None:
        row = self.by_serial(s)
        if not row:
            raise KeyError(f"{s} isn't in the book")
        row.void = datetime.date.today().isoformat()
        self.save()
