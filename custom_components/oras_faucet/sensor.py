"""Sensor platform for the Oras Faucet integration."""

from __future__ import annotations

from typing import Any

from homeassistant.components.bluetooth.passive_update_processor import (
    PassiveBluetoothDataProcessor,
    PassiveBluetoothDataUpdate,
    PassiveBluetoothEntityKey,
    PassiveBluetoothProcessorEntity,
)
from homeassistant.components.sensor import SensorEntity, SensorEntityDescription
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import DOMAIN
from .models import SERIAL_KEY, serial_identifier


def _identity(update: PassiveBluetoothDataUpdate) -> PassiveBluetoothDataUpdate:
    """Pass data straight through to the processor."""
    return update


def _add_serial_identifier(device_info: DeviceInfo, serial: str) -> None:
    """Add the serial based identifier to a DeviceInfo.

    Older Home Assistant versions represented ``DeviceInfo`` as a TypedDict,
    newer versions use a dataclass, so support both.
    """
    identifier = serial_identifier(serial)

    if isinstance(device_info, dict):
        current = device_info.get("identifiers")
        identifiers = set(current) if isinstance(current, (set, frozenset)) else set()
        identifiers.add(identifier)
        device_info["identifiers"] = identifiers
        return

    current = device_info.identifiers
    identifiers = set(current) if isinstance(current, (set, frozenset)) else set()
    identifiers.add(identifier)
    device_info.identifiers = identifiers


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up Oras faucet sensors from a config entry."""
    coordinator = entry.runtime_data

    processor = PassiveBluetoothDataProcessor(_identity, restore_key=DOMAIN)
    entry.async_on_unload(
        processor.async_add_entities_listener(
            OrasFaucetSensorEntity, async_add_entities
        )
    )
    # SensorEntityDescription is passed so entity state can be restored across
    # restarts before the first advertisement arrives.
    entry.async_on_unload(
        coordinator.async_register_processor(processor, SensorEntityDescription)
    )


class OrasFaucetSensorEntity(
    PassiveBluetoothProcessorEntity[
        PassiveBluetoothDataProcessor[Any, PassiveBluetoothDataUpdate]
    ],
    SensorEntity,
):
    """A sensor backed by an Oras advertisement."""

    def __init__(
        self,
        processor: PassiveBluetoothDataProcessor[Any, PassiveBluetoothDataUpdate],
        entity_key: PassiveBluetoothEntityKey,
        description: SensorEntityDescription,
    ) -> None:
        """Create the entity and add the serial as a device identifier."""
        super().__init__(processor, entity_key, description)

        serial = processor.entity_data.get(SERIAL_KEY)
        if isinstance(serial, str):
            # Keep entity identity stable when the Bluetooth address changes,
            # for example after a battery replacement.
            self._attr_unique_id = f"{DOMAIN}_{serial}_{entity_key.key}"
            if (device_info := self._attr_device_info) is not None:
                _add_serial_identifier(device_info, serial)

    @property
    def native_value(self) -> int | str | None:
        """Return the current value."""
        return self.processor.entity_data.get(self.entity_key)
