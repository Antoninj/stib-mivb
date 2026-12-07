"""Tests for STIB-MIVB departure sensors."""

from datetime import datetime
from unittest.mock import AsyncMock, patch

from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant.common import MockConfigEntry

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

    registry = er.async_get(hass)
    existing_entity = registry.async_get_or_create(
        "sensor",
        DOMAIN,
        "test_monitor_esplanade",
        config_entry=config_entry,
        suggested_object_id="tram_to_work",
    )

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
        filters=[("3751", "T81")],
        limit=1000,
    )
    state = hass.states.get(existing_entity.entity_id)
    entity_registry = er.async_get(hass)
    entity_entry = entity_registry.async_get(existing_entity.entity_id)

    assert state is not None
    assert entity_entry is not None
    assert entity_entry.unique_id == "test_monitor_esplanade"
    assert entity_entry.entity_id == "sensor.tram_to_work"
    [subentry] = config_entry.subentries.values()
    assert entity_entry.config_subentry_id == subentry.subentry_id
    assert subentry.unique_id == "monitor_esplanade"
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
        {
            "monitor_esplanade": [
                WaitingTime(
                    stop_id="3751",
                    stop_name="ESPLANADE",
                    line_id="T81",
                    destination="NEERPEDE",
                    minutes=2,
                    expected_arrival=None,
                )
            ]
        }
    )
    state = hass.states.get(existing_entity.entity_id)
    assert state.state == "2"
    assert state.attributes["departures"][0]["minutes"] == 2
    assert state.attributes["expected_arrival"] is None

    coordinator.async_set_updated_data({})
    state = hass.states.get(existing_entity.entity_id)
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
        filters=[("5462", "8")],
        limit=1000,
    )
    state = hass.states.get("sensor.stib_mivb_ulb_8_louise")

    assert state is not None
    assert state.state == "6"
    assert state.attributes["stop_id"] == "5462F"
    assert state.attributes["departures"][0]["stop_id"] == "5462"


async def test_departure_sensor_is_unknown_when_destination_has_no_match(
    hass,
    bypass_get_data,
):
    """Test departures for another destination do not set the sensor state."""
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
    assert state.state == "unknown"
    assert state.attributes["destination"] == "ROODEBEEK"
    assert state.attributes["departures"] == []


async def test_departure_sensors_share_config_entry_device(hass, bypass_get_data):
    """Native monitor sensors share the account device."""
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

    original_device = dr.async_get(hass).async_get_or_create(
        config_entry_id=config_entry.entry_id,
        identifiers={(DOMAIN, config_entry.entry_id)},
    )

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

    [device] = devices
    assert device.identifiers == {(DOMAIN, config_entry.entry_id)}
    assert device.config_subentry_id is None
    assert device.id == original_device.id
    assert device.entry_type is dr.DeviceEntryType.SERVICE
    sensors = er.async_entries_for_device(er.async_get(hass), device.id)
    assert {sensor.config_subentry_id for sensor in sensors} == set(
        config_entry.subentries
    )


async def test_departure_sensors_batch_distinct_stops_and_share_matching_filters(
    hass, bypass_get_data
):
    """Share one API request while applying each monitor's own filter and limit."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        data=MOCK_CONFIG,
        options={
            CONF_MONITORS: [
                {
                    CONF_MONITOR_ID: "buyl",
                    CONF_NAME: "Buyl",
                    CONF_STOP_ID: "1047F",
                    CONF_LINE_ID: "8",
                    CONF_DESTINATION: "buyl",
                    CONF_LIMIT: 1,
                },
                {
                    CONF_MONITOR_ID: "all",
                    CONF_NAME: "All",
                    CONF_STOP_ID: "1047",
                    CONF_LINE_ID: "8",
                    CONF_LIMIT: 3,
                },
                {
                    CONF_MONITOR_ID: "central",
                    CONF_NAME: "Central",
                    CONF_STOP_ID: "8122",
                    CONF_LINE_ID: "1",
                },
            ],
        },
    )
    entry.add_to_hass(hass)
    buyl = WaitingTime(
        stop_id="1047",
        stop_name=None,
        line_id="8",
        destination="BUYL",
        minutes=7,
        expected_arrival=None,
    )
    roodebeek = buyl.model_copy(update={"destination": "ROODEBEEK", "minutes": 3})
    central = buyl.model_copy(update={"stop_id": "8122", "line_id": "1", "minutes": 0})
    with patch(
        "custom_components.stib_mivb.StibMivbApiClient.async_get_waiting_times",
        return_value=DatasetPage(results=[buyl, roodebeek, central], total_count=2),
    ) as get_waiting_times:
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()

    get_waiting_times.assert_awaited_once_with(
        filters=[("1047", "8"), ("8122", "1")], limit=1000
    )
    assert hass.states.get("sensor.stib_mivb_central").state == "0"
    buyl_state = hass.states.get("sensor.stib_mivb_buyl")
    all_state = hass.states.get("sensor.stib_mivb_all")
    assert buyl_state.state == "7"
    assert [item["destination"] for item in buyl_state.attributes["departures"]] == [
        "BUYL",
    ]
    assert all_state.state == "3"
    assert [item["destination"] for item in all_state.attributes["departures"]] == [
        "ROODEBEEK",
        "BUYL",
    ]
