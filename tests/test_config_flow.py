"""Test account configuration and native departure monitor flows."""

from unittest.mock import patch

import pytest
from homeassistant.config_entries import (
    SOURCE_REAUTH,
    SOURCE_RECONFIGURE,
    SOURCE_USER,
    ConfigEntryState,
)
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant.common import MockConfigEntry

from custom_components.stib_mivb.adapters.stib.api_client import (
    StibMivbApiError,
    StibMivbAuthError,
)
from custom_components.stib_mivb.application.discovery import build_discovery_data
from custom_components.stib_mivb.const import (
    CONF_API_KEY,
    CONF_DESTINATION,
    CONF_LIMIT,
    CONF_LINE_ID,
    CONF_MONITOR_ID,
    CONF_NAME,
    CONF_SELECTED_DIRECTION,
    CONF_STOP_ID,
    DOMAIN,
    MONITOR_SUBENTRY,
)
from custom_components.stib_mivb.domain.datasets import DatasetPage
from custom_components.stib_mivb.domain.models import LinePoint, Stop, StopsByLine
from custom_components.stib_mivb.flow_helpers import CHANGE_ROUTE

from .const import MOCK_CONFIG


@pytest.fixture
def route_choices():
    """Provide two routes with one shared stop."""
    points = [LinePoint(stop_id="3751", order=1), LinePoint(stop_id="3752", order=2)]
    discovery = build_discovery_data(
        [
            StopsByLine(
                line_id="T81", direction="Suburb", destination="NEERPEDE", points=points
            ),
            StopsByLine(
                line_id="T81",
                direction="City",
                destination="MONTGOMERY",
                points=[LinePoint(stop_id="3753", order=1)],
            ),
            StopsByLine(
                line_id="8", direction="City", destination="LOUISE", points=points[1:]
            ),
        ],
        [
            Stop(stop_id="3751", name="ESPLANADE", latitude=None, longitude=None),
            Stop(stop_id="3752", name="OTHER STOP", latitude=None, longitude=None),
            Stop(stop_id="3753", name="CENTRAL", latitude=None, longitude=None),
        ],
    )
    with patch(
        "custom_components.stib_mivb.config_flow.async_get_discovery_data",
        return_value=discovery,
    ) as load_discovery:
        yield load_discovery


@pytest.fixture
async def configured_account(hass, bypass_get_data):
    """Load an account and fake real-time API responses throughout the test."""
    entry = MockConfigEntry(domain=DOMAIN, data=MOCK_CONFIG)
    entry.add_to_hass(hass)
    with patch(
        "custom_components.stib_mivb.StibMivbApiClient.async_get_waiting_times",
        return_value=DatasetPage(),
    ):
        assert await hass.config_entries.async_setup(entry.entry_id)
        yield entry
        await hass.async_block_till_done()


def _choices(result, field):
    control = next(
        control
        for key, control in result["data_schema"].schema.items()
        if key.schema == field
    )
    return {option["label"]: option["value"] for option in control.config["options"]}


async def _start_monitor(hass, entry):
    return await hass.config_entries.subentries.async_init(
        (entry.entry_id, MONITOR_SUBENTRY), context={"source": SOURCE_USER}
    )


async def _start_manual_monitor(hass, entry):
    with patch(
        "custom_components.stib_mivb.config_flow.async_get_discovery_data",
        side_effect=StibMivbApiError("offline"),
    ):
        return await _start_monitor(hass, entry)


async def test_connect_account(hass, bypass_get_data):
    """Collect the key once without fetching static stops or lines."""
    flow = hass.config_entries.flow
    result = await flow.async_init(DOMAIN, context={"source": SOURCE_USER})
    assert result["step_id"] == "user"

    with patch(
        "custom_components.stib_mivb.config_flow.async_get_discovery_data"
    ) as discover:
        result = await flow.async_configure(result["flow_id"], MOCK_CONFIG)
        await hass.async_block_till_done()

    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["data"] == MOCK_CONFIG
    assert not result["result"].subentries
    discover.assert_not_called()


@pytest.mark.parametrize(
    ("error", "expected"),
    [
        (StibMivbAuthError("invalid key"), "auth"),
        (StibMivbApiError("offline"), "cannot_connect"),
    ],
)
async def test_connect_account_errors(hass, error, expected):
    """Tell the user when the credentials or network need attention."""
    flow = hass.config_entries.flow
    result = await flow.async_init(DOMAIN, context={"source": SOURCE_USER})
    with patch(
        "custom_components.stib_mivb.StibMivbApiClient.async_get_data",
        side_effect=error,
    ):
        result = await flow.async_configure(result["flow_id"], {CONF_API_KEY: "key"})

    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": expected}


