"""Constants for the Oras Faucet integration."""

from __future__ import annotations

from .parser import COMPANY_IDENTIFIERS

DOMAIN = "oras_faucet"

#: Config entry data key holding the serial number seen in the advertisement.
CONF_SERIAL = "serial"

__all__ = ["COMPANY_IDENTIFIERS", "CONF_SERIAL", "DOMAIN"]
