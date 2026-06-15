"""Waiting-time query helpers."""

from __future__ import annotations

from ..domain.datasets import DatasetPage
from ..domain.models import DepartureMonitor, WaitingTime, realtime_stop_id
from ..ports import TransitGateway


async def load_monitor_waiting_times(
    gateway: TransitGateway,
    monitors: list[DepartureMonitor],
) -> list[WaitingTime]:
    """Load and combine waiting times for the configured monitors."""
    if not monitors:
        return (await gateway.async_get_data()).results

    waiting_times: list[WaitingTime] = []
    for monitor in monitors:
        page = await gateway.async_get_waiting_times(
            stop_id=realtime_stop_id(monitor.stop_id),
            line_id=monitor.line_id,
            limit=monitor.limit,
        )
        waiting_times.extend(
            filter_by_destination(page.results, monitor.destination)[: monitor.limit]
        )
    return sort_by_arrival(waiting_times)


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
    filtered_departures = [
        departure
        for departure in departures
        if departure.destination
        and destination.casefold() in departure.destination.casefold()
    ]
    return filtered_departures or departures


def sort_by_arrival(departures: list[WaitingTime]) -> list[WaitingTime]:
    """Sort departures by next arrival."""
    return sorted(
        departures,
        key=lambda waiting_time: (
            waiting_time.minutes is None,
            waiting_time.minutes if waiting_time.minutes is not None else 0,
        ),
    )
