"""Belgian Mobility dataset client for STIB-MIVB."""

from __future__ import annotations

import logging
from enum import StrEnum
from typing import Any

import httpx

DEFAULT_BASE_URL = (
    "https://api-management-opendata-production.azure-api.net/api/datasets/stibmivb"
)
TIMEOUT = 10

_LOGGER: logging.Logger = logging.getLogger(__package__)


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


class StibMivbApiClient:
    """Client for STIB-MIVB datasets exposed by Belgian Mobility."""

    def __init__(
        self,
        api_key: str,
        base_url: str = DEFAULT_BASE_URL,
        transport: httpx.AsyncBaseTransport | None = None,
        client: httpx.AsyncClient | None = None,
    ) -> None:
        self._base_url = base_url.rstrip("/")
        self._headers = {
            "Accept": "application/json",
            "bmc-partner-key": api_key,
        }
        self._client = client or httpx.AsyncClient(
            timeout=httpx.Timeout(TIMEOUT),
            transport=transport,
        )

    async def async_get_data(self) -> dict[str, Any]:
        """Fetch the primary waiting-times dataset."""
        return await self.async_get_waiting_times(limit=1)

    async def async_get_waiting_times(
        self,
        **kwargs: Any,
    ) -> dict[str, Any]:
        """Fetch waiting-times with explicit query parameters."""
        return await self.async_fetch_dataset(Dataset.WAITING_TIMES, **kwargs)

    async def async_get_travellers_information(
        self,
        **kwargs: Any,
    ) -> dict[str, Any]:
        """Fetch travellers-information with explicit query parameters."""
        return await self.async_fetch_dataset(
            Dataset.TRAVELLERS_INFORMATION,
            **kwargs,
        )

    async def async_get_stop_details(self, **kwargs: Any) -> dict[str, Any]:
        """Fetch stop-details with explicit query parameters."""
        return await self.async_fetch_dataset(Dataset.STOP_DETAILS, **kwargs)

    async def async_get_stops_by_line(self, **kwargs: Any) -> dict[str, Any]:
        """Fetch stops-by-line with explicit query parameters."""
        return await self.async_fetch_dataset(Dataset.STOPS_BY_LINE, **kwargs)

    async def async_get_shape_files(self) -> dict[str, Any]:
        """Fetch shape-files metadata."""
        return await self.async_fetch_dataset(Dataset.SHAPE_FILES)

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
        try:
            response = await self._client.get(
                url,
                params=params,
                headers=self._headers,
            )
            if response.status_code in (401, 403):
                raise StibMivbAuthError("The provided API key was rejected.")

            response.raise_for_status()
            data = response.json()
        except StibMivbApiError:
            raise
        except httpx.TimeoutException as exception:
            _LOGGER.error("Timeout fetching information from %s - %s", url, exception)
            raise StibMivbApiError("Timeout fetching information.") from exception
        except httpx.HTTPError as exception:
            _LOGGER.error("Error fetching information from %s - %s", url, exception)
            raise StibMivbApiError("Error fetching information.") from exception
        except (KeyError, TypeError, ValueError) as exception:
            _LOGGER.error("Error parsing information from %s - %s", url, exception)
            raise StibMivbApiError("Error parsing API response.") from exception

        if not isinstance(data, dict):
            raise StibMivbApiError("Unexpected API response.")
        if "results" not in data or "total_count" not in data:
            raise StibMivbApiError("Unexpected dataset response.")

        return data


__all__ = [
    "DEFAULT_BASE_URL",
    "Dataset",
    "StibMivbApiClient",
    "StibMivbApiError",
    "StibMivbAuthError",
]
