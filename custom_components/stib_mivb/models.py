"""Domain models and parsers for STIB-MIVB datasets."""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any


@dataclass(frozen=True, slots=True)
class Stop:
    """STIB-MIVB stop details."""

    stop_id: str
    name: str | None
    latitude: float | None
    longitude: float | None

    def as_dict(self) -> dict[str, str | float | None]:
        """Return a JSON-serializable representation."""
        return {
            "stop_id": self.stop_id,
            "name": self.name,
            "latitude": self.latitude,
            "longitude": self.longitude,
        }


@dataclass(frozen=True, slots=True)
class LinePoint:
    """A stop on a line sequence."""

    stop_id: str
    order: int | None

    def as_dict(self) -> dict[str, str | int | None]:
        """Return a JSON-serializable representation."""
        return {
            "stop_id": self.stop_id,
            "order": self.order,
        }


@dataclass(frozen=True, slots=True)
class StopsByLine:
    """STIB-MIVB stops for a given line and direction."""

    line_id: str | None
    direction: str | None
    destination: str | None
    points: list[LinePoint]

    def as_dict(self) -> dict[str, str | list[dict[str, str | int | None]] | None]:
        """Return a JSON-serializable representation."""
        return {
            "line_id": self.line_id,
            "direction": self.direction,
            "destination": self.destination,
            "points": [point.as_dict() for point in self.points],
        }


@dataclass(frozen=True, slots=True)
class WaitingTime:
    """Next vehicle departure for a stop."""

    stop_id: str | None
    stop_name: str | None
    line_id: str | None
    destination: str | None
    minutes: int | None
    expected_arrival: datetime | None

    def as_dict(self) -> dict[str, str | int | None]:
        """Return a JSON-serializable representation."""
        return {
            "stop_id": self.stop_id,
            "stop_name": self.stop_name,
            "line_id": self.line_id,
            "destination": self.destination,
            "minutes": self.minutes,
            "expected_arrival": self.expected_arrival.isoformat()
            if self.expected_arrival
            else None,
        }


def parse_stops(payload: dict[str, Any]) -> list[Stop]:
    """Parse a stop-details dataset response into typed stops."""
    results = payload.get("results", [])
    if not isinstance(results, list):
        return []

    stops: list[Stop] = []
    for item in results:
        if not isinstance(item, dict):
            continue

        stop_id = _get_text(item, "id", "stop_id", "stopId")
        if stop_id is None:
            continue

        coordinates = _get_mapping(item, "gpscoordinates", "gpsCoordinates")
        stops.append(
            Stop(
                stop_id=stop_id,
                name=_get_text(item, "name", "stop_name", "stopName"),
                latitude=_get_float(coordinates, "latitude", "lat"),
                longitude=_get_float(coordinates, "longitude", "lon", "lng"),
            )
        )

    return stops


def parse_stops_by_line(payload: dict[str, Any]) -> list[StopsByLine]:
    """Parse stops-by-line dataset responses into typed line sequences."""
    results = payload.get("results", [])
    if not isinstance(results, list):
        return []

    line_stops: list[StopsByLine] = []
    for item in results:
        if not isinstance(item, dict):
            continue

        points = _get_sequence(item, "points", "point")
        parsed_points: list[LinePoint] = []
        for point in points:
            if not isinstance(point, dict):
                continue

            stop_id = _get_text(point, "id", "stop_id", "stopId")
            if stop_id is None:
                continue

            parsed_points.append(
                LinePoint(
                    stop_id=stop_id,
                    order=_get_int(point, "order"),
                )
            )

        if not parsed_points:
            continue

        line_stops.append(
            StopsByLine(
                line_id=_get_text(item, "lineid", "lineId", "line_id"),
                direction=_get_text(item, "direction"),
                destination=_get_text(item, "destination", "destinationName"),
                points=parsed_points,
            )
        )

    return line_stops


