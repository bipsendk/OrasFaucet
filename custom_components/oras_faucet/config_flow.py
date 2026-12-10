"""Config flow for the Oras Faucet integration."""

from __future__ import annotations

from typing import Any

import voluptuous as vol
from homeassistant.components.bluetooth import (
    BluetoothServiceInfoBleak,
    async_discovered_service_info,
)
from homeassistant.config_entries import ConfigEntry, ConfigFlow, ConfigFlowResult
from homeassistant.const import CONF_ADDRESS
from homeassistant.helpers import device_registry as dr

from .const import CONF_SERIAL, DOMAIN
from .models import device_name, parse_service_info


class OrasFaucetConfigFlow(ConfigFlow, domain=DOMAIN):
    """Handle a config flow for an Oras faucet."""

    VERSION = 1

    def __init__(self) -> None:
        """Initialise the flow."""
        self._discovery_info: BluetoothServiceInfoBleak | None = None
        self._discovered_info: dict[str, BluetoothServiceInfoBleak] = {}
        self._discovered_devices: dict[str, str] = {}

    def _entry_for_serial(self, serial: str) -> ConfigEntry | None:
        """Return the entry already using this serial, if any."""
        entries = self._async_current_entries()

        for entry in entries:
            if entry.data.get(CONF_SERIAL) == serial:
                return entry

        # Entries created before the serial was stored can still be matched
        # through the device registry's serial number.
        registry = dr.async_get(self.hass)
        for entry in entries:
            for device in dr.async_entries_for_config_entry(registry, entry.entry_id):
                if device.serial_number == serial:
                    return entry
        return None

    async def _async_adopt_address(
        self, entry: ConfigEntry, address: str
    ) -> bool:
        """Move an existing entry to a new Bluetooth address.

        Returns True when the entry was moved to ``address``.
        """
        if entry.unique_id == address:
            return False

        self.hass.config_entries.async_update_entry(entry, unique_id=address)
        await self.hass.config_entries.async_reload(entry.entry_id)
        return True

    async def async_step_bluetooth(
        self, discovery_info: BluetoothServiceInfoBleak
    ) -> ConfigFlowResult:
        """Handle a faucet discovered by the Bluetooth integration."""
        advertisement = parse_service_info(discovery_info)
        if advertisement is None:
            return self.async_abort(reason="not_supported")

        await self.async_set_unique_id(discovery_info.address)
        self._abort_if_unique_id_configured()

        existing = self._entry_for_serial(advertisement.serial)
        if existing is not None and await self._async_adopt_address(
            existing, discovery_info.address
        ):
            return self.async_abort(reason="address_updated")

        self._discovery_info = discovery_info
        return await self.async_step_bluetooth_confirm()

    async def async_step_bluetooth_confirm(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Confirm adding a discovered faucet."""
        assert self._discovery_info is not None
        advertisement = parse_service_info(self._discovery_info)
        assert advertisement is not None

        title = device_name(self._discovery_info, advertisement)
        self.context["title_placeholders"] = {"name": title}

        if user_input is not None:
            return self.async_create_entry(
                title=title, data={CONF_SERIAL: advertisement.serial}
            )

        self._set_confirm_only()
        return self.async_show_form(
            step_id="bluetooth_confirm",
            description_placeholders={"name": title},
        )

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Let the user pick from faucets that have already advertised."""
        if user_input is not None:
            address = user_input[CONF_ADDRESS]
            discovery_info = self._discovered_info[address]
            advertisement = parse_service_info(discovery_info)
            assert advertisement is not None

            await self.async_set_unique_id(address, raise_on_progress=False)
            self._abort_if_unique_id_configured()

            existing = self._entry_for_serial(advertisement.serial)
            if existing is not None and await self._async_adopt_address(
                existing, address
            ):
                return self.async_abort(reason="address_updated")

            return self.async_create_entry(
                title=self._discovered_devices[address],
                data={CONF_SERIAL: advertisement.serial},
            )

        current_addresses = self._async_current_ids()
        for discovery_info in async_discovered_service_info(self.hass, False):
            address = discovery_info.address
            if address in current_addresses or address in self._discovered_devices:
                continue
            advertisement = parse_service_info(discovery_info)
            if advertisement is None:
                continue
            if self._entry_for_serial(advertisement.serial) is not None:
                # Already configured. A changed address is adopted by the
                # Bluetooth discovery step, so don't offer it again here.
                continue
            self._discovered_devices[address] = device_name(
                discovery_info, advertisement
            )
            self._discovered_info[address] = discovery_info

        if not self._discovered_devices:
            return self.async_abort(reason="no_devices_found")

        return self.async_show_form(
            step_id="user",
            data_schema=vol.Schema(
                {vol.Required(CONF_ADDRESS): vol.In(self._discovered_devices)}
            ),
        )
