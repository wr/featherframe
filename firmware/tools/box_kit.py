#!/usr/bin/env python3
"""Get a kit ready for its box (W-1262): it forgets the Wi-Fi, server and power
mode it was tested with, and shows the welcome screen until it is plugged in.

    ~/.platformio/penv/bin/python tools/box_kit.py --port /dev/cu.usbmodem2101

Run it last, after register_kit.py. The frame keeps its key, so it stays
registered, and its rotation and mat. It then sleeps with nothing to wake it:
unplug it and leave it unplugged. Opening the port or plugging the frame in
starts it on the setup steps, and it has to be boxed again.
"""
from __future__ import annotations

import argparse
import sys
import time

import serial  # pyserial: PlatformIO's own Python has it

from register_kit import TYPE_RPC, VERSION, HEADER, packet, parse_result

CMD_FF_BOX = 0xF1
UNKNOWN_RPC = HEADER + bytes([VERSION, 0x02, 1, 0x02])   # firmware from before W-1262
DONE, FAILED = b"boxing: done", b"boxing: the welcome screen did not paint"


def box(port: str, answer_s: float = 30.0, paint_s: float = 120.0) -> bool:
    """True once the frame says the welcome screen is up, False if USB went
    first. Raises SystemExit if it never took the request."""
    buf, sent, taken = b"", 0.0, False
    deadline = time.time() + answer_s
    with serial.Serial(port, 115200, timeout=0.2) as s:
        while time.time() < deadline:
            try:
                if not taken and time.time() - sent > 1.0:
                    s.write(packet(TYPE_RPC, bytes([CMD_FF_BOX, 0])))
                    sent = time.time()
                buf = (buf + s.read(4096))[-8192:]
            except (serial.SerialException, OSError):
                if taken:
                    return DONE in buf
                raise SystemExit(f"{port}: lost the frame before it answered")
            if DONE in buf:
                return True
            if FAILED in buf:
                raise SystemExit(f"{port}: the welcome screen did not paint")
            if not taken and UNKNOWN_RPC in buf:
                raise SystemExit(f"{port}: this firmware has no welcome screen. Update it first.")
            if not taken and parse_result(buf, CMD_FF_BOX) is not None:
                taken, deadline = True, time.time() + paint_s
                print("painting the welcome screen", flush=True)
    if taken:
        raise SystemExit(f"{port}: the frame never said the welcome screen was up")
    raise SystemExit(f"{port}: the frame did not answer (is it running Featherframe firmware?)")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--port", required=True)
    if box(ap.parse_args().port):
        print("The welcome screen is up. Unplug the frame and leave it unplugged.")
    else:
        print("Unplug the frame once the welcome screen has stopped changing (up to a minute).")


if __name__ == "__main__":
    sys.exit(main())
