"""Decode Oras BLE advertisement packets.

An Oras / Hansa / Amphiro Bluetooth faucet broadcasts 18 bytes of manufacturer
data under Bluetooth SIG company identifier 0x0131 (older Amphiro/Hansa module)
or 0x0A08 (Oras Oy).  The layout, as documented by the Theengs decoder (model
``ORAS``), the Hansa/Oras BLE protocol notes and packets captured with nRF
Connect, is::

    offset  size  meaning
    ------  ----  -----------------------------------------------------------
    0       1     0x00 (reserved)
    1       1     battery percentage; high bit is a flag, mask with 0x7F
    2       1     0x00 (reserved)
    3       10    ASCII serial number / device name, NUL and space padded
    13      5     0x00 0x20 0x20 0x20 0x20 (fixed trailer)

This module deliberately has no Home Assistant imports, so it can be unit
tested without the Home Assistant test harness.
"""

from __future__ import annotations

from dataclasses import dataclass

#: Bluetooth SIG company identifiers that carry this payload.
#:
#: ``0x0131`` is used by the older Amphiro/Hansa module. ``0x0A08`` is
#: assigned to Oras Oy and is used by newer Oras faucets.
COMPANY_IDENTIFIERS: tuple[int, ...] = (0x0131, 0x0A08)

_PAYLOAD_SIZE = 18
_BATTERY_INDEX = 1
_BATTERY_MASK = 0x7F
_SERIAL_START = 3
_SERIAL_LENGTH = 10


@dataclass(frozen=True, slots=True)
class OrasAdvertisement:
    """Values decoded from an Oras manufacturer-data payload."""

    serial: str
    battery: int
    raw: bytes

    @property
    def raw_hex(self) -> str:
        """Return the payload as a lowercase hex string (logs/diagnostics)."""
        return self.raw.hex()


def parse_advertisement(data: bytes | None) -> OrasAdvertisement | None:
    """Decode a manufacturer-data payload.

    ``data`` must be the payload *without* the two company identifier bytes,
    which is what Home Assistant exposes through
    ``BluetoothServiceInfo.manufacturer_data[company_id]``.

    Returns ``None`` when the bytes do not look like an Oras advertisement.
    """
    if not data or len(data) < _PAYLOAD_SIZE:
        return None

    payload = bytes(data[:_PAYLOAD_SIZE])

    battery = payload[_BATTERY_INDEX] & _BATTERY_MASK
    if battery > 100:
        return None

    serial_field = payload[_SERIAL_START : _SERIAL_START + _SERIAL_LENGTH]
    serial_bytes = serial_field.rstrip(b"\x00 ")
    if not serial_bytes:
        return None

    try:
        serial = serial_bytes.decode("ascii")
    except UnicodeDecodeError:
        return None

    if not serial.isprintable():
        return None

    return OrasAdvertisement(serial=serial, battery=battery, raw=payload)
