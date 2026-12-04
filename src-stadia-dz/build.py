#!/usr/bin/env python3
"""Build a Stadia-form controller firmware (rumble fix + rate ladder + stick mode).

Builds on the rate ladder variant and adds a configurable stick dead zone,
applied to both the wired USB and the Bluetooth input paths. Triggers, buttons
and the Stadia HID identity are untouched.

Input: the unmodified PVT retail image ``bruce_pvt_a_prod_signed.bin``.

    pip install -r requirements.txt
    python3 build.py bruce_pvt_a_prod_signed.bin [output.bin] \\
        [--mode none|A|B|C] [--radius 0..20]
"""
from __future__ import annotations

import argparse
import hashlib
import os
import struct
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUTPUT = HERE / "bruce_pvt_stadia_vibration_fix.EXPERIMENTAL-INVALID-SIGNATURE.bin"

# ----------------------------------------------------------------- image layout
PRODUCTION_SHA256 = "466ddd2dbcd8d1a66e2826f25849a6e5e45d9bb7e696e3fe0d500af56a5507a3"
RUMBLE_SHA256 = "a665b6c68d2535bebd4bd33e80141811675e1773f371cabd8c10246c036293d9"

FLASH_BASE = 0x60040000
PAYLOAD_ADDRESS = 0x6013D5A8
PAYLOAD_LIMIT = 0x840
METADATA_OFFSET = 0xFF000          # IVT + CSF + signature, must stay untouched
RUMBLE_PROPERTY_OFFSET = 0xCB28C

ENTRY_TABLE = struct.Struct("<8I")

# Stock entry-point values (Thumb, bit0 set) for the hooks we leave untouched.
STOCK_USB_RECEIVE = 0x60058B65 | 1
STOCK_BLE_SEND = 0x60081551 | 1
STOCK_BLE_RECEIVE = 0x600DF4C1 | 1
STOCK_BLE_REPORT_MAP = 0x600DF4C5 | 1


def apply_rumble_fix(image: bytes) -> bytes:
    """Advertise Write Without Response on the HID output characteristic (0x2A4D)."""
    if hashlib.sha256(image).hexdigest() != PRODUCTION_SHA256:
        raise ValueError("Not the official PVT image (SHA-256 mismatch)")
    if image[RUMBLE_PROPERTY_OFFSET] != 0x0A:
        raise ValueError("Expected properties byte 0x0A at 0xCB28C")
    fixed = bytearray(image)
    fixed[RUMBLE_PROPERTY_OFFSET] = 0x0E
    changed = [i for i, (a, b) in enumerate(zip(image, fixed)) if a != b]
    if changed != [RUMBLE_PROPERTY_OFFSET]:
        raise AssertionError("Rumble fix touched more than one byte")
    return bytes(fixed)


# ----------------------------------------------------------------- toolchain
MODE_MAP = {
    "none": 0,
    "A": 1,
    "B": 2,
    "C": 3,
}


def compile_payload(mode: int, radius: int) -> bytes:
    """Cross-compile for the Cortex-M7 and return the .payload section."""
    with tempfile.TemporaryDirectory(prefix="bruce-rate-") as tmp:
        env = dict(os.environ)
        env.update(TMP=tmp, TEMP=tmp, TMPDIR=tmp,
                   ZIG_LOCAL_CACHE_DIR=str(HERE / ".build" / "cache-local"),
                   ZIG_GLOBAL_CACHE_DIR=str(HERE / ".build" / "cache"))
        (HERE / ".build").mkdir(exist_ok=True)

        elf = Path(tmp) / "bruce.elf"
        raw = Path(tmp) / "section.bin"

        defines = [
            f"-DSTADIA_DZ_MODE={mode}",
            f"-DSTADIA_DZ_RADIUS={radius}",
        ]

        subprocess.run([
            sys.executable, "-m", "ziglang", "cc",
            "-target", "thumb-freestanding-eabi", "-mcpu=cortex_m7",
            "-Oz", "-ffreestanding",
            "-fno-unwind-tables", "-fno-asynchronous-unwind-tables",
            "-Wall", "-Wextra", "-Werror", "-nostdlib",
            "-ffunction-sections", "-fdata-sections", "-Wl,--gc-sections",
            "-Wl,-e,bruce_direct_usb_send",
            f"-Wl,-T,{HERE / 'bruce_direct.ld'}",
            f"-I{HERE}",
            *defines,
            str(HERE / "stadia_rate.c"),
            str(HERE / "stadia_dz.c"),
            str(HERE / "bruce_direct.c"),
            "-o", str(elf),
        ], cwd=HERE, env=env, check=True)

        subprocess.run(
            [sys.executable, "-m", "ziglang", "objcopy",
             "-O", "binary", "-j", ".payload", str(elf), str(raw)],
            cwd=HERE, env=env, check=True,
        )
        return raw.read_bytes()


