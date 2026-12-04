"""Waiting-time query helpers."""

from __future__ import annotations

from collections import defaultdict

from ..domain.datasets import DatasetPage
from ..domain.models import DepartureMonitor, WaitingTime, realtime_stop_id
from ..ports import TransitGateway


async def load_monitor_waiting_times(
    gateway: TransitGateway,
    monitors: list[DepartureMonitor],
) -> dict[str, list[WaitingTime]]:
    """Load departures for each monitor, sharing requests for the same stop and line."""
    if not monitors:
        await gateway.async_get_data()
        return {}

    monitors_by_query: dict[tuple[str, str | None], list[DepartureMonitor]] = (
        defaultdict(list)
    )
    for monitor in monitors:
        monitors_by_query[realtime_stop_id(monitor.stop_id), monitor.line_id].append(
            monitor
        )

    departures_by_monitor: dict[str, list[WaitingTime]] = {}
    for (stop_id, line_id), matching_monitors in monitors_by_query.items():
        page = await gateway.async_get_waiting_times(
            stop_id=stop_id,
            line_id=line_id,
            limit=max(monitor.limit for monitor in matching_monitors),
        )
        departures = sort_by_arrival(
            [
                departure
                for departure in page.results
                if departure.stop_id is not None
                and realtime_stop_id(departure.stop_id) == stop_id
                and (line_id is None or departure.line_id == line_id)
            ]
        )
        for monitor in matching_monitors:
            departures_by_monitor[monitor.monitor_id] = filter_by_destination(
                departures, monitor.destination
            )[: monitor.limit]

    return departures_by_monitor


async def query_waiting_times(
    gateway: TransitGateway,
    *,
    stop_id: str | None,
    line_id: str | None,
    destination: str | None,
    limit: int,
) -> DatasetPage[WaitingTime]:
    """Query waiting times for an ad hoc request."""
    page = await gateway.async_get_waiting_times(
        stop_id=stop_id,
        line_id=line_id,
        limit=limit,
    )
    departures = filter_by_destination(page.results, destination)
    return DatasetPage(
        results=sort_by_arrival(departures)[:limit],
        total_count=page.total_count,
    )


def filter_by_destination(
    departures: list[WaitingTime],
    destination: str | None,
) -> list[WaitingTime]:
    """Filter departures by destination when a destination is configured."""
    if not destination:
        return departures
    destination = destination.casefold()
    return [
        departure
        for departure in departures
        if departure.destination and destination in departure.destination.casefold()
    ]


def sort_by_arrival(departures: list[WaitingTime]) -> list[WaitingTime]:
    """Sort departures by next arrival."""
    return sorted(
        departures,
        key=lambda waiting_time: (
            waiting_time.minutes is None,
            waiting_time.minutes if waiting_time.minutes is not None else 0,
        ),
    )
