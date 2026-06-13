"""Build setup choices from STIB-MIVB static datasets."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from .api import StibMivbApiClient
from .models import Stop
from .parsers import parse_stops, parse_stops_by_line

STATIC_DATA_LIMIT = 1000


@dataclass(frozen=True)
class LineChoice:
    """A selectable STIB-MIVB line."""

    line_id: str
    label: str


@dataclass(frozen=True)
class DirectionChoice:
    """A selectable line direction/destination."""

    key: str
    line_id: str
    direction: str | None
    destination: str | None


@dataclass(frozen=True)
class StopChoice:
    """A selectable stop for a line direction."""

    stop_id: str
    name: str | None
    order: int | None

    @property
    def label(self) -> str:
        """Return a user-facing stop label."""
        if self.name:
            return f"{self.name} ({self.stop_id})"
        return self.stop_id


class StibMivbDiscoveryData:
    """Static lookup data used by config and options flows."""

    def __init__(
        self,
        directions_by_line: dict[str, list[DirectionChoice]],
        stops_by_direction: dict[str, list[StopChoice]],
    ) -> None:
        self._directions_by_line = directions_by_line
        self._stops_by_direction = stops_by_direction
        self.lines = [
            LineChoice(line_id=line_id, label=line_id)
            for line_id in sorted(
                directions_by_line,
                key=_natural_sort_key,
            )
        ]

    def directions_for_line(self, line_id: str) -> list[DirectionChoice]:
        """Return selectable directions for a line."""
        return self._directions_by_line.get(line_id, [])

    def stops_for_direction(self, direction_key: str) -> list[StopChoice]:
        """Return selectable stops for a direction."""
        return self._stops_by_direction.get(direction_key, [])

    def direction_by_key(self, direction_key: str) -> DirectionChoice | None:
        """Return a direction by key."""
        for directions in self._directions_by_line.values():
            for direction in directions:
                if direction.key == direction_key:
                    return direction
        return None


async def async_get_discovery_data(api: StibMivbApiClient) -> StibMivbDiscoveryData:
    """Fetch static datasets and build setup choices."""
    line_payload = await api.async_get_stops_by_line(limit=STATIC_DATA_LIMIT)
    stop_payload = await _async_fetch_all_stop_details(api)
    return build_discovery_data(
        parse_stops_by_line(line_payload),
        parse_stops(stop_payload),
    )


async def _async_fetch_all_stop_details(api: StibMivbApiClient) -> dict[str, Any]:
    """Fetch all stop details with pagination."""
    offset = 0
    results: list[dict[str, Any]] = []
    total_count = 0
    while True:
        payload = await api.async_get_stop_details(
            limit=STATIC_DATA_LIMIT,
            offset=offset,
        )
        page_results = payload.get("results", [])
        if not isinstance(page_results, list):
            page_results = []
        results.extend(page_results)
        total_count = int(payload.get("total_count", len(results)))
        if len(results) >= total_count or not page_results:
            break
        offset += STATIC_DATA_LIMIT

    return {"results": results, "total_count": total_count}


def build_discovery_data(line_sequences, stops: list[Stop]) -> StibMivbDiscoveryData:
    """Build setup choices from parsed static datasets."""
    stop_names = {stop.stop_id: stop.name for stop in stops}
    directions_by_line: dict[str, list[DirectionChoice]] = {}
    stops_by_direction: dict[str, list[StopChoice]] = {}

    for sequence in line_sequences:
        if not sequence.line_id:
            continue

        key = _direction_key(
            sequence.line_id,
            sequence.direction,
            sequence.destination,
        )
        direction = DirectionChoice(
            key=key,
            line_id=sequence.line_id,
            direction=sequence.direction,
            destination=sequence.destination,
        )
        if direction not in directions_by_line.setdefault(sequence.line_id, []):
            directions_by_line[sequence.line_id].append(direction)

        stops_by_direction[key] = [
            StopChoice(
                stop_id=point.stop_id,
                name=stop_names.get(point.stop_id),
                order=point.order,
            )
            for point in sorted(
                sequence.points,
                key=lambda point: point.order if point.order is not None else 0,
            )
        ]

    for directions in directions_by_line.values():
        directions.sort(key=lambda item: _direction_label(item).casefold())

    return StibMivbDiscoveryData(directions_by_line, stops_by_direction)


def _direction_key(
    line_id: str,
    direction: str | None,
    destination: str | None,
) -> str:
    return f"{line_id}|{direction or ''}|{destination or ''}"


def _direction_label(direction: DirectionChoice) -> str:
    parts = [value for value in (direction.destination, direction.direction) if value]
    return " - ".join(parts) if parts else direction.line_id


def direction_label(direction: DirectionChoice) -> str:
    """Return a user-facing direction label."""
    return _direction_label(direction)


def _natural_sort_key(value: str) -> tuple[int, int | str]:
    if value.isdigit():
        return (0, int(value))
    return (1, value.casefold())
