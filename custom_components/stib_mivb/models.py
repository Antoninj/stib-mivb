"""Normalized STIB-MIVB domain models."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict


class _DomainModel(BaseModel):
    """Base model for normalized integration data."""

    model_config = ConfigDict(frozen=True)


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
