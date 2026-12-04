"""Tests for STIB-MIVB services."""

from datetime import datetime
from unittest.mock import AsyncMock, patch

import pytest
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import issue_registry as ir
from pytest_homeassistant.common import MockConfigEntry

from custom_components.stib_mivb.adapters.stib.api_client import (
    StibMivbApiError,
    StibMivbAuthError,
)
from custom_components.stib_mivb.const import (
    CONF_DESTINATION,
    CONF_DIRECTION,
    CONF_LIMIT,
    CONF_LINE_ID,
    CONF_NAME,
    CONF_STOP_ID,
    DOMAIN,
    SERVICE_GET_STOP_DETAILS,
    SERVICE_GET_STOPS_BY_LINE,
    SERVICE_GET_WAITING_TIMES,
)
from custom_components.stib_mivb.domain.datasets import DatasetPage
from custom_components.stib_mivb.domain.models import (
    LinePoint,
    Stop,
    StopsByLine,
    WaitingTime,
)
from custom_components.stib_mivb.repairs import INVALID_API_KEY_ISSUE

from .const import MOCK_CONFIG


def _invalid_api_key_issue_id(entry: MockConfigEntry) -> str:
    return f"{INVALID_API_KEY_ISSUE}_{entry.entry_id}"


async def test_get_waiting_times_service(hass, bypass_get_data):
    """Test get waiting times service returns normalized departures."""
    config_entry = MockConfigEntry(domain=DOMAIN, data=MOCK_CONFIG, entry_id="test")
    config_entry.add_to_hass(hass)
    issue_id = _invalid_api_key_issue_id(config_entry)

    assert await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()
    ir.async_create_issue(
        hass,
        DOMAIN,
        issue_id,
        is_fixable=False,
        is_persistent=True,
        severity=ir.IssueSeverity.ERROR,
        translation_key=INVALID_API_KEY_ISSUE,
    )

    with patch(
        "custom_components.stib_mivb.adapters.stib.api_client.StibMivbApiClient.async_get_waiting_times",
        new=AsyncMock(
            return_value=DatasetPage(
                results=[
                    WaitingTime(
                        stop_id="3751",
                        stop_name=None,
                        line_id="T81",
                        destination="NEERPEDE",
                        minutes=4,
                        expected_arrival=datetime.fromisoformat(
                            "2026-06-12T23:28:41.633+02:00"
                        ),
                    ),
                    WaitingTime(
                        stop_id="3751",
                        stop_name=None,
                        line_id="T81",
                        destination="MONTGOMERY",
                        minutes=12,
                        expected_arrival=datetime.fromisoformat(
                            "2026-06-12T23:45:41.633+02:00"
                        ),
                    ),
                ],
                total_count=1,
            )
        ),
    ) as async_get_waiting_times:
        response = await hass.services.async_call(
            DOMAIN,
            SERVICE_GET_WAITING_TIMES,
            {
                CONF_STOP_ID: "3751",
                CONF_LINE_ID: "T81",
                CONF_LIMIT: 5,
            },
            blocking=True,
            return_response=True,
        )

    async_get_waiting_times.assert_awaited_once_with(
        stop_id="3751",
        line_id="T81",
        limit=5,
    )
    assert ir.async_get(hass).async_get_issue(DOMAIN, issue_id) is None
    assert response == {
        "departures": [
            {
                "stop_id": "3751",
                "stop_name": None,
                "line_id": "T81",
                "destination": "NEERPEDE",
                "minutes": 4,
                "expected_arrival": "2026-06-12T23:28:41.633000+02:00",
            },
            {
                "stop_id": "3751",
                "stop_name": None,
                "line_id": "T81",
                "destination": "MONTGOMERY",
                "minutes": 12,
                "expected_arrival": "2026-06-12T23:45:41.633000+02:00",
            },
        ],
        "total_count": 1,
    }


