#!/usr/bin/env python3
"""Decode an Oras BLE advertisement copied from nRF Connect.

Usage (PowerShell or a shell):

    python tools/decode_adv.py "31 01 00 64 00 32 31 31 31 30 30 37 39 33 35 00 20 20 20 20"
    python tools/decode_adv.py 3101006400323131313030373933350020202020
    Get-Clipboard | python tools/decode_adv.py -

The hex may be a full raw advertisement from nRF Connect (as shown in its RAW
view), the manufacturer data with the company identifier in front, or a bare
18-byte payload. Spaces, colons and dashes are ignored.
"""

from __future__ import annotations

import argparse
import importlib.util
import re
import sys
from pathlib import Path

_PARSER_PATH = (
    Path(__file__).resolve().parents[1]
    / "custom_components"
    / "oras_faucet"
    / "parser.py"
)

_spec = importlib.util.spec_from_file_location("oras_faucet_parser", _PARSER_PATH)
assert _spec is not None and _spec.loader is not None
parser = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = parser
_spec.loader.exec_module(parser)


_COMPANY_IDS_LE = {
    company_id.to_bytes(2, "little"): company_id
    for company_id in parser.COMPANY_IDENTIFIERS
}


def _normalise(text: str) -> tuple[bytes, int | None, bool]:
    """Return payload, company id and whether it came from AD framing.

    Accepts a full raw advertisement, manufacturer data with the little-endian
    company identifier in front, or a bare 18-byte payload.
    """
    cleaned = re.sub(r"(?i)0x|[^0-9a-f]", "", text)
    if len(cleaned) % 2:
        raise ValueError("Hex string has an odd number of characters")
    data = bytes.fromhex(cleaned)

    # Manufacturer data with the company identifier in front.
    if data[:2] in _COMPANY_IDS_LE:
        return data[2:], _COMPANY_IDS_LE[data[:2]], False

    # Full raw advertisement: walk the AD structures.
    offset = 0
    while offset < len(data):
        length = data[offset]
        if length == 0 or offset + 1 + length > len(data):
            break
        ad_type = data[offset + 1]
        value = data[offset + 2 : offset + 1 + length]
        if ad_type == 0xFF and value[:2] in _COMPANY_IDS_LE:
            return value[2:], _COMPANY_IDS_LE[value[:2]], True
        offset += 1 + length

    return data, None, False


def _describe(data: bytes) -> None:
    print(f"payload ({len(data)} bytes): {data.hex(' ')}")
    for offset in range(0, len(data), 16):
        chunk = data[offset : offset + 16]
        hex_part = " ".join(f"{byte:02x}" for byte in chunk)
        ascii_part = "".join(chr(byte) if 32 <= byte < 127 else "." for byte in chunk)
        print(f"  {offset:04x}  {hex_part:<48}  {ascii_part}")


def main() -> int:
    arg_parser = argparse.ArgumentParser(description=__doc__)
    arg_parser.add_argument(
        "hex",
        help="advertisement hex, or '-' to read from standard input",
    )
    args = arg_parser.parse_args()

    text = sys.stdin.read() if args.hex == "-" else args.hex
    try:
        payload, company_id, framed = _normalise(text)
    except ValueError as err:
        print(f"error: {err}", file=sys.stderr)
        return 2

    if company_id is not None:
        source = "from AD structure" if framed else "stripped"
        print(f"company identifier: 0x{company_id:04X} ({source})")

    advertisement = parser.parse_advertisement(payload)
    if advertisement is None:
        print("result: NOT a recognised Oras advertisement")
        _describe(payload)
        return 1

    print(f"serial : {advertisement.serial!r}")
    print(f"battery: {advertisement.battery} %")
    print(f"raw    : {advertisement.raw_hex}")
    print()
    _describe(payload)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
