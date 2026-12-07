"""Normalized STIB-MIVB domain models."""

from __future__ import annotations

import string
from datetime import datetime
from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field, field_validator


class _DomainModel(BaseModel):
    """Base model for normalized integration data."""

    model_config = ConfigDict(frozen=True)


class TransportMode(StrEnum):
    """Transport modes exposed by the STIB timetable."""

    BUS = "bus"
    TRAM = "tram"
    METRO = "metro"


class LineMetadata(_DomainModel):
    """Public line name and transport mode from the timetable."""

    name: str | None = None
    mode: TransportMode | None = None


class Stop(_DomainModel):
    """STIB-MIVB stop details."""

    stop_id: str
    name: str | None
    latitude: float | None
    longitude: float | None


class LinePoint(_DomainModel):
    """A stop on a line sequence."""

    stop_id: str
    order: int | None


class StopsByLine(_DomainModel):
    """STIB-MIVB stops for a given line and direction."""

    line_id: str | None
    direction: str | None
    destination: str | None
    points: list[LinePoint]


class WaitingTime(_DomainModel):
    """Next vehicle departure for a stop."""

    stop_id: str | None
    stop_name: str | None
    line_id: str | None
    destination: str | None
    minutes: int | None
    expected_arrival: datetime | None


class DepartureMonitor(_DomainModel):
    """Configured waiting-time monitor."""

    monitor_id: str
    name: str
    stop_id: str
    line_id: str | None = None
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


def realtime_stop_id(stop_id: str) -> str:
    """Return the stop ID shape used by the real-time waiting-times feed."""
    normalized = stop_id.rstrip(string.ascii_uppercase)
    return normalized or stop_id
