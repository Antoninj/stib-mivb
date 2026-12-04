"""Data update coordinators for STIB-MIVB."""

from __future__ import annotations

import logging
from datetime import timedelta

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .adapters.ha.monitor_options import monitors_from_entry
from .adapters.stib.api_client import (
    StibMivbApiClient,
    StibMivbApiError,
    StibMivbAuthError,
)
from .application.waiting_times import load_monitor_waiting_times
from .const import DOMAIN
from .domain.models import DepartureMonitor, WaitingTime
from .repairs import (
    async_create_invalid_api_key_issue,
    async_delete_invalid_api_key_issue,
)

SCAN_INTERVAL = timedelta(seconds=30)

_LOGGER: logging.Logger = logging.getLogger(__package__)


class StibMivbDataUpdateCoordinator(
    DataUpdateCoordinator[dict[str, list[WaitingTime]]]
):
    """Manage fetching waiting-time data from the API."""

    def __init__(
        self,
        hass: HomeAssistant,
        entry: ConfigEntry,
        client: StibMivbApiClient,
    ) -> None:
        """Initialize."""
        self.entry = entry
        self.api = client
        self.monitors: list[DepartureMonitor] = monitors_from_entry(entry)
        self.platforms: list[str] = []

        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=DOMAIN,
            update_interval=SCAN_INTERVAL,
        )

    async def _async_update_data(self) -> dict[str, list[WaitingTime]]:
        """Update data via library."""
        try:
            data = await self._async_get_waiting_times()
        except StibMivbAuthError:
            async_create_invalid_api_key_issue(self.hass, self.entry)
            raise
        except StibMivbApiError as exception:
            raise UpdateFailed(str(exception)) from exception
        except Exception as exception:
            raise UpdateFailed(str(exception)) from exception

        async_delete_invalid_api_key_issue(self.hass, self.entry)
        return data

    async def _async_get_waiting_times(self) -> dict[str, list[WaitingTime]]:
        """Fetch waiting times for configured monitors."""
        return await load_monitor_waiting_times(self.api, self.monitors)
