"""Shared entity helpers for STIB-MIVB."""

from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import ATTRIBUTION, DOMAIN
from .domain.models import DepartureMonitor


class StibMivbEntity(CoordinatorEntity):
    def __init__(self, coordinator, config_entry, monitor: DepartureMonitor):
        super().__init__(coordinator)
        self.config_entry = config_entry

        self._attr_unique_id = f"{config_entry.entry_id}_{monitor.monitor_id}"

    @property
    def device_state_attributes(self):
        """Return the state attributes."""
        return {
            "attribution": ATTRIBUTION,
            "integration": DOMAIN,
        }
