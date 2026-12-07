"""Outbound port for STIB-MIVB dataset access."""

from __future__ import annotations

from typing import Any, Protocol

from ..domain.datasets import DatasetPage
from ..domain.models import LineMetadata, Stop, StopsByLine, WaitingTime


class TransitGateway(Protocol):
    """Gateway for loading STIB-MIVB datasets."""

    async def async_get_data(self) -> DatasetPage[WaitingTime]:
        """Fetch the primary waiting-times dataset."""

    async def async_get_waiting_times(
        self,
        *,
        stop_id: str | None = None,
        line_id: str | None = None,
        filters: list[tuple[str, str | None]] | None = None,
        limit: int | None = None,
        offset: int | None = None,
    ) -> DatasetPage[WaitingTime]:
        """Fetch waiting-times with explicit query parameters."""

    async def async_get_travellers_information(
        self,
        **kwargs: Any,
    ) -> DatasetPage[dict[str, Any]]:
        """Fetch travellers-information with explicit query parameters."""

    async def async_get_stop_details(
        self,
        *,
        stop_id: str | None = None,
        limit: int | None = None,
        offset: int | None = None,
    ) -> DatasetPage[Stop]:
        """Fetch stop-details with explicit query parameters."""

    async def async_get_stops_by_line(
        self,
        *,
        line_id: str | None = None,
        limit: int | None = None,
        offset: int | None = None,
    ) -> DatasetPage[StopsByLine]:
        """Fetch stops-by-line with explicit query parameters."""

    async def async_get_line_metadata(self) -> dict[str, LineMetadata]:
        """Fetch timetable metadata indexed by public line number."""

    async def async_get_shape_files(self) -> DatasetPage[dict[str, Any]]:
        """Fetch shape-files metadata."""
