"""Diagnostics support for the Oras Faucet integration."""

from __future__ import annotations

from typing import Any

from homeassistant.components.bluetooth import async_last_service_info
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant

from .const import COMPANY_IDENTIFIERS
from .parser import parse_advertisement


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: ConfigEntry
) -> dict[str, Any]:
    """Return diagnostics for a config entry."""
    address = entry.unique_id
    diagnostics: dict[str, Any] = {
        "address": address,
        "title": entry.title,
        "last_advertisement": None,
    }

    if address is None:
        return diagnostics

    service_info = async_last_service_info(hass, address, False)
    if service_info is None:
        return diagnostics

    raw = None
    manufacturer_id = None
    for company_id in COMPANY_IDENTIFIERS:
        candidate = service_info.manufacturer_data.get(company_id)
        if candidate is not None:
            manufacturer_id = company_id
            raw = candidate
            break

    advertisement = parse_advertisement(raw)

    diagnostics["last_advertisement"] = {
        "name": service_info.name,
        "rssi": service_info.rssi,
        "manufacturer_id": manufacturer_id,
        "manufacturer_data_hex": raw.hex() if raw else None,
        "serial": advertisement.serial if advertisement else None,
        "battery": advertisement.battery if advertisement else None,
    }
    return diagnostics
