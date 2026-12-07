"""Discovery use cases for setup flows."""

from __future__ import annotations

from dataclasses import dataclass

from ..domain.datasets import DatasetPage
from ..domain.models import (
    LineMetadata,
    Stop,
    StopsByLine,
    TransportMode,
    realtime_stop_id,
)
from ..ports import TransitGateway

STATIC_DATA_LIMIT = 1000


@dataclass(frozen=True)
class LineChoice:
    """A selectable STIB-MIVB line."""

    line_id: str
    label: str
    mode: TransportMode | None = None


@dataclass(frozen=True)
class DirectionChoice:
    """A selectable line direction/destination."""

    key: str
    line_id: str
    direction: str | None
    destination: str | None
    mode: TransportMode | None = None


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
        line_metadata: dict[str, LineMetadata] | None = None,
    ) -> None:
        self._directions_by_line = directions_by_line
        self._stops_by_direction = stops_by_direction
        stop_choices: dict[str, StopChoice] = {}
        self._directions_by_stop: dict[str, list[DirectionChoice]] = {}
        for directions in directions_by_line.values():
            for direction in directions:
                for stop in stops_by_direction[direction.key]:
                    stop_choices.setdefault(stop.stop_id, stop)
                    serving = self._directions_by_stop.setdefault(stop.stop_id, [])
                    if direction not in serving:
                        serving.append(direction)
        self.stops = dict(
            sorted(
                stop_choices.items(),
                key=lambda item: (item[1].name is None, item[1].label.casefold()),
            )
        )
        line_metadata = line_metadata or {}
        self.lines = []
        for line_id in sorted(directions_by_line, key=_natural_sort_key):
            metadata = _find_line_metadata(line_id, line_metadata)
            label = f"{transport_mode_symbol(metadata.mode)} {line_id}".strip()
            if metadata.name:
                label = f"{label} · {metadata.name}"
            self.lines.append(LineChoice(line_id, label, metadata.mode))

    def directions_for_line(self, line_id: str) -> list[DirectionChoice]:
        """Return selectable directions for a line."""
        return self._directions_by_line.get(line_id, [])

    def stops_for_direction(self, direction_key: str) -> list[StopChoice]:
        """Return selectable stops for a direction."""
        return self._stops_by_direction.get(direction_key, [])

    def directions_for_stop(self, stop_id: str) -> list[DirectionChoice]:
        """Return the line and direction choices serving a stop."""
        return self._directions_by_stop.get(stop_id, [])


async def async_get_discovery_data(api: TransitGateway) -> StibMivbDiscoveryData:
    """Fetch static datasets and build setup choices."""
    line_payload = await api.async_get_stops_by_line(limit=STATIC_DATA_LIMIT)
    stop_payload = await _async_fetch_all_stop_details(api)
    try:
        line_metadata = await api.async_get_line_metadata()
    except Exception:
        line_metadata = {}
    return build_discovery_data(
        line_payload.results, stop_payload.results, line_metadata=line_metadata
    )


async def query_stop_details(
    gateway: TransitGateway,
    *,
    stop_id: str | None,
    name: str | None,
    limit: int,
) -> DatasetPage[Stop]:
    """Query stop details for an ad hoc request."""
    page = await gateway.async_get_stop_details(stop_id=stop_id, limit=limit)
    stops = [stop for stop in page.results if _matches_name(stop.name, name)]
    return DatasetPage(results=stops[:limit], total_count=page.total_count)


async def query_stops_by_line(
    gateway: TransitGateway,
    *,
    line_id: str,
    direction: str | None,
    destination: str | None,
    limit: int,
) -> DatasetPage[StopsByLine]:
    """Query line sequences for an ad hoc request."""
    page = await gateway.async_get_stops_by_line(
        line_id=line_id,
        limit=limit,
    )
    line_sequences = [
        line_sequence
        for line_sequence in page.results
        if _matches_text(line_sequence.direction, direction)
        and _matches_text(line_sequence.destination, destination)
    ]
    return DatasetPage(results=line_sequences[:limit], total_count=page.total_count)


