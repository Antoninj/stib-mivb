"""Sensor platform for STIB-MIVB."""

from __future__ import annotations

from typing import cast

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorStateClass,
)
from homeassistant.const import UnitOfTime
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.util import slugify

from .const import ATTRIBUTION, DOMAIN
from .coordinator import StibMivbDataUpdateCoordinator
from .entity import StibMivbEntity
from .models import WaitingTime
from .monitors import DepartureMonitor, realtime_stop_id


async def async_setup_entry(
    hass: HomeAssistant,
    entry,
    async_add_devices: AddEntitiesCallback,
) -> None:
    """Set up monitor-backed sensors."""
    coordinator: StibMivbDataUpdateCoordinator = hass.data[DOMAIN][entry.entry_id]
    async_add_devices(
        [
            StibMivbDepartureSensor(coordinator, entry, monitor)
            for monitor in coordinator.monitors
        ]
    )


class StibMivbDepartureSensor(StibMivbEntity, SensorEntity):
    """Sensor showing the next matching departure in minutes."""

    _attr_device_class = SensorDeviceClass.DURATION
    _attr_native_unit_of_measurement = UnitOfTime.MINUTES
    _attr_state_class = SensorStateClass.MEASUREMENT

    def __init__(
        self,
        coordinator: StibMivbDataUpdateCoordinator,
        config_entry,
        monitor: DepartureMonitor,
    ) -> None:
        """Initialize the departure sensor."""
        super().__init__(coordinator, config_entry)
        self._monitor = monitor
        self._attr_name = monitor.name
        self._attr_unique_id = (
            f"{config_entry.entry_id}_{slugify(monitor.name)}_"
            f"{slugify(monitor.stop_id)}_{slugify(monitor.line_id or 'all')}"
        )

    @property
    def unique_id(self):
        """Return a unique ID to use for this entity."""
        return self._attr_unique_id

    @property
    def native_value(self) -> int | None:
        """Return minutes until the next matching departure."""
        departure = self._next_departure
        return departure.minutes if departure else None

    @property
    def extra_state_attributes(self):
        """Return departure metadata."""
        departures = self._matching_departures
        next_departure = departures[0] if departures else None
        return {
            "attribution": ATTRIBUTION,
            "integration": DOMAIN,
            "stop_id": self._monitor.stop_id,
            "stop_name": next_departure.stop_name if next_departure else None,
            "line_id": self._monitor.line_id,
            "destination": self._monitor.destination,
            "expected_arrival": (
                next_departure.expected_arrival.isoformat()
                if next_departure and next_departure.expected_arrival
                else None
            ),
            "departures": [
                departure.model_dump(mode="json") for departure in departures
            ],
        }

    @property
    def _next_departure(self) -> WaitingTime | None:
        departures = self._matching_departures
        return departures[0] if departures else None

    @property
    def _matching_departures(self) -> list[WaitingTime]:
        data = cast(list[WaitingTime], self.coordinator.data or [])
        monitor_stop_id = realtime_stop_id(self._monitor.stop_id)
        departures = [
            departure
            for departure in data
            if departure.stop_id is not None
            and realtime_stop_id(departure.stop_id) == monitor_stop_id
            and (
                self._monitor.line_id is None
                or departure.line_id == self._monitor.line_id
            )
        ]
        if self._monitor.destination:
            filtered_departures = [
                departure
                for departure in departures
                if departure.destination is not None
                and self._monitor.destination.casefold()
                in departure.destination.casefold()
            ]
            if filtered_departures:
                departures = filtered_departures
        return departures[: self._monitor.limit]