@pytest.mark.parametrize(
    ("destination", "expected_destinations"),
    [("neer", ["NEERPEDE"]), ("missing", [])],
)
async def test_get_waiting_times_service_filters_destination(
    hass, bypass_get_data, destination, expected_destinations
):
    """Test get waiting times service filters normalized departures by destination."""
    config_entry = MockConfigEntry(domain=DOMAIN, data=MOCK_CONFIG, entry_id="test")
    config_entry.add_to_hass(hass)

    assert await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()

    with patch(
        "custom_components.stib_mivb.adapters.stib.api_client.StibMivbApiClient.async_get_waiting_times",
        return_value=DatasetPage(
            results=[
                WaitingTime(
                    stop_id="3751",
                    stop_name=None,
                    line_id="T81",
                    destination="NEERPEDE",
                    minutes=4,
                    expected_arrival=None,
                ),
                WaitingTime(
                    stop_id="3751",
                    stop_name=None,
                    line_id="T81",
                    destination="MONTGOMERY",
                    minutes=12,
                    expected_arrival=None,
                ),
            ],
            total_count=1,
        ),
    ):
        response = await hass.services.async_call(
            DOMAIN,
            SERVICE_GET_WAITING_TIMES,
            {CONF_DESTINATION: destination, CONF_LIMIT: 5},
            blocking=True,
            return_response=True,
        )

    assert [
        departure["destination"] for departure in response["departures"]
    ] == expected_destinations


async def test_get_waiting_times_service_unloads(hass, bypass_get_data):
    """Test services are unloaded with the last config entry."""
    config_entry = MockConfigEntry(domain=DOMAIN, data=MOCK_CONFIG, entry_id="test")
    config_entry.add_to_hass(hass)

    assert await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()
    assert hass.services.has_service(DOMAIN, SERVICE_GET_WAITING_TIMES)

    assert await hass.config_entries.async_unload(config_entry.entry_id)
    await hass.async_block_till_done()

    assert not hass.services.has_service(DOMAIN, SERVICE_GET_WAITING_TIMES)
    assert not hass.services.has_service(DOMAIN, SERVICE_GET_STOP_DETAILS)


async def test_get_stop_details_service(hass, bypass_get_data):
    """Test get stop details service returns normalized stops."""
    config_entry = MockConfigEntry(domain=DOMAIN, data=MOCK_CONFIG, entry_id="test")
    config_entry.add_to_hass(hass)

    assert await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()

    with patch(
        "custom_components.stib_mivb.adapters.stib.api_client.StibMivbApiClient.async_get_stop_details",
        new=AsyncMock(
            return_value=DatasetPage(
                results=[
                    Stop(
                        stop_id="2746",
                        name="ESPLANADE",
                        latitude=50.901558,
                        longitude=4.348599,
                    )
                ],
                total_count=1,
            )
        ),
    ) as async_get_stop_details:
        response = await hass.services.async_call(
            DOMAIN,
            SERVICE_GET_STOP_DETAILS,
            {
                CONF_STOP_ID: "2746",
                CONF_NAME: "esplanade",
                CONF_LIMIT: 5,
            },
            blocking=True,
            return_response=True,
        )

    async_get_stop_details.assert_awaited_once_with(stop_id="2746", limit=5)
    assert response == {
        "stops": [
            {
                "stop_id": "2746",
                "name": "ESPLANADE",
                "latitude": 50.901558,
                "longitude": 4.348599,
            }
        ],
        "total_count": 1,
    }


async def test_get_waiting_times_service_errors(hass, bypass_get_data):
    """Test get waiting times service maps API errors."""
    config_entry = MockConfigEntry(domain=DOMAIN, data=MOCK_CONFIG, entry_id="test")
    config_entry.add_to_hass(hass)
    issue_id = _invalid_api_key_issue_id(config_entry)

    assert await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()

    with patch(
        "custom_components.stib_mivb.adapters.stib.api_client.StibMivbApiClient.async_get_waiting_times",
        side_effect=StibMivbAuthError("auth"),
    ):
        with pytest.raises(HomeAssistantError, match="API key"):
            await hass.services.async_call(
                DOMAIN,
                SERVICE_GET_WAITING_TIMES,
                blocking=True,
                return_response=True,
            )

    issue = ir.async_get(hass).async_get_issue(DOMAIN, issue_id)
    assert issue is not None
    assert issue.is_fixable
    assert issue.data == {"entry_id": config_entry.entry_id}
    assert issue.translation_key == INVALID_API_KEY_ISSUE