async def _async_fetch_all_stop_details(api: TransitGateway) -> DatasetPage[Stop]:
    """Fetch all stop details with pagination."""
    offset = 0
    results: list[Stop] = []
    total_count = 0
    while True:
        payload = await api.async_get_stop_details(
            limit=STATIC_DATA_LIMIT,
            offset=offset,
        )
        results.extend(payload.results)
        total_count = payload.total_count or len(results)
        if len(results) >= total_count or not payload.results:
            break
        offset += STATIC_DATA_LIMIT

    return DatasetPage(results=results, total_count=total_count)


def build_discovery_data(
    line_sequences: list[StopsByLine],
    stops: list[Stop],
    *,
    line_metadata: dict[str, LineMetadata] | None = None,
) -> StibMivbDiscoveryData:
    """Build setup choices from parsed static datasets."""
    line_metadata = line_metadata or {}
    stop_names = {stop.stop_id: stop.name for stop in stops if stop.name}
    names_by_base_id: dict[str, set[str]] = {}
    for stop_id, name in stop_names.items():
        names_by_base_id.setdefault(realtime_stop_id(stop_id), set()).add(name)
    unambiguous_names = {
        stop_id: next(iter(names))
        for stop_id, names in names_by_base_id.items()
        if len(names) == 1
    }
    directions_by_line: dict[str, list[DirectionChoice]] = {}
    stops_by_direction: dict[str, list[StopChoice]] = {}

    for sequence in line_sequences:
        if not sequence.line_id or not sequence.points:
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
            mode=_find_line_metadata(sequence.line_id, line_metadata).mode,
        )
        if direction not in directions_by_line.setdefault(sequence.line_id, []):
            directions_by_line[sequence.line_id].append(direction)

        stops_by_direction[key] = [
            StopChoice(
                stop_id=point.stop_id,
                name=stop_names.get(point.stop_id)
                or unambiguous_names.get(realtime_stop_id(point.stop_id)),
                order=point.order,
            )
            for point in sorted(
                sequence.points,
                key=lambda point: point.order if point.order is not None else 0,
            )
        ]

    for directions in directions_by_line.values():
        directions.sort(key=lambda item: _direction_label(item).casefold())

    return StibMivbDiscoveryData(directions_by_line, stops_by_direction, line_metadata)


def _direction_key(
    line_id: str,
    direction: str | None,
    destination: str | None,
) -> str:
    return f"{line_id}|{direction or ''}|{destination or ''}"


def _find_line_metadata(
    line_id: str, metadata: dict[str, LineMetadata]
) -> LineMetadata:
    line = metadata.get(line_id)
    if line is None and line_id.startswith(("T", "M", "N")):
        line = metadata.get(line_id[1:])
    return line if line is not None else LineMetadata()


def transport_mode_symbol(mode: TransportMode | None) -> str:
    """Return a visual cue for a known transport mode."""
    if mode is None:
        return ""
    return {
        TransportMode.BUS: "🚌",
        TransportMode.TRAM: "🚊",
        TransportMode.METRO: "🚇",
    }[mode]


def _direction_label(direction: DirectionChoice) -> str:
    parts = [value for value in (direction.destination, direction.direction) if value]
    label = " - ".join(parts) if parts else direction.line_id
    return f"{transport_mode_symbol(direction.mode)} {label}".strip()


def direction_label(direction: DirectionChoice) -> str:
    """Return a user-facing direction label."""
    return _direction_label(direction)


def _matches_name(value: str | None, needle: str | None) -> bool:
    if not needle:
        return True
    return bool(value and needle.casefold() in value.casefold())


def _matches_text(value: str | None, needle: str | None) -> bool:
    if not needle:
        return True
    return bool(value and needle.casefold() in value.casefold())


def _natural_sort_key(value: str) -> tuple[int, int | str]:
    if value.isdigit():
        return (0, int(value))
    return (1, value.casefold())