async def test_reauth_after_setup_rejects_api_key(hass, bypass_get_data):
    """Retry failed replacements and recover the original account in place."""
    data = {**MOCK_CONFIG, "other_setting": "keep"}
    entry = MockConfigEntry(domain=DOMAIN, data=data)
    entry.add_to_hass(hass)
    flow = hass.config_entries.flow

    with patch(
        "custom_components.stib_mivb.StibMivbApiClient.async_get_data",
        side_effect=StibMivbAuthError("invalid key"),
    ):
        assert not await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()

    [progress] = entry.async_get_active_flows(hass, {SOURCE_REAUTH})
    assert progress["step_id"] == "reauth_confirm"
    flow_id = progress["flow_id"]
    for error, expected in (
        (StibMivbAuthError("invalid key"), "auth"),
        (StibMivbApiError("offline"), "cannot_connect"),
    ):
        with patch(
            "custom_components.stib_mivb.StibMivbApiClient.async_get_data",
            side_effect=error,
        ):
            result = await flow.async_configure(flow_id, {CONF_API_KEY: "try again"})
        assert result["type"] is FlowResultType.FORM
        assert result["errors"] == {"base": expected}
        assert entry.data == data

    result = await flow.async_configure(flow_id, {CONF_API_KEY: " new key "})
    await hass.async_block_till_done()

    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "reauth_successful"
    assert hass.config_entries.async_entries(DOMAIN) == [entry]
    assert entry.data == {**data, CONF_API_KEY: "new key"}
    assert entry.state is ConfigEntryState.LOADED


async def test_create_monitor_by_line(hass, configured_account, route_choices):
    """Start with a searchable line picker, then pick a destination and stop."""
    flow = hass.config_entries.subentries
    entry = configured_account
    result = await _start_monitor(hass, entry)
    assert result["step_id"] == "by_line"
    assert _choices(result, CONF_LINE_ID) == {"8": "8", "T81": "T81"}
    flow_id = result["flow_id"]
    result = await flow.async_configure(flow_id, {CONF_LINE_ID: "not a line"})
    assert result["errors"] == {CONF_LINE_ID: "invalid_line_choice"}
    result = await flow.async_configure(flow_id, {CONF_LINE_ID: "T81"})
    assert result["step_id"] == "direction"
    directions = _choices(result, CONF_SELECTED_DIRECTION)
    result = await flow.async_configure(
        flow_id, {CONF_SELECTED_DIRECTION: directions["NEERPEDE - Suburb"]}
    )
    assert result["step_id"] == "stop_on_route"
    result = await flow.async_configure(flow_id, {CONF_STOP_ID: "not a stop"})
    assert result["errors"] == {CONF_STOP_ID: "invalid_stop_choice"}
    stop = _choices(result, CONF_STOP_ID)["OTHER STOP (3752)"]
    assert stop == "OTHER STOP (3752)"
    result = await flow.async_configure(flow_id, {CONF_STOP_ID: stop})
    await hass.async_block_till_done()

    assert result["type"] is FlowResultType.CREATE_ENTRY
    [monitor] = entry.get_subentries_of_type(MONITOR_SUBENTRY)
    assert monitor.title == "T81 - OTHER STOP - NEERPEDE"
    assert monitor.data[CONF_STOP_ID] == "3752"
    assert monitor.data[CONF_LINE_ID] == "T81"
    assert monitor.data[CONF_DESTINATION] == "NEERPEDE"
    assert monitor.data[CONF_LIMIT] == 5
    registry = er.async_get(hass)
    sensor_id = registry.async_get_entity_id(
        "sensor", DOMAIN, f"{entry.entry_id}_{monitor.unique_id}"
    )
    assert registry.async_get(sensor_id).config_subentry_id == monitor.subentry_id
    route_choices.assert_awaited_once()


async def test_discovery_failure_offers_manual_input(hass, configured_account):
    """Let users add a monitor while the static datasets are unavailable."""
    result = await _start_manual_monitor(hass, configured_account)
    assert result["step_id"] == "manual"
    assert result["errors"] == {"base": "discovery_unavailable"}
    flow = hass.config_entries.subentries
    result = await flow.async_configure(
        result["flow_id"],
        {CONF_NAME: " ", CONF_STOP_ID: " "},
    )
    assert result["errors"] == {"base": "invalid_monitor"}
    result = await flow.async_configure(
        result["flow_id"],
        {CONF_NAME: "Manual stop", CONF_STOP_ID: "0539F"},
    )
    await hass.async_block_till_done()
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["data"][CONF_STOP_ID] == "0539F"
    assert result["data"][CONF_LINE_ID] is None


