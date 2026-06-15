"""Home Assistant monitor option parsing and serialization."""

from __future__ import annotations

import json
from typing import Any

from homeassistant.config_entries import ConfigEntry

from ...const import (
    CONF_DESTINATION,
    CONF_LIMIT,
    CONF_LINE_ID,
    CONF_MONITOR_ID,
    CONF_MONITORS,
    CONF_NAME,
    CONF_STOP_ID,
)
from ...domain.models import DepartureMonitor


def monitors_from_entry(entry: ConfigEntry) -> list[DepartureMonitor]:
    """Return configured departure monitors for a config entry."""
    return parse_monitors(entry.options.get(CONF_MONITORS, []))


def monitor_from_form(
    data: dict[str, Any],
    *,
    monitor_id: str,
) -> DepartureMonitor:
    """Build a monitor from Home Assistant form data."""
    return DepartureMonitor.model_validate(
        {
            "monitor_id": monitor_id,
            "name": data.get(CONF_NAME),
            "stop_id": data.get(CONF_STOP_ID),
            "line_id": data.get(CONF_LINE_ID),
            "destination": data.get(CONF_DESTINATION),
            "limit": data.get(CONF_LIMIT, 5),
        }
    )


def monitor_to_option(monitor: DepartureMonitor) -> dict[str, Any]:
    """Serialize a monitor for config entry options."""
    return {
        CONF_MONITOR_ID: monitor.monitor_id,
        CONF_NAME: monitor.name,
        CONF_STOP_ID: monitor.stop_id,
        CONF_LINE_ID: monitor.line_id,
        CONF_DESTINATION: monitor.destination,
        CONF_LIMIT: monitor.limit,
    }


def parse_monitors(value: Any) -> list[DepartureMonitor]:
    """Parse monitor options from raw config entry data."""
    if value in (None, ""):
        return []
    if isinstance(value, str):
        value = json.loads(value)
    if not isinstance(value, list):
        raise ValueError("Monitors must be a list")

    return [monitor_from_option(item) for item in value]


def monitor_from_option(data: dict[str, Any]) -> DepartureMonitor:
    """Build a monitor from serialized Home Assistant option data."""
    return DepartureMonitor.model_validate(
        {
            "monitor_id": data.get(CONF_MONITOR_ID),
            "name": data.get(CONF_NAME),
            "stop_id": data.get(CONF_STOP_ID),
            "line_id": data.get(CONF_LINE_ID),
            "destination": data.get(CONF_DESTINATION),
            "limit": data.get(CONF_LIMIT, 5),
        }
    )


def monitors_to_json(monitors: list[DepartureMonitor] | Any) -> str:
    """Serialize monitor options for the options flow text field."""
    if isinstance(monitors, str):
        parse_monitors(monitors)
        return monitors
    parsed_monitors = parse_monitors(monitors)
    return json.dumps(
        [monitor_to_option(monitor) for monitor in parsed_monitors],
        indent=2,
    )


def normalize_monitors_option(value: str) -> list[dict[str, Any]]:
    """Validate and normalize the options-flow monitor payload."""
    monitors = parse_monitors(value)
    return [monitor_to_option(monitor) for monitor in monitors]
