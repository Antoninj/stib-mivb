"""
Custom integration to integrate STIB-MIVB with Home Assistant.

For more details about this integration, please refer to
https://github.com/antoninj/stib-mivb
"""

import asyncio
import logging
from types import MappingProxyType

from homeassistant.config_entries import ConfigEntry, ConfigSubentry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed, ConfigEntryNotReady
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.httpx_client import get_async_client
from homeassistant.helpers.typing import ConfigType

from .adapters.ha.monitor_options import monitor_to_option, parse_monitors
from .adapters.stib.api_client import (
    StibMivbApiClient,
    StibMivbApiError,
    StibMivbAuthError,
    StibMivbRateLimitError,
)
from .const import (
    CONF_API_KEY,
    CONF_MONITORS,
    CONFIG_ENTRY_VERSION,
    DOMAIN,
    MONITOR_SUBENTRY,
    PLATFORMS,
    STARTUP_MESSAGE,
)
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


async def async_migrate_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Move legacy monitor options to native subentries without changing entity IDs."""
    if entry.version > CONFIG_ENTRY_VERSION:
        return False
    if entry.version != 1:
        return True

    options = dict(entry.options)
    monitors = parse_monitors(options.pop(CONF_MONITORS, []))
    by_unique_id = {
        subentry.unique_id: subentry
        for subentry in entry.get_subentries_of_type(MONITOR_SUBENTRY)
    }
    registry = er.async_get(hass)
    for monitor in monitors:
        subentry = by_unique_id.get(monitor.monitor_id)
        if subentry is None:
            subentry = ConfigSubentry(
                data=MappingProxyType(monitor_to_option(monitor)),
                subentry_type=MONITOR_SUBENTRY,
                title=monitor.name,
                unique_id=monitor.monitor_id,
            )
            hass.config_entries.async_add_subentry(entry, subentry)
            by_unique_id[monitor.monitor_id] = subentry
        entity_id = registry.async_get_entity_id(
            "sensor", DOMAIN, f"{entry.entry_id}_{monitor.monitor_id}"
        )
        if entity_id is not None:
            registry.async_update_entity(
                entity_id, config_subentry_id=subentry.subentry_id
            )

    hass.config_entries.async_update_entry(
        entry, options=options, version=CONFIG_ENTRY_VERSION
    )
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
    entry.async_on_unload(entry.add_update_listener(_async_reload_entry))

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


async def _async_reload_entry(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Refresh runtime state after a native subentry or credential change."""
    await hass.config_entries.async_reload(entry.entry_id)
