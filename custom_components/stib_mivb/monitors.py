"""Departure monitor option helpers."""

from __future__ import annotations

import json
import string
from typing import Any

from homeassistant.config_entries import ConfigEntry
from pydantic import Field, field_validator

from .const import (
    CONF_DESTINATION,
    CONF_LIMIT,
    CONF_LINE_ID,
    CONF_MONITOR_ID,
    CONF_MONITORS,
    CONF_NAME,
    CONF_STOP_ID,
)
from .models import _DomainModel


class DepartureMonitor(_DomainModel):
    """Configured waiting-time monitor."""

    monitor_id: str = Field(alias=CONF_MONITOR_ID)
    name: str
    stop_id: str = Field(alias=CONF_STOP_ID)
    line_id: str | None = Field(default=None, alias=CONF_LINE_ID)
    destination: str | None = None
    limit: int = Field(default=5, ge=1, le=50)

    @field_validator("monitor_id", "name", "stop_id")
    @classmethod
    def _not_blank(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Value cannot be blank")
        return value

    @field_validator("line_id", "destination")
    @classmethod
    def _blank_to_none(cls, value: str | None) -> str | None:
        if value is None:
            return None
        value = value.strip()
        return value or None


def monitors_from_entry(entry: ConfigEntry) -> list[DepartureMonitor]:
    """Return configured departure monitors for a config entry."""
    return parse_monitors(entry.options.get(CONF_MONITORS, []))


def realtime_stop_id(stop_id: str) -> str:
    """Return the stop ID shape used by the real-time waiting-times feed."""
    normalized = stop_id.rstrip(string.ascii_uppercase)
    return normalized or stop_id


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

    return [DepartureMonitor.model_validate(item) for item in value]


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


__all__ = [
    "DepartureMonitor",
    "monitor_to_option",
    "monitors_from_entry",
    "monitors_to_json",
    "normalize_monitors_option",
    "parse_monitors",
    "realtime_stop_id",
]
