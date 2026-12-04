"""Convert STIB-MIVB API payloads into normalized domain models."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from ...domain.models import LinePoint, Stop, StopsByLine, WaitingTime
from .payloads import (
    DatasetResponse,
    StopRecord,
    StopsByLineRecord,
    WaitingTimeRecord,
)


def parse_stops(payload: dict[str, Any]) -> list[Stop]:
    """Parse a stop-details dataset response into typed stops."""
    stops: list[Stop] = []
    response = DatasetResponse[StopRecord].model_validate(payload)
    for stop_record in response.results:
        if stop_record.stop_id is None:
            continue

        coordinates = stop_record.coordinates
        stops.append(
            Stop(
                stop_id=stop_record.stop_id,
                name=stop_record.name,
                latitude=coordinates.latitude if coordinates else None,
                longitude=coordinates.longitude if coordinates else None,
            )
        )

    return stops


def parse_stops_by_line(payload: dict[str, Any]) -> list[StopsByLine]:
    """Parse stops-by-line dataset responses into typed line sequences."""
    line_stops: list[StopsByLine] = []
    response = DatasetResponse[StopsByLineRecord].model_validate(payload)
    for line_record in response.results:
        parsed_points = [
            LinePoint(stop_id=point.stop_id, order=point.order)
            for point in line_record.points
            if point.stop_id is not None
        ]

        if not parsed_points:
            continue

        line_stops.append(
            StopsByLine(
                line_id=line_record.line_id,
                direction=line_record.direction,
                destination=line_record.destination,
                points=parsed_points,
            )
        )

    return line_stops


def parse_waiting_times(payload: dict[str, Any]) -> list[WaitingTime]:
    """Parse a waiting-times dataset response into typed departures."""
    waiting_times: list[WaitingTime] = []
    response = DatasetResponse[WaitingTimeRecord].model_validate(payload)
    for waiting_time_record in response.results:
        if waiting_time_record.passing_times:
            waiting_times.extend(_parse_passtimes(waiting_time_record))
            continue

        waiting_times.append(
            WaitingTime(
                stop_id=waiting_time_record.stop_id,
                stop_name=waiting_time_record.stop_name,
                line_id=waiting_time_record.line_id,
                destination=waiting_time_record.destination,
                minutes=waiting_time_record.minutes,
                expected_arrival=waiting_time_record.expected_arrival,
            )
        )

    return sorted(
        waiting_times,
        key=lambda waiting_time: (
            waiting_time.minutes is None,
            waiting_time.minutes if waiting_time.minutes is not None else 0,
        ),
    )


def _parse_passtimes(item: WaitingTimeRecord) -> list[WaitingTime]:
    waiting_times: list[WaitingTime] = []
    for passing_time in item.passing_times:
        minutes = passing_time.minutes
        if minutes is None:
            minutes = _minutes_until(passing_time.expected_arrival)

        waiting_times.append(
            WaitingTime(
                stop_id=item.stop_id,
                stop_name=item.stop_name,
                line_id=passing_time.line_id or item.line_id,
                destination=passing_time.destination or item.destination,
                minutes=minutes,
                expected_arrival=passing_time.expected_arrival,
            )
        )
    return waiting_times


def _minutes_until(value: datetime | None) -> int | None:
    if value is None:
        return None

    if value.tzinfo is None:
        value = value.replace(tzinfo=UTC)

    seconds = (value - datetime.now(UTC)).total_seconds()
    return max(0, round(seconds / 60))
