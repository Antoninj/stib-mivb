"""Data update coordinators for STIB-MIVB."""

from __future__ import annotations

import logging
from datetime import timedelta

from homeassistant.core import HomeAssistant
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .api import StibMivbApiClient, StibMivbApiError, StibMivbAuthError
from .const import DOMAIN
from .models import WaitingTime, parse_waiting_times

SCAN_INTERVAL = timedelta(seconds=30)

_LOGGER: logging.Logger = logging.getLogger(__package__)


class StibMivbDataUpdateCoordinator(DataUpdateCoordinator[list[WaitingTime]]):
    """Manage fetching waiting-time data from the API."""

    def __init__(
        self,
        hass: HomeAssistant,
        client: StibMivbApiClient,
    ) -> None:
        """Initialize."""
        self.api = client
        self.platforms: list[str] = []

        super().__init__(hass, _LOGGER, name=DOMAIN, update_interval=SCAN_INTERVAL)

    async def _async_update_data(self) -> list[WaitingTime]:
        """Update data via library."""
        try:
            return parse_waiting_times(await self.api.async_get_data())
        except StibMivbAuthError:
            raise
        except StibMivbApiError as exception:
            raise UpdateFailed() from exception
        except Exception as exception:
            raise UpdateFailed() from exception