async def test_native_edit_and_remove_monitor(hass, configured_account):
    """Changes reload once, retain the entity ID on edit, and remove the sensor."""
    entry = configured_account
    flow = hass.config_entries.subentries
    for name, stop in (("Original", "3751"), ("Other", "3752")):
        result = await _start_manual_monitor(hass, entry)
        await flow.async_configure(
            result["flow_id"], {CONF_NAME: name, CONF_STOP_ID: stop}
        )
        await hass.async_block_till_done()

    monitor, other = entry.get_subentries_of_type(MONITOR_SUBENTRY)
    registry = er.async_get(hass)
    unique_id = f"{entry.entry_id}_{monitor.unique_id}"
    sensor_id = registry.async_get_entity_id("sensor", DOMAIN, unique_id)
    other_id = registry.async_get_entity_id(
        "sensor", DOMAIN, f"{entry.entry_id}_{other.unique_id}"
    )

    result = await flow.async_init(
        (entry.entry_id, MONITOR_SUBENTRY),
        context={"source": SOURCE_RECONFIGURE, "subentry_id": monitor.subentry_id},
    )
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "details"
    with patch.object(
        hass.config_entries, "async_reload", wraps=hass.config_entries.async_reload
    ) as reload_entry:
        result = await flow.async_configure(result["flow_id"], {CONF_NAME: "Renamed"})
        await hass.async_block_till_done()
        reload_entry.assert_awaited_once_with(entry.entry_id)

    assert result["type"] is FlowResultType.ABORT
    assert monitor.title == "Renamed"
    assert monitor.data[CONF_MONITOR_ID] == monitor.unique_id
    assert registry.async_get_entity_id("sensor", DOMAIN, unique_id) == sensor_id
    assert hass.states.get(sensor_id) is not None
    assert len(entry.update_listeners) == 1

    assert hass.config_entries.async_remove_subentry(entry, monitor.subentry_id)
    await hass.async_block_till_done()

    assert entry.get_subentries_of_type(MONITOR_SUBENTRY) == [other]
    assert registry.async_get(sensor_id) is None
    assert hass.states.get(sensor_id) is None
    assert hass.states.get(other_id) is not None


async def test_line_with_one_direction_opens_stop_picker(
    hass, configured_account, route_choices
):
    """Skip the direction picker when the line has only one direction."""
    flow = hass.config_entries.subentries
    result = await _start_monitor(hass, configured_account)
    flow_id = result["flow_id"]
    result = await flow.async_configure(flow_id, {CONF_LINE_ID: "8"})
    assert result["step_id"] == "stop_on_route"
    result = await flow.async_configure(flow_id, {CONF_STOP_ID: "3752"})
    await hass.async_block_till_done()
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["data"][CONF_DESTINATION] == "LOUISE"


async def test_change_line_from_edit_form(hass, configured_account, route_choices):
    """Update an existing monitor to a line that doesn't serve its old stop."""
    entry = configured_account
    flow = hass.config_entries.subentries
    result = await _start_monitor(hass, entry)
    flow_id = result["flow_id"]
    result = await flow.async_configure(flow_id, {CONF_LINE_ID: "T81"})
    direction = _choices(result, CONF_SELECTED_DIRECTION)["NEERPEDE - Suburb"]
    await flow.async_configure(flow_id, {CONF_SELECTED_DIRECTION: direction})
    await flow.async_configure(flow_id, {CONF_STOP_ID: "3751"})
    await hass.async_block_till_done()
    [monitor] = entry.get_subentries_of_type(MONITOR_SUBENTRY)

    result = await flow.async_init(
        (entry.entry_id, MONITOR_SUBENTRY),
        context={"source": SOURCE_RECONFIGURE, "subentry_id": monitor.subentry_id},
    )
    flow_id = result["flow_id"]
    result = await flow.async_configure(flow_id, {CHANGE_ROUTE: True, CONF_LIMIT: 3})
    assert result["step_id"] == "by_line"
    result = await flow.async_configure(flow_id, {CONF_LINE_ID: "8"})
    assert result["step_id"] == "stop_on_route"
    result = await flow.async_configure(flow_id, {CONF_STOP_ID: "3752"})
    await hass.async_block_till_done()

    assert result["type"] is FlowResultType.ABORT
    assert entry.get_subentries_of_type(MONITOR_SUBENTRY) == [monitor]
    assert monitor.data[CONF_LINE_ID] == "8"
    assert monitor.data[CONF_STOP_ID] == "3752"
    assert monitor.data[CONF_DESTINATION] == "LOUISE"
    assert monitor.data[CONF_LIMIT] == 3
    assert monitor.title == "8 - OTHER STOP - LOUISE"
    assert monitor.data[CONF_NAME] == "8 - OTHER STOP - LOUISE"
