"""Tests for STIB-MIVB api."""

import httpx2
import pytest

from custom_components.stib_mivb.adapters.stib.api_client import (
    StibMivbApiClient,
    StibMivbApiError,
    StibMivbAuthError,
)
from custom_components.stib_mivb.domain.datasets import DatasetPage
from custom_components.stib_mivb.domain.models import Stop, WaitingTime


def _transport(
    responses: dict[str, tuple[int, dict]],
) -> httpx2.MockTransport:
    def _handler(request: httpx2.Request) -> httpx2.Response:
        status_code, body = responses[str(request.url)]
        return httpx2.Response(status_code, json=body)

    return httpx2.MockTransport(_handler)


async def test_api():
    """Test API calls."""
    api = StibMivbApiClient(
        "test_api_key",
        transport=_transport(
            {
                "https://api-management-opendata-production.azure-api.net/api/datasets/stibmivb/rt/WaitingTimes/?limit=1": (
                    200,
                    {
                        "results": [
                            {
                                "pointid": "123",
                                "stop_name": "Central Station",
                                "lineid": "1",
                                "destination": "Stockel",
                                "waiting_time": 5,
                            }
                        ],
                        "total_count": 1,
                    },
                ),
                "https://api-management-opendata-production.azure-api.net/api/datasets/stibmivb/rt/TravellersInformation/": (
                    200,
                    {
                        "results": [{"message": "Service update"}],
                        "total_count": 1,
                    },
                ),
                "https://api-management-opendata-production.azure-api.net/api/datasets/stibmivb/static/StopDetails/": (
                    200,
                    {
                        "results": [{"stop_name": "Central Station", "stop_id": "123"}],
                        "total_count": 1,
                    },
                ),
                "https://api-management-opendata-production.azure-api.net/api/datasets/stibmivb/static/shape-files/": (
                    200,
                    {"results": [{"dataset": "shape-files"}], "total_count": 1},
                ),
            }
        ),
    )

    assert await api.async_get_data() == DatasetPage(
        results=[
            WaitingTime(
                stop_id="123",
                stop_name="Central Station",
                line_id="1",
                destination="Stockel",
                minutes=5,
                expected_arrival=None,
            )
        ],
        total_count=1,
    )
    assert await api.async_get_travellers_information() == DatasetPage(
        results=[{"message": "Service update"}],
        total_count=1,
    )
    assert await api.async_get_stop_details() == DatasetPage(
        results=[
            Stop(
                stop_id="123",
                name="Central Station",
                latitude=None,
                longitude=None,
            )
        ],
        total_count=1,
    )
    assert await api.async_get_shape_files() == DatasetPage(
        results=[{"dataset": "shape-files"}],
        total_count=1,
    )


async def test_api_auth_error():
    """Test auth failures are surfaced explicitly."""
    api = StibMivbApiClient(
        "test_api_key",
        transport=_transport(
            {
                "https://api-management-opendata-production.azure-api.net/api/datasets/stibmivb/rt/WaitingTimes/?limit=1": (
                    401,
                    {"error": "unauthorized"},
                )
            }
        ),
    )

    with pytest.raises(StibMivbAuthError):
        await api.async_get_data()


async def test_api_timeout_error(caplog):
    """Test API timeout handling."""

    async def _handler(request: httpx2.Request) -> httpx2.Response:
        raise httpx2.TimeoutException("timeout", request=request)

    api = StibMivbApiClient("test_api_key", transport=httpx2.MockTransport(_handler))

    with pytest.raises(StibMivbApiError):
        await api.async_get_data()

    assert any(
        "Timeout fetching information" in message
        for _, _, message in caplog.record_tuples
    )


async def test_api_http_error():
    """Test API HTTP error handling."""

    async def _handler(request: httpx2.Request) -> httpx2.Response:
        raise httpx2.ConnectError("connection failed", request=request)

    api = StibMivbApiClient("test_api_key", transport=httpx2.MockTransport(_handler))

    with pytest.raises(StibMivbApiError):
        await api.async_get_data()


@pytest.mark.parametrize(
    "body",
    [
        {"results": [], "total_count": "unavailable"},
        {"results": {}, "total_count": 1},
        {"results": []},
    ],
)
async def test_api_normalizes_invalid_dataset_responses(body):
    """Invalid dataset envelopes raise the integration's recoverable API error."""
    transport = httpx2.MockTransport(lambda request: httpx2.Response(200, json=body))
    async with httpx2.AsyncClient(transport=transport) as client:
        api = StibMivbApiClient("test_api_key", client=client)
        with pytest.raises(StibMivbApiError, match="Unexpected dataset response"):
            await api.async_get_data()


async def test_api_normalizes_encoded_results_and_count():
    """Preserve support for JSON-encoded results and numeric counts."""
    transport = httpx2.MockTransport(
        lambda request: httpx2.Response(
            200, json={"results": '[{"pointid": "123"}]', "total_count": "1"}
        )
    )
    async with httpx2.AsyncClient(transport=transport) as client:
        page = await StibMivbApiClient("test_api_key", client=client).async_get_data()

    assert page.total_count == 1
    assert page.results[0].stop_id == "123"
