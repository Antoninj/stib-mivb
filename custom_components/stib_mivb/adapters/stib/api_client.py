"""Belgian Mobility dataset client for STIB-MIVB."""

from __future__ import annotations

import csv
import io
import logging
from collections.abc import Callable
from enum import StrEnum
from time import monotonic
from typing import Annotated, Any, TypedDict
from zipfile import ZipFile

import httpx2
from pydantic import Field, Json, TypeAdapter, ValidationError

from ...domain.datasets import DatasetPage
from ...domain.models import LineMetadata, Stop, StopsByLine, TransportMode, WaitingTime
from ...ports import TransitGateway
from .parsers import parse_stops, parse_stops_by_line, parse_waiting_times

DEFAULT_BASE_URL = (
    "https://api-management-opendata-production.azure-api.net/api/datasets/stibmivb"
)
TIMEOUT = 10
GTFS_URL = "https://opendata-discovery-gtfs-static.api.production.belgianmobility.io/api/gtfs/feed/stibmivb/static"
GTFS_ROUTE_TYPES = {0: TransportMode.TRAM, 1: TransportMode.METRO, 3: TransportMode.BUS}

_LOGGER: logging.Logger = logging.getLogger(__package__)


class _DatasetEnvelope(TypedDict):
    results: list[Any] | Json[list[Any]]
    total_count: Annotated[int, Field(ge=0)]


_DATASET_ENVELOPE = TypeAdapter(_DatasetEnvelope)


class Dataset(StrEnum):
    """Known STIB-MIVB Belgian Mobility datasets."""

    WAITING_TIMES = "rt/WaitingTimes"
    TRAVELLERS_INFORMATION = "rt/TravellersInformation"
    STOP_DETAILS = "static/StopDetails"
    STOPS_BY_LINE = "static/stopsByLine"
    SHAPE_FILES = "static/shape-files"


class StibMivbApiError(Exception):
    """Base error for STIB-MIVB API failures."""


class StibMivbAuthError(StibMivbApiError):
    """Raised when the API key is rejected."""


class StibMivbRateLimitError(StibMivbApiError):
    """Raised when the API rate limit or quota is exhausted."""