# ----------------------------------------------------------------- step 2
def thumb_bl(address: int, target: int) -> int:
    offset = (target & ~1) - (address + 4)
    if offset & 1 or not -(1 << 24) <= offset < (1 << 24):
        raise ValueError("Target out of range for a Thumb BL")
    sign = (offset >> 24) & 1
    j1 = 1 ^ ((offset >> 23) & 1) ^ sign
    j2 = 1 ^ ((offset >> 22) & 1) ^ sign
    upper = 0xF000 | (sign << 10) | ((offset >> 12) & 0x3FF)
    lower = 0xD000 | (j1 << 13) | (j2 << 11) | ((offset >> 1) & 0x7FF)
    return upper | (lower << 16)


def build(base: bytes, payload: bytes) -> bytes:
    rumble = apply_rumble_fix(base)
    if hashlib.sha256(rumble).hexdigest() != RUMBLE_SHA256:
        raise AssertionError("Unexpected rumble-fixed image")

    size = (len(payload) + 3) & ~3
    if len(payload) <= ENTRY_TABLE.size or size > PAYLOAD_LIMIT:
        raise ValueError(f"Payload is {len(payload)} bytes, limit is {PAYLOAD_LIMIT:#x}")

    entries = ENTRY_TABLE.unpack_from(payload)
    (usb_send, usb_receive, usb_event, ble_send, ble_receive,
     ble_report_map, usb_init, poll_period) = entries

    redirected = {
        "usb_send": usb_send, "usb_event": usb_event, "ble_send": ble_send,
        "usb_init": usb_init, "poll_period": poll_period,
    }
    for name, entry in redirected.items():
        if not (entry & 1 and PAYLOAD_ADDRESS + ENTRY_TABLE.size <= entry
                < PAYLOAD_ADDRESS + len(payload)):
            raise ValueError(f"Invalid redirected {name} callback {entry:#x}")

    stock_entries = {
        "usb_receive": (usb_receive, STOCK_USB_RECEIVE),
        "ble_receive": (ble_receive, STOCK_BLE_RECEIVE),
        "ble_report_map": (ble_report_map, STOCK_BLE_REPORT_MAP),
    }
    for name, (entry, want) in stock_entries.items():
        if entry != want:
            raise ValueError(f"Untouched hook {name} should stay at {want:#x}, got {entry:#x}")

    image = bytearray(rumble)

    def write(address: int, data: bytes) -> None:
        offset = address - FLASH_BASE
        image[offset:offset + len(data)] = data

    def write_word(address: int, before: int, after: int) -> None:
        offset = address - FLASH_BASE
        if struct.unpack_from("<I", image, offset)[0] != before:
            raise ValueError(f"Unexpected source word at {address:#x}")
        struct.pack_into("<I", image, offset, after)

    # Payload goes into a flash hole that the stock image leaves zeroed.
    offset = PAYLOAD_ADDRESS - FLASH_BASE
    if any(image[offset:offset + size]):
        raise ValueError("Payload region is not empty")
    image[offset:offset + len(payload)] = payload

    # Move the zero-initialiser ranges so startup does not wipe the payload.
    write_word(0x600405F4, PAYLOAD_ADDRESS, PAYLOAD_ADDRESS + size)
    write_word(0x600405F8, 0x20002740, 0x20002740 + size)
    write_word(0x60040608, 0x20002740, 0x20002740 + size)
    write_word(0x6004061C, 0x2002A824, 0x2002A828)

    # Redirect only the rate-related and dead-zone entry points.
    write_word(0x6004C480, 0x600D0E17, usb_send)
    write_word(0x6004C1D8, 0x60081551, ble_send)
    write_word(0x600741C8, 0x60060D55, usb_event)
    write_word(0x60060F90, thumb_bl(0x60060F90, 0x600550E5),
               thumb_bl(0x60060F90, usb_init))
    write_word(0x60076588, thumb_bl(0x60076588, 0x60076439),
               thumb_bl(0x60076588, poll_period))

    if bytes(image[METADATA_OFFSET:]) != base[METADATA_OFFSET:]:
        raise AssertionError("IVT / CSF / signature region changed")
    return bytes(image)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("base", help="unmodified PVT retail image bruce_pvt_a_prod_signed.bin")
    parser.add_argument("output", nargs="?", help="output firmware image")
    parser.add_argument("--mode", choices=sorted(MODE_MAP), default="A",
                        help="stick geometry: none=passthrough, A=circle stretch, "
                             "B=plain deadzone, C=square stretch (default: A)")
    parser.add_argument("--radius", type=int, default=15,
                        help="radial dead zone in raw counts, 0..20 (default: 15)")
    args = parser.parse_args()

    if not 0 <= args.radius <= 20:
        parser.error("radius must be 0..20")
    mode = MODE_MAP[args.mode]

    base = Path(args.base).read_bytes()
    output = Path(args.output) if args.output else OUTPUT
    payload = compile_payload(mode, args.radius)
    image = build(base, payload)
    output.write_bytes(image)
    print(f"mode    {args.mode} (enum {mode}), radius {args.radius}")
    print(f"payload {len(payload)} B")
    print(f"wrote   {output} ({len(image)} bytes)")
    print(f"sha256  {hashlib.sha256(image).hexdigest()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