def parse_waiting_times(payload: dict[str, Any]) -> list[WaitingTime]:
    """Parse a waiting-times dataset response into typed departures."""
    results = payload.get("results", [])
    if not isinstance(results, list):
        return []

    waiting_times: list[WaitingTime] = []
    for item in results:
        if not isinstance(item, dict):
            continue

        passtimes = _get_sequence(item, "passingtimes", "passingTimes")
        if passtimes:
            waiting_times.extend(_parse_passtimes(item, passtimes))
            continue

        waiting_times.append(
            WaitingTime(
                stop_id=_get_text(item, "pointid", "pointId", "stop_id", "stopId"),
                stop_name=_get_text(item, "stop_name", "stopName"),
                line_id=_get_text(item, "lineid", "lineId", "line_id"),
                destination=_get_text(item, "destination", "destinationName"),
                minutes=_get_int(item, "waiting_time", "waitingTime", "message"),
                expected_arrival=_get_datetime(
                    item,
                    "expected_arrival",
                    "expectedArrival",
                    "expectedArrivalTime",
                    "arrivalTime",
                ),
            )
        )

    return sorted(
        waiting_times,
        key=lambda waiting_time: (
            waiting_time.minutes is None,
            waiting_time.minutes if waiting_time.minutes is not None else 0,
        ),
    )


def _parse_passtimes(
    item: dict[str, Any],
    passtimes: list[Any],
) -> list[WaitingTime]:
    waiting_times: list[WaitingTime] = []
    for passtime in passtimes:
        if not isinstance(passtime, dict):
            continue

        expected_arrival = _get_datetime(
            passtime,
            "expectedArrivalTime",
            "expectedArrival",
            "arrivalTime",
        )
        waiting_times.append(
            WaitingTime(
                stop_id=_get_text(item, "pointid", "pointId", "stop_id", "stopId"),
                stop_name=_get_text(item, "stop_name", "stopName"),
                line_id=_get_text(passtime, "lineId", "lineid", "line_id")
                or _get_text(item, "lineid", "lineId", "line_id"),
                destination=_get_text(passtime, "destination", "destinationName")
                or _get_text(item, "destination", "destinationName"),
                minutes=_get_int(passtime, "message", "waiting_time", "waitingTime")
                or _minutes_until(expected_arrival),
                expected_arrival=expected_arrival,
            )
        )
    return waiting_times


def _get_text(data: dict[str, Any], *keys: str) -> str | None:
    for key in keys:
        value = data.get(key)
        if isinstance(value, str) and value.strip().startswith("{"):
            value = _decode_json(value)
        if isinstance(value, dict):
            value = _get_localized_text(value)
        if value is None:
            continue
        text = str(value).strip()
        if text:
            return text
    return None


def _get_float(data: dict[str, Any], *keys: str) -> float | None:
    for key in keys:
        value = data.get(key)
        if isinstance(value, int | float):
            return float(value)
        if isinstance(value, str):
            try:
                return float(value)
            except ValueError:
                continue
    return None


def _get_int(data: dict[str, Any], *keys: str) -> int | None:
    for key in keys:
        value = data.get(key)
        if isinstance(value, int):
            return value
        if isinstance(value, str) and value.strip().isdigit():
            return int(value)
    return None


def _get_datetime(data: dict[str, Any], *keys: str) -> datetime | None:
    for key in keys:
        value = data.get(key)
        if isinstance(value, datetime):
            return value
        if not isinstance(value, str):
            continue
        try:
            return datetime.fromisoformat(value.replace("Z", "+00:00"))
        except ValueError:
            continue
    return None


def _get_sequence(data: dict[str, Any], *keys: str) -> list[Any]:
    for key in keys:
        value = data.get(key)
        if isinstance(value, list):
            return value
        if isinstance(value, str):
            parsed = _decode_json(value)
            if isinstance(parsed, list):
                return parsed
    return []


def _get_mapping(data: dict[str, Any], *keys: str) -> dict[str, Any]:
    for key in keys:
        value = data.get(key)
        if isinstance(value, dict):
            return value
        if isinstance(value, str):
            parsed = _decode_json(value)
            if isinstance(parsed, dict):
                return parsed
    return {}


def _decode_json(value: str) -> Any:
    try:
        return json.loads(value)
    except ValueError:
        return value


def _get_localized_text(data: dict[str, Any]) -> str | None:
    for key in ("fr", "nl", "en", "de"):
        value = data.get(key)
        if isinstance(value, str) and value.strip():
            return value.strip()
    return None


def _minutes_until(value: datetime | None) -> int | None:
    if value is None:
        return None

    if value.tzinfo is None:
        value = value.replace(tzinfo=UTC)

    seconds = (value - datetime.now(UTC)).total_seconds()
    return max(0, round(seconds / 60))
