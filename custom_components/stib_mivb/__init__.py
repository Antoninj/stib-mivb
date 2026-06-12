"""
Custom integration to integrate STIB-MIVB with Home Assistant.

For more details about this integration, please refer to
https://github.com/antoninj/stib-mivb
"""

import asyncio
import logging
from datetime import timedelta
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed, ConfigEntryNotReady
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.typing import ConfigType
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .api import StibMivbApiClient, StibMivbApiError, StibMivbAuthError
from .const import CONF_API_KEY, DOMAIN, PLATFORMS, STARTUP_MESSAGE

SCAN_INTERVAL = timedelta(seconds=30)

_LOGGER: logging.Logger = logging.getLogger(__package__)

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)


async def async_setup(hass: HomeAssistant, config: ConfigType):
    """Set up this integration using YAML is not supported."""
    return True


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry):
    """Set up this integration using UI."""
    if hass.data.get(DOMAIN) is None:
        hass.data.setdefault(DOMAIN, {})
        _LOGGER.info(STARTUP_MESSAGE)

    api_key = str(entry.data[CONF_API_KEY])

    client = StibMivbApiClient(api_key)

    try:
        await client.async_get_data()
    except StibMivbAuthError as exception:
        raise ConfigEntryAuthFailed from exception
    except StibMivbApiError as exception:
        raise ConfigEntryNotReady from exception

    coordinator = StibMivbDataUpdateCoordinator(hass, client=client)
    await coordinator.async_refresh()

    if not coordinator.last_update_success:
        raise ConfigEntryNotReady

    hass.data[DOMAIN][entry.entry_id] = coordinator

    platforms = [
        platform for platform in PLATFORMS if entry.options.get(platform, True)
    ]
    coordinator.platforms.extend(platforms)
    await hass.config_entries.async_forward_entry_setups(entry, platforms)

    entry.add_update_listener(async_reload_entry)
    return True


class StibMivbDataUpdateCoordinator(DataUpdateCoordinator[dict[str, Any] | None]):
    """Class to manage fetching data from the API."""

    def __init__(
        self,
        hass: HomeAssistant,
        client: StibMivbApiClient,
    ) -> None:
        """Initialize."""
        self.api = client
        self.platforms = []

        super().__init__(hass, _LOGGER, name=DOMAIN, update_interval=SCAN_INTERVAL)

    async def _async_update_data(self) -> dict[str, Any] | None:
        """Update data via library."""
        try:
            return await self.api.async_get_data()
        except StibMivbAuthError:
            raise
        except StibMivbApiError as exception:
            raise UpdateFailed() from exception
        except Exception as exception:
            raise UpdateFailed() from exception


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Handle removal of an entry."""
    coordinator = hass.data[DOMAIN][entry.entry_id]
    unloaded = all(
        await asyncio.gather(
            *[
                hass.config_entries.async_forward_entry_unload(entry, platform)
                for platform in PLATFORMS
                if platform in coordinator.platforms
            ]
        )
    )
    if unloaded:
        hass.data[DOMAIN].pop(entry.entry_id)

    return unloaded


async def async_reload_entry(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Reload config entry."""
    await async_unload_entry(hass, entry)
    await async_setup_entry(hass, entry)
