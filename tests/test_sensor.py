"""Tests for STIB-MIVB departure sensors."""

from unittest.mock import AsyncMock, patch

from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.stib_mivb.const import (
    CONF_DESTINATION,
    CONF_LIMIT,
    CONF_LINE_ID,
    CONF_MONITORS,
    CONF_NAME,
    CONF_STOP_ID,
    DOMAIN,
)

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
        "custom_components.stib_mivb.api.StibMivbApiClient.async_get_waiting_times",
        new=AsyncMock(
            return_value={
                "results": [
                    {
                        "pointid": "3751",
                        "stop_name": "ESPLANADE",
                        "lineid": "T81",
                        "passingtimes": (
                            '[{"destination":{"fr":"NEERPEDE"},'
                            '"expectedArrivalTime":"2026-06-12T23:28:41.633+02:00",'
                            '"lineId":"T81","message":"4"},'
                            '{"destination":{"fr":"MONTGOMERY"},'
                            '"lineId":"T81","message":"12"}]'
                        ),
                    }
                ],
                "total_count": 1,
            }
        ),
    ) as async_get_waiting_times:
        assert await hass.config_entries.async_setup(config_entry.entry_id)
        await hass.async_block_till_done()

    async_get_waiting_times.assert_awaited_once_with(
        where='pointid=3751 AND lineid="T81"',
        limit=3,
    )
    state = hass.states.get("sensor.stib_mivb_esplanade_t81")

    assert state is not None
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
