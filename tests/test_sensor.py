"""Tests for STIB-MIVB departure sensors."""

from datetime import datetime
from unittest.mock import AsyncMock, patch

from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.stib_mivb.const import (
    CONF_DESTINATION,
    CONF_LIMIT,
    CONF_LINE_ID,
    CONF_MONITOR_ID,
    CONF_MONITORS,
    CONF_NAME,
    CONF_STOP_ID,
    DOMAIN,
)
from custom_components.stib_mivb.domain.datasets import DatasetPage
from custom_components.stib_mivb.domain.models import WaitingTime

from .const import MOCK_CONFIG


async def test_departure_sensor_state_and_attributes(hass, bypass_get_data):
    """Test configured departure monitor creates a sensor."""
    config_entry = MockConfigEntry(
        domain=DOMAIN,
        data=MOCK_CONFIG,
        entry_id="test",
        options={
            CONF_MONITORS: [
                {
                    CONF_MONITOR_ID: "monitor_esplanade",
                    CONF_NAME: "Esplanade T81",
                    CONF_STOP_ID: "3751",
                    CONF_LINE_ID: "T81",
                    CONF_DESTINATION: "NEERPEDE",
                    CONF_LIMIT: 3,
                }
            ],
        },
    )
    config_entry.add_to_hass(hass)

    with patch(
        "custom_components.stib_mivb.adapters.stib.api_client.StibMivbApiClient.async_get_waiting_times",
        new=AsyncMock(
            return_value=DatasetPage(
                results=[
                    WaitingTime(
                        stop_id="3751",
                        stop_name="ESPLANADE",
                        line_id="T81",
                        destination="NEERPEDE",
                        minutes=4,
                        expected_arrival=datetime.fromisoformat(
                            "2026-06-12T23:28:41.633+02:00"
                        ),
                    )
                ],
                total_count=1,
            )
        ),
    ) as async_get_waiting_times:
        assert await hass.config_entries.async_setup(config_entry.entry_id)
        await hass.async_block_till_done()

    async_get_waiting_times.assert_awaited_once_with(
        stop_id="3751",
        line_id="T81",
        limit=3,
    )
    state = hass.states.get("sensor.stib_mivb_esplanade_t81")
    entity_registry = er.async_get(hass)
    entity_entry = entity_registry.async_get("sensor.stib_mivb_esplanade_t81")

    assert state is not None
    assert entity_entry is not None
    assert entity_entry.unique_id == "test_monitor_esplanade"
    assert state.state == "4"
    assert state.attributes["unit_of_measurement"] == "min"
    assert state.attributes["stop_id"] == "3751"
    assert state.attributes["stop_name"] == "ESPLANADE"
    assert state.attributes["line_id"] == "T81"
    assert state.attributes["destination"] == "NEERPEDE"
    assert state.attributes["expected_arrival"] == "2026-06-12T23:28:41.633000+02:00"
    assert state.attributes["departures"] == [
        {
            "stop_id": "3751",
            "stop_name": "ESPLANADE",
            "line_id": "T81",
            "destination": "NEERPEDE",
            "minutes": 4,
            "expected_arrival": "2026-06-12T23:28:41.633000+02:00",
        }
    ]

    coordinator = hass.data[DOMAIN][config_entry.entry_id]
    coordinator.async_set_updated_data(
        [
            WaitingTime(
                stop_id="3751",
                stop_name="ESPLANADE",
                line_id="T81",
                destination="NEERPEDE",
                minutes=2,
                expected_arrival=None,
            )
        ]
    )
    state = hass.states.get("sensor.stib_mivb_esplanade_t81")
    assert state.state == "2"
    assert state.attributes["departures"][0]["minutes"] == 2
    assert state.attributes["expected_arrival"] is None

    coordinator.async_set_updated_data([])
    state = hass.states.get("sensor.stib_mivb_esplanade_t81")
    assert state.state == "unknown"
    assert state.attributes["departures"] == []


