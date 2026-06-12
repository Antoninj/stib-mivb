"""Sensor platform for STIB-MIVB."""

from __future__ import annotations

from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback


async def async_setup_entry(
    hass: HomeAssistant,
    entry,
    async_add_devices: AddEntitiesCallback,
) -> None:
    """Set up monitor-backed sensors."""
    async_add_devices([])
