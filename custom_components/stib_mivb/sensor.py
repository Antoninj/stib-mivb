"""Sensor platform for STIB-MIVB."""

from __future__ import annotations

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorStateClass,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import UnitOfTime
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .adapters.ha.monitor_options import monitor_from_subentry
from .const import ATTRIBUTION, DOMAIN, MONITOR_SUBENTRY, NAME, VERSION
from .coordinator import StibMivbDataUpdateCoordinator
from .domain.models import DepartureMonitor
from .entity import StibMivbEntity


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up monitor-backed sensors."""
    coordinator: StibMivbDataUpdateCoordinator = hass.data[DOMAIN][entry.entry_id]
    device_registry = dr.async_get(hass)
    device = device_registry.async_get_or_create(
        config_entry_id=entry.entry_id,
        identifiers={(DOMAIN, entry.entry_id)},
        entry_type=dr.DeviceEntryType.SERVICE,
        name=NAME,
        manufacturer=NAME,
        model=VERSION,
    )
    if device.entry_type is not dr.DeviceEntryType.SERVICE:
        device = (
            device_registry.async_update_device(
                device.id, entry_type=dr.DeviceEntryType.SERVICE
            )
            or device
        )
    for subentry in entry.get_subentries_of_type(MONITOR_SUBENTRY):
        sensor = StibMivbDepartureSensor(
            coordinator, entry, monitor_from_subentry(subentry)
        )
        # The sensor belongs to its monitor, while the shared device belongs to the account.
        sensor.device_entry = device
        async_add_entities([sensor], config_subentry_id=subentry.subentry_id)


class StibMivbDepartureSensor(StibMivbEntity, SensorEntity):
    """Sensor showing the next matching departure in minutes."""

    _attr_device_class = SensorDeviceClass.DURATION
    _attr_native_unit_of_measurement = UnitOfTime.MINUTES
    _attr_state_class = SensorStateClass.MEASUREMENT

    def __init__(
        self,
        coordinator: StibMivbDataUpdateCoordinator,
        config_entry: ConfigEntry,
        monitor: DepartureMonitor,
    ) -> None:
        """Initialize the departure sensor."""
        super().__init__(coordinator, config_entry, monitor)
        self._monitor = monitor
        self._attr_name = monitor.name
        self._update_departure_state()

    async def async_added_to_hass(self) -> None:
        """Pick up coordinator changes that happened during entity setup."""
        await super().async_added_to_hass()
        self._update_departure_state()

    @callback
    def _handle_coordinator_update(self) -> None:
        """Publish the latest departures when the coordinator updates."""
        self._update_departure_state()
        super()._handle_coordinator_update()

    def _update_departure_state(self) -> None:
        """Update the sensor value and its departure metadata together."""
        departures = (self.coordinator.data or {}).get(self._monitor.monitor_id, [])
        next_departure = departures[0] if departures else None
        self._attr_native_value = next_departure.minutes if next_departure else None
        self._attr_extra_state_attributes = {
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
