"""One black-and-white page to an AirPrint printer, with no Mac print system in
between to smooth it: a page of URF (AirPrint's raster) in an IPP Print-Job."""
from __future__ import annotations

import http.client
import struct
import urllib.parse


def _runs(row: bytes) -> bytes:
    """A row as runs of one pixel value: a count less one, then the value."""
    out, x = bytearray(), 0
    while x < len(row):
        n = 1
        while n < 128 and x + n < len(row) and row[x + n] == row[x]:
            n += 1
        out += bytes([n - 1, row[x]])
        x += n
    return bytes(out)


def urf(im, dpi: int) -> bytes:
    w, h = im.size
    px = im.convert("L").tobytes()
    rows = [px[y * w:(y + 1) * w] for y in range(h)]
    # 8-bit gray, one-sided, then 8 bytes left to the printer.
    out = bytearray(b"UNIRAST\0" + struct.pack(">I", 1) + bytes([8]) + bytes(11)
                    + struct.pack(">III", w, h, dpi) + bytes(8))
    y = 0
    while y < h:
        n = 1
        while n < 256 and y + n < h and rows[y + n] == rows[y]:
            n += 1
        out += bytes([n - 1]) + _runs(rows[y])
        y += n
    return bytes(out)


def _attr(tag: int, name: str, value: str) -> bytes:
    n, v = name.encode(), value.encode()
    return bytes([tag]) + struct.pack(">H", len(n)) + n + struct.pack(">H", len(v)) + v


def send(url: str, im, dpi: int) -> None:
    """Print-Job to ipp://host:port/path; OSError if the printer doesn't take it."""
    u = urllib.parse.urlparse(url)
    body = (struct.pack(">BBHI", 1, 1, 0x0002, 1) + b"\x01"
            + _attr(0x47, "attributes-charset", "utf-8")
            + _attr(0x48, "attributes-natural-language", "en")
            + _attr(0x45, "printer-uri", url)
            + _attr(0x42, "requesting-user-name", "bench")
            + _attr(0x42, "job-name", "Featherframe labels")
            + _attr(0x49, "document-format", "image/urf")
            + b"\x03" + urf(im, dpi))
    c = http.client.HTTPConnection(u.hostname, u.port or 631, timeout=120)
    try:
        c.request("POST", u.path or "/", body=body, headers={"Content-Type": "application/ipp"})
        r = c.getresponse()
        answer = r.read()
    finally:
        c.close()
    if r.status != 200 or len(answer) < 4:
        raise OSError(f"The printer answered HTTP {r.status}")
    status = struct.unpack(">H", answer[2:4])[0]
    if status > 0xFF:
        raise OSError(f"The printer refused the page (IPP status 0x{status:04x})")
