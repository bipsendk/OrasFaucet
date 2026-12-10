"""Adapt decoded Oras advertisements to Home Assistant passive BLE updates."""

from __future__ import annotations

import logging

from homeassistant.components.bluetooth import BluetoothServiceInfoBleak
from homeassistant.components.bluetooth.passive_update_processor import (
    PassiveBluetoothDataUpdate,
    PassiveBluetoothEntityKey,
)
from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.const import PERCENTAGE, EntityCategory
from homeassistant.helpers.device_registry import DeviceInfo

from .const import COMPANY_IDENTIFIERS, DOMAIN
from .parser import OrasAdvertisement, parse_advertisement

_LOGGER = logging.getLogger(__name__)

BATTERY_KEY = PassiveBluetoothEntityKey("battery", None)
SERIAL_KEY = PassiveBluetoothEntityKey("serial", None)


def serial_identifier(serial: str) -> tuple[str, str]:
    """Return a stable device identifier derived from the faucet serial."""
    return (DOMAIN, f"serial:{serial}")

SENSOR_DESCRIPTIONS: dict[PassiveBluetoothEntityKey, SensorEntityDescription] = {
    BATTERY_KEY: SensorEntityDescription(
        key="battery",
        translation_key="battery",
        device_class=SensorDeviceClass.BATTERY,
        native_unit_of_measurement=PERCENTAGE,
        state_class=SensorStateClass.MEASUREMENT,
    ),
    SERIAL_KEY: SensorEntityDescription(
        key="serial",
        translation_key="serial",
        icon="mdi:identifier",
        entity_category=EntityCategory.DIAGNOSTIC,
    ),
}


def parse_service_info(
    service_info: BluetoothServiceInfoBleak,
) -> OrasAdvertisement | None:
    """Return the decoded Oras advertisement carried by a service info, if any."""
    for company_id in COMPANY_IDENTIFIERS:
        raw = service_info.manufacturer_data.get(company_id)
        if raw is None:
            continue
        advertisement = parse_advertisement(raw)
        if advertisement is not None:
            return advertisement
    return None


def device_name(
    service_info: BluetoothServiceInfoBleak, advertisement: OrasAdvertisement
) -> str:
    """Build a stable, human readable name for the faucet."""
    name = (service_info.name or "").strip()
    if not name or name.upper() == "ORAS":
        return f"Oras Faucet {advertisement.serial}"
    return f"{name} ({advertisement.serial})"


def process_service_info(
    service_info: BluetoothServiceInfoBleak,
) -> PassiveBluetoothDataUpdate:
    """Convert one BLE advertisement into a passive BLE data update."""
    advertisement = parse_service_info(service_info)
    if advertisement is None:
        _LOGGER.debug(
            "Ignoring advertisement from %s without a valid Oras payload",
            service_info.address,
        )
        return PassiveBluetoothDataUpdate()

    return PassiveBluetoothDataUpdate(
        devices={
            None: DeviceInfo(
                name=device_name(service_info, advertisement),
                manufacturer="Oras",
                model="Smart faucet",
                serial_number=advertisement.serial,
            )
        },
        entity_descriptions=SENSOR_DESCRIPTIONS,
        entity_data={
            BATTERY_KEY: advertisement.battery,
            SERIAL_KEY: advertisement.serial,
        },
    )