async def test_get_stop_details_service_errors(hass, bypass_get_data):
    """Test get stop details service maps API errors."""
    config_entry = MockConfigEntry(domain=DOMAIN, data=MOCK_CONFIG, entry_id="test")
    config_entry.add_to_hass(hass)

    assert await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()

    with patch(
        "custom_components.stib_mivb.adapters.stib.api_client.StibMivbApiClient.async_get_stop_details",
        side_effect=StibMivbAuthError("auth"),
    ):
        with pytest.raises(HomeAssistantError, match="API key"):
            await hass.services.async_call(
                DOMAIN,
                SERVICE_GET_STOP_DETAILS,
                blocking=True,
                return_response=True,
            )


async def test_get_stops_by_line_service(hass, bypass_get_data):
    """Test get stops by line service returns normalized line sequences."""
    config_entry = MockConfigEntry(domain=DOMAIN, data=MOCK_CONFIG, entry_id="test")
    config_entry.add_to_hass(hass)

    assert await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()

    with patch(
        "custom_components.stib_mivb.adapters.stib.api_client.StibMivbApiClient.async_get_stops_by_line",
        return_value=DatasetPage(
            results=[
                StopsByLine(
                    line_id="25",
                    direction="City",
                    destination="BOONDAEL GARE",
                    points=[
                        LinePoint(stop_id="0539", order=1),
                        LinePoint(stop_id="0536", order=2),
                    ],
                )
            ],
            total_count=1,
        ),
    ) as async_get_stops_by_line:
        response = await hass.services.async_call(
            DOMAIN,
            SERVICE_GET_STOPS_BY_LINE,
            {
                CONF_LINE_ID: "25",
                CONF_DIRECTION: "City",
                CONF_DESTINATION: "BOONDAEL",
                CONF_LIMIT: 5,
            },
            blocking=True,
            return_response=True,
        )

    async_get_stops_by_line.assert_awaited_once_with(line_id="25", limit=5)
    assert response == {
        "lines": [
            {
                "line_id": "25",
                "direction": "City",
                "destination": "BOONDAEL GARE",
                "points": [
                    {"stop_id": "0539", "order": 1},
                    {"stop_id": "0536", "order": 2},
                ],
            }
        ],
        "total_count": 1,
    }


async def test_get_stops_by_line_service_errors(hass, bypass_get_data):
    """Test get stops by line service maps API errors."""
    config_entry = MockConfigEntry(domain=DOMAIN, data=MOCK_CONFIG, entry_id="test")
    config_entry.add_to_hass(hass)

    assert await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()

    with patch(
        "custom_components.stib_mivb.adapters.stib.api_client.StibMivbApiClient.async_get_stops_by_line",
        side_effect=StibMivbAuthError("auth"),
    ):
        with pytest.raises(HomeAssistantError, match="API key"):
            await hass.services.async_call(
                DOMAIN,
                SERVICE_GET_STOPS_BY_LINE,
                {CONF_LINE_ID: "25"},
                blocking=True,
                return_response=True,
            )

    with patch(
        "custom_components.stib_mivb.adapters.stib.api_client.StibMivbApiClient.async_get_stops_by_line",
        side_effect=StibMivbApiError("error"),
    ):
        with pytest.raises(HomeAssistantError, match="stops by line"):
            await hass.services.async_call(
                DOMAIN,
                SERVICE_GET_STOPS_BY_LINE,
                {CONF_LINE_ID: "25"},
                blocking=True,
                return_response=True,
            )

    with patch(
        "custom_components.stib_mivb.adapters.stib.api_client.StibMivbApiClient.async_get_stop_details",
        side_effect=StibMivbApiError("error"),
    ):
        with pytest.raises(HomeAssistantError, match="stop details"):
            await hass.services.async_call(
                DOMAIN,
                SERVICE_GET_STOP_DETAILS,
                blocking=True,
                return_response=True,
            )

    with patch(
        "custom_components.stib_mivb.adapters.stib.api_client.StibMivbApiClient.async_get_waiting_times",
        side_effect=StibMivbApiError("error"),
    ):
        with pytest.raises(HomeAssistantError, match="waiting times"):
            await hass.services.async_call(
                DOMAIN,
                SERVICE_GET_WAITING_TIMES,
                blocking=True,
                return_response=True,
            )
