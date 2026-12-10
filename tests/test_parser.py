"""Tests for the pure Oras advertisement parser.

The parser module is loaded straight from its file so the tests do not import
the integration package (which would require a full Home Assistant install).
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pytest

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

parse_advertisement = parser.parse_advertisement
OrasAdvertisement = parser.OrasAdvertisement


def _payload(full_hex: str) -> bytes:
    """Drop the little-endian company identifier (0x0131) from a full payload."""
    raw = bytes.fromhex(full_hex)
    assert raw[:2] == b"\x31\x01"
    return raw[2:]


# Reference advertisements from the Theengs decoder test suite.
FULL_ORAS_100 = "3101006400323131313030373933350020202020"
FULL_ORAS_72 = "3101004800546865656e67734142430020202020"

# Raw advertisement copied from nRF Connect for a newer Oras Oy (0x0A08)
# faucet: Flags, local name "ORAS", then manufacturer data.
RAW_NRF_CONNECT = "02010605094F52415315FF080A0B6400323533393132323336370020202020"


def test_company_identifiers() -> None:
    assert parser.COMPANY_IDENTIFIERS == (0x0131, 0x0A08)


def test_decodes_nrf_connect_raw_advertisement() -> None:
    """A real 0x0A08 packet, frame and all."""
    raw = bytes.fromhex(RAW_NRF_CONNECT)

    manufacturer_value: bytes | None = None
    offset = 0
    while offset < len(raw):
        length = raw[offset]
        if length == 0:
            break
        ad_type = raw[offset + 1]
        value = raw[offset + 2 : offset + 1 + length]
        if ad_type == 0xFF:
            manufacturer_value = value
            break
        offset += 1 + length

    assert manufacturer_value is not None
    assert int.from_bytes(manufacturer_value[:2], "little") == 0x0A08

    advertisement = parse_advertisement(manufacturer_value[2:])

    assert advertisement is not None
    assert advertisement.serial == "2539122367"
    assert advertisement.battery == 100


def test_decodes_reference_packet_full_battery() -> None:
    advertisement = parse_advertisement(_payload(FULL_ORAS_100))

    assert isinstance(advertisement, OrasAdvertisement)
    assert advertisement.serial == "2111007935"
    assert advertisement.battery == 100
    assert advertisement.raw == _payload(FULL_ORAS_100)
    assert advertisement.raw_hex == _payload(FULL_ORAS_100).hex()


def test_decodes_reference_packet_partial_battery() -> None:
    advertisement = parse_advertisement(_payload(FULL_ORAS_72))

    assert advertisement is not None
    assert advertisement.serial == "TheengsABC"
    assert advertisement.battery == 72


def test_battery_high_bit_is_masked() -> None:
    payload = bytes([0x00, 0xE4, 0x00]) + b"SERIAL0001" + b"\x00    "

    advertisement = parse_advertisement(payload)

    assert advertisement is not None
    assert advertisement.battery == 100


def test_serial_is_space_trimmed() -> None:
    payload = bytes([0x00, 0x64, 0x00]) + b"1001424   " + b"\x00    "

    advertisement = parse_advertisement(payload)

    assert advertisement is not None
    assert advertisement.serial == "1001424"


def test_trailing_bytes_are_ignored() -> None:
    payload = bytes([0x00, 0x64, 0x00]) + b"ABC1234567" + b"\x00    " + b"\xff\xff"

    advertisement = parse_advertisement(payload)

    assert advertisement is not None
    assert advertisement.serial == "ABC1234567"
    assert advertisement.raw == payload[:18]


@pytest.mark.parametrize(
    "data",
    [
        None,
        b"",
        b"\x00",
        b"\x00\x64\x00",  # too short
        bytes([0x00, 0x64, 0x00]) + b"          " + b"\x00    ",  # blank serial
        bytes([0x00, 0x7F, 0x00]) + b"SERIAL1234" + b"\x00    ",  # 127 % battery
        bytes([0x00, 0x64, 0x00]) + b"\xff" * 10 + b"\x00    ",  # not ASCII
    ],
)
def test_rejects_invalid_payloads(data: bytes | None) -> None:
    assert parse_advertisement(data) is None
