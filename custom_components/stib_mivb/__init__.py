"""
Custom integration to integrate STIB-MIVB with Home Assistant.

For more details about this integration, please refer to
https://github.com/antoninj/stib-mivb
"""

import asyncio
import logging

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed, ConfigEntryNotReady
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.httpx_client import get_async_client
from homeassistant.helpers.typing import ConfigType

from .adapters.stib.api_client import (
    StibMivbApiClient,
    StibMivbApiError,
    StibMivbAuthError,
    StibMivbRateLimitError,
)
from .const import CONF_API_KEY, DOMAIN, PLATFORMS, STARTUP_MESSAGE
from .coordinator import RATE_LIMIT_RETRY_INTERVAL, StibMivbDataUpdateCoordinator
from .repairs import (
    async_create_invalid_api_key_issue,
    async_delete_invalid_api_key_issue,
)
from .services import async_setup_services, async_unload_services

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

    client = StibMivbApiClient(api_key, client=get_async_client(hass))

    try:
        await client.async_get_data()
    except StibMivbAuthError as exception:
        async_create_invalid_api_key_issue(hass, entry)
        raise ConfigEntryAuthFailed from exception
    except StibMivbRateLimitError as exception:
        raise ConfigEntryNotReady(
            str(exception), retry_after=RATE_LIMIT_RETRY_INTERVAL.total_seconds()
        ) from exception
    except StibMivbApiError as exception:
        raise ConfigEntryNotReady from exception

    async_delete_invalid_api_key_issue(hass, entry)

    coordinator = StibMivbDataUpdateCoordinator(hass, entry=entry, client=client)
    hass.data[DOMAIN][entry.entry_id] = coordinator
    async_setup_services(hass)
    await coordinator.async_refresh()

    platforms = PLATFORMS if coordinator.monitors else []
    coordinator.platforms.extend(platforms)
    await hass.config_entries.async_forward_entry_setups(entry, platforms)

    return True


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
        if not hass.data[DOMAIN]:
            async_unload_services(hass)

    return unloaded
