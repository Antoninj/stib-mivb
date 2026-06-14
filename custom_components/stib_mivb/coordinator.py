"""Data update coordinators for STIB-MIVB."""

from __future__ import annotations

import logging
from datetime import timedelta

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .api import StibMivbApiClient, StibMivbApiError, StibMivbAuthError
from .const import DOMAIN
from .models import WaitingTime
from .monitors import DepartureMonitor, monitors_from_entry, realtime_stop_id
from .parsers import parse_waiting_times
from .repairs import (
    async_create_invalid_api_key_issue,
    async_delete_invalid_api_key_issue,
)

SCAN_INTERVAL = timedelta(seconds=30)

_LOGGER: logging.Logger = logging.getLogger(__package__)


class StibMivbDataUpdateCoordinator(DataUpdateCoordinator[list[WaitingTime]]):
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

    async def _async_update_data(self) -> list[WaitingTime]:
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

    async def _async_get_waiting_times(self) -> list[WaitingTime]:
        """Fetch waiting times for configured monitors."""
        if not self.monitors:
            return parse_waiting_times(await self.api.async_get_data())

        waiting_times: list[WaitingTime] = []
        for monitor in self.monitors:
            payload = await self.api.async_get_waiting_times(
                where=_build_where(
                    pointid=realtime_stop_id(monitor.stop_id),
                    lineid=monitor.line_id,
                ),
                limit=monitor.limit,
            )
            departures = parse_waiting_times(payload)
            if monitor.destination:
                filtered_departures = [
                    departure
                    for departure in departures
                    if departure.destination
                    and monitor.destination.casefold()
                    in departure.destination.casefold()
                ]
                if filtered_departures:
                    departures = filtered_departures
            waiting_times.extend(departures[: monitor.limit])
        return sorted(
            waiting_times,
            key=lambda waiting_time: (
                waiting_time.minutes is None,
                waiting_time.minutes if waiting_time.minutes is not None else 0,
            ),
        )


def _build_where(**filters_by_field: str | None) -> str | None:
    filters = []
    for field, value in filters_by_field.items():
        if value:
            filters.append(f"{field}={_quote_value(value)}")
    return " AND ".join(filters) if filters else None


def _quote_value(value: str) -> str:
    if value.isdigit():
        return value
    escaped_value = value.replace('"', '\\"')
    return f'"{escaped_value}"'