class StibMivbApiClient(TransitGateway):
    """Client for STIB-MIVB datasets exposed by Belgian Mobility."""

    def __init__(
        self,
        api_key: str,
        base_url: str = DEFAULT_BASE_URL,
        transport: httpx2.AsyncBaseTransport | None = None,
        client: httpx2.AsyncClient | None = None,
    ) -> None:
        self._base_url = base_url.rstrip("/")
        self._headers = {
            "Accept": "application/json",
            "bmc-partner-key": api_key,
        }
        self._client = client or httpx2.AsyncClient(
            timeout=httpx2.Timeout(TIMEOUT),
            transport=transport,
        )

    async def async_get_data(self) -> DatasetPage[WaitingTime]:
        """Fetch the primary waiting-times dataset."""
        return await self.async_get_waiting_times(limit=1)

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
        payload = await self.async_fetch_dataset(
            Dataset.WAITING_TIMES,
            where=_build_waiting_times_where(stop_id, line_id, filters),
            limit=limit,
            offset=offset,
        )
        return _parse_page(payload, parse_waiting_times)

    async def async_get_travellers_information(
        self,
        **kwargs: Any,
    ) -> DatasetPage[dict[str, Any]]:
        """Fetch travellers-information with explicit query parameters."""
        payload = await self.async_fetch_dataset(
            Dataset.TRAVELLERS_INFORMATION, **kwargs
        )
        return DatasetPage(
            results=list(payload["results"]),
            total_count=payload["total_count"],
        )

    async def async_get_stop_details(
        self,
        *,
        stop_id: str | None = None,
        limit: int | None = None,
        offset: int | None = None,
    ) -> DatasetPage[Stop]:
        """Fetch stop-details with explicit query parameters."""
        payload = await self.async_fetch_dataset(
            Dataset.STOP_DETAILS,
            where=_build_where(id=stop_id),
            limit=limit,
            offset=offset,
        )
        return _parse_page(payload, parse_stops)

    async def async_get_stops_by_line(
        self,
        *,
        line_id: str | None = None,
        limit: int | None = None,
        offset: int | None = None,
    ) -> DatasetPage[StopsByLine]:
        """Fetch stops-by-line with explicit query parameters."""
        payload = await self.async_fetch_dataset(
            Dataset.STOPS_BY_LINE,
            where=_build_where(lineid=line_id),
            limit=limit,
            offset=offset,
        )
        return _parse_page(payload, parse_stops_by_line)

    async def async_get_line_metadata(self) -> dict[str, LineMetadata]:
        """Fetch public line names and modes from the STIB GTFS static feed."""
        try:
            response = await self._client.get(GTFS_URL)
            response.raise_for_status()
            with ZipFile(io.BytesIO(response.content)) as archive:
                routes_file = next(
                    name
                    for name in archive.namelist()
                    if name.rsplit("/", 1)[-1] == "routes.txt"
                )
                rows = csv.DictReader(
                    io.TextIOWrapper(archive.open(routes_file), encoding="utf-8-sig")
                )
                lines: dict[str, LineMetadata] = {}
                for row in rows:
                    try:
                        mode = GTFS_ROUTE_TYPES.get(int(row["route_type"]))
                    except KeyError, TypeError, ValueError:
                        mode = None
                    line_id = (row.get("route_short_name") or "").strip()
                    if line_id:
                        lines[line_id] = LineMetadata(
                            name=(row.get("route_long_name") or "").strip() or None,
                            mode=mode,
                        )
                return lines
        except (httpx2.HTTPError, OSError, StopIteration, KeyError, ValueError) as err:
            raise StibMivbApiError("Unable to load STIB GTFS line metadata.") from err

    async def async_get_shape_files(self) -> DatasetPage[dict[str, Any]]:
        """Fetch shape-files metadata."""
        payload = await self.async_fetch_dataset(Dataset.SHAPE_FILES)
        return DatasetPage(
            results=list(payload["results"]),
            total_count=payload["total_count"],
        )

    async def async_fetch_dataset(
        self,
        dataset: Dataset,
        *,
        select: str | None = None,
        where: str | None = None,
        group_by: str | None = None,
        order_by: str | None = None,
        limit: int | None = None,
        offset: int | None = None,
    ) -> dict[str, Any]:
        """Fetch a dataset using the common Belgian Mobility query API."""
        params = {
            key: value
            for key, value in {
                "select": select,
                "where": where,
                "group_by": group_by,
                "order_by": order_by,
                "limit": limit,
                "offset": offset,
            }.items()
            if value is not None
        }
        return await self._request_json(f"{self._base_url}/{dataset.value}/", params)

    async def _request_json(
        self,
        url: str,
        params: dict[str, Any],
    ) -> dict[str, Any]:
        started = monotonic()
        _LOGGER.debug(
            "Requesting STIB-MIVB dataset %s with query fields %s", url, sorted(params)
        )
        try:
            response = await self._client.get(
                url,
                params=params,
                headers=self._headers,
            )
            if response.status_code == 429 or (
                response.status_code == 403 and _is_quota_response(response)
            ):
                raise StibMivbRateLimitError("The STIB-MIVB API quota was exceeded.")
            if response.status_code in (401, 403):
                raise StibMivbAuthError("The provided API key was rejected.")

            response.raise_for_status()
            data = response.json()
        except StibMivbApiError:
            raise
        except httpx2.TimeoutException as exception:
            _LOGGER.error("Timeout fetching information from %s - %s", url, exception)
            raise StibMivbApiError("Timeout fetching information.") from exception
        except httpx2.HTTPError as exception:
            _LOGGER.error("Error fetching information from %s - %s", url, exception)
            raise StibMivbApiError("Error fetching information.") from exception
        except (KeyError, TypeError, ValueError) as exception:
            _LOGGER.error("Error parsing information from %s - %s", url, exception)
            raise StibMivbApiError("Error parsing API response.") from exception

        if not isinstance(data, dict):
            raise StibMivbApiError("Unexpected API response.")
        try:
            envelope = _DATASET_ENVELOPE.validate_python(data)
        except ValidationError as exception:
            raise StibMivbApiError("Unexpected dataset response.") from exception

        _LOGGER.debug(
            "Received %d of %d STIB-MIVB records from %s in %.2f seconds",
            len(envelope["results"]),
            envelope["total_count"],
            url,
            monotonic() - started,
        )
        return {**data, **envelope}


def _is_quota_response(response: httpx2.Response) -> bool:
    """Recognize a quota-related forbidden response from the gateway."""
    body = response.text.casefold()
    return "Retry-After" in response.headers or any(
        phrase in body
        for phrase in (
            "quota exceeded",
            "quota is exceeded",
            "call volume quota",
            "rate limit",
            "too many requests",
        )
    )


def _parse_page[T](
    payload: dict[str, Any],
    parse_results: Callable[[dict[str, Any]], list[T]],
) -> DatasetPage[T]:
    try:
        results = parse_results(payload)
    except ValidationError as exception:
        raise StibMivbApiError("Error parsing dataset records.") from exception
    return DatasetPage(results=results, total_count=payload["total_count"])


def _build_where(**filters_by_field: str | None) -> str | None:
    filters = []
    for field, value in filters_by_field.items():
        if value:
            filters.append(f"{field}={_quote_value(value)}")
    return " AND ".join(filters) if filters else None


def _build_waiting_times_where(
    stop_id: str | None,
    line_id: str | None,
    filters: list[tuple[str, str | None]] | None,
) -> str | None:
    if not filters:
        return _build_where(pointid=stop_id, lineid=line_id)

    clauses = [
        _build_where(pointid=filter_stop_id, lineid=filter_line_id)
        for filter_stop_id, filter_line_id in dict.fromkeys(filters)
    ]
    return " OR ".join(f"({clause})" for clause in clauses if clause)


def _quote_value(value: str) -> str:
    if value.isdigit():
        return value
    escaped_value = value.replace('"', '\\"')
    return f'"{escaped_value}"'


__all__ = [
    "DEFAULT_BASE_URL",
    "Dataset",
    "StibMivbApiClient",
    "StibMivbApiError",
    "StibMivbAuthError",
    "StibMivbRateLimitError",
]