async def test_departure_sensor_normalizes_realtime_stop_suffix(hass, bypass_get_data):
    """Test static stop IDs with suffixes match real-time point IDs."""
    config_entry = MockConfigEntry(
        domain=DOMAIN,
        data=MOCK_CONFIG,
        entry_id="test",
        options={
            CONF_MONITORS: [
                {
                    CONF_MONITOR_ID: "monitor_ulb_louise",
                    CONF_NAME: "ULB 8 Louise",
                    CONF_STOP_ID: "5462F",
                    CONF_LINE_ID: "8",
                    CONF_DESTINATION: "LOUISE",
                    CONF_LIMIT: 3,
                }
            ],
        },
    )
    config_entry.add_to_hass(hass)

    with patch(
        "custom_components.stib_mivb.adapters.stib.api_client.StibMivbApiClient.async_get_waiting_times",
        new=AsyncMock(
            return_value=DatasetPage(
                results=[
                    WaitingTime(
                        stop_id="5462",
                        stop_name=None,
                        line_id="8",
                        destination="LOUISE",
                        minutes=6,
                        expected_arrival=None,
                    )
                ],
                total_count=1,
            )
        ),
    ) as async_get_waiting_times:
        assert await hass.config_entries.async_setup(config_entry.entry_id)
        await hass.async_block_till_done()

    async_get_waiting_times.assert_awaited_once_with(
        stop_id="5462",
        line_id="8",
        limit=3,
    )
    state = hass.states.get("sensor.stib_mivb_ulb_8_louise")

    assert state is not None
    assert state.state == "6"
    assert state.attributes["stop_id"] == "5462F"
    assert state.attributes["departures"][0]["stop_id"] == "5462"


async def test_departure_sensor_falls_back_when_destination_has_no_match(
    hass,
    bypass_get_data,
):
    """Test stale route-destination defaults do not hide valid stop departures."""
    config_entry = MockConfigEntry(
        domain=DOMAIN,
        data=MOCK_CONFIG,
        entry_id="test",
        options={
            CONF_MONITORS: [
                {
                    CONF_MONITOR_ID: "monitor_legrand",
                    CONF_NAME: "8 LEGRAND",
                    CONF_STOP_ID: "1047F",
                    CONF_LINE_ID: "8",
                    CONF_DESTINATION: "ROODEBEEK",
                    CONF_LIMIT: 3,
                }
            ],
        },
    )
    config_entry.add_to_hass(hass)

    with patch(
        "custom_components.stib_mivb.adapters.stib.api_client.StibMivbApiClient.async_get_waiting_times",
        new=AsyncMock(
            return_value=DatasetPage(
                results=[
                    WaitingTime(
                        stop_id="1047",
                        stop_name=None,
                        line_id="8",
                        destination="BUYL",
                        minutes=7,
                        expected_arrival=None,
                    )
                ],
                total_count=1,
            )
        ),
    ):
        assert await hass.config_entries.async_setup(config_entry.entry_id)
        await hass.async_block_till_done()

    state = hass.states.get("sensor.stib_mivb_8_legrand")

    assert state is not None
    assert state.state == "7"
    assert state.attributes["destination"] == "ROODEBEEK"
    assert state.attributes["departures"][0]["destination"] == "BUYL"


async def test_departure_sensors_share_config_entry_device(hass, bypass_get_data):
    """Test all monitor sensors are grouped under one integration device."""
    config_entry = MockConfigEntry(
        domain=DOMAIN,
        data=MOCK_CONFIG,
        entry_id="test",
        options={
            CONF_MONITORS: [
                {
                    CONF_MONITOR_ID: "monitor_first",
                    CONF_NAME: "First stop",
                    CONF_STOP_ID: "1047F",
                    CONF_LINE_ID: "8",
                    CONF_LIMIT: 3,
                },
                {
                    CONF_MONITOR_ID: "monitor_second",
                    CONF_NAME: "Second stop",
                    CONF_STOP_ID: "5208",
                    CONF_LINE_ID: "8",
                    CONF_LIMIT: 3,
                },
            ],
        },
    )
    config_entry.add_to_hass(hass)

    with patch(
        "custom_components.stib_mivb.adapters.stib.api_client.StibMivbApiClient.async_get_waiting_times",
        new=AsyncMock(
            return_value=DatasetPage(
                results=[
                    WaitingTime(
                        stop_id="1047",
                        stop_name=None,
                        line_id="8",
                        destination="BUYL",
                        minutes=7,
                        expected_arrival=None,
                    )
                ],
                total_count=1,
            )
        ),
    ):
        assert await hass.config_entries.async_setup(config_entry.entry_id)
        await hass.async_block_till_done()

    device_registry = dr.async_get(hass)
    devices = dr.async_entries_for_config_entry(device_registry, config_entry.entry_id)

    assert len(devices) == 1
    assert devices[0].identifiers == {(DOMAIN, config_entry.entry_id)}
