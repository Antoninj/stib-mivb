"""Test STIB-MIVB config flow."""

from unittest.mock import patch

import pytest
from homeassistant import config_entries
from homeassistant.data_entry_flow import FlowResultType
from pytest_homeassistant.common import MockConfigEntry

from custom_components.stib_mivb.adapters.stib.api_client import StibMivbApiError
from custom_components.stib_mivb.const import (
    CONF_ADD_ANOTHER,
    CONF_DESTINATION,
    CONF_EDIT_MONITOR,
    CONF_LIMIT,
    CONF_LINE_ID,
    CONF_MONITOR_ID,
    CONF_MONITORS,
    CONF_NAME,
    CONF_REMOVE_MONITORS,
    CONF_SELECTED_DIRECTION,
    CONF_STOP_ID,
    DOMAIN,
)
from custom_components.stib_mivb.domain.datasets import DatasetPage
from custom_components.stib_mivb.domain.models import LinePoint, Stop, StopsByLine

from .const import MOCK_CONFIG


# This fixture bypasses the actual setup of the integration
# since we only want to test the config flow. We test the
# actual functionality of the integration in other test modules.
@pytest.fixture(autouse=True)
def bypass_setup_fixture():
    """Prevent setup."""
    with (
        patch(
            "custom_components.stib_mivb.async_setup",
            return_value=True,
        ),
        patch(
            "custom_components.stib_mivb.async_setup_entry",
            return_value=True,
        ),
        patch("custom_components.stib_mivb.async_unload_entry", return_value=True),
    ):
        yield


@pytest.fixture(name="bypass_discovery_data")
def bypass_discovery_data_fixture():
    """Return static discovery payloads during config flow tests."""
    with (
        patch(
            "custom_components.stib_mivb.adapters.stib.api_client.StibMivbApiClient.async_get_stops_by_line",
            return_value=DatasetPage(
                results=[
                    StopsByLine(
                        line_id="T81",
                        direction="Suburb",
                        destination="NEERPEDE",
                        points=[
                            LinePoint(stop_id="3751", order=1),
                            LinePoint(stop_id="3752", order=2),
                        ],
                    )
                ],
                total_count=1,
            ),
        ),
        patch(
            "custom_components.stib_mivb.adapters.stib.api_client.StibMivbApiClient.async_get_stop_details",
            return_value=DatasetPage(
                results=[
                    Stop(
                        stop_id="3751",
                        name="ESPLANADE",
                        latitude=None,
                        longitude=None,
                    ),
                    Stop(
                        stop_id="3752",
                        name="OTHER STOP",
                        latitude=None,
                        longitude=None,
                    ),
                ],
                total_count=2,
            ),
        ),
    ):
        yield


@pytest.fixture(name="error_on_discovery_data")
def error_on_discovery_data_fixture():
    """Simulate static discovery data being unavailable."""
    with patch(
        "custom_components.stib_mivb.adapters.stib.api_client.StibMivbApiClient.async_get_stops_by_line",
        side_effect=StibMivbApiError("error"),
    ):
        yield


def _select_option_value(result, label):
    selector_field = result["data_schema"].schema[
        next(iter(result["data_schema"].schema))
    ]
    return next(
        option["value"]
        for option in selector_field.config["options"]
        if option["label"] == label
    )


def _assert_monitor_options(actual, expected):
    assert len(actual[CONF_MONITORS]) == len(expected)
    for actual_monitor, expected_monitor in zip(
        actual[CONF_MONITORS], expected, strict=True
    ):
        monitor_id = actual_monitor.get(CONF_MONITOR_ID)
        assert isinstance(monitor_id, str)
        assert monitor_id
        assert {
            key: value
            for key, value in actual_monitor.items()
            if key != CONF_MONITOR_ID
        } == expected_monitor


async def test_successful_config_flow(hass, bypass_get_data, bypass_discovery_data):
    """Test a successful config flow."""
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )

    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "user"

    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], user_input=MOCK_CONFIG
    )

    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "line"

    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        user_input={CONF_LINE_ID: "T81"},
    )

    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "direction"
    direction_key = _select_option_value(result, "NEERPEDE - Suburb")

    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        user_input={CONF_SELECTED_DIRECTION: direction_key},
    )

    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "stop"

    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        user_input={CONF_STOP_ID: "3751"},
    )

    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "details"
    destination_field = next(
        key for key in result["data_schema"].schema if key.schema == CONF_DESTINATION
    )
    assert destination_field.default() == ""

    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        user_input={
            CONF_NAME: "T81 ESPLANADE",
            CONF_DESTINATION: "NEERPEDE",
            CONF_LIMIT: 5,
        },
    )

    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "more_monitors"

    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        user_input={CONF_ADD_ANOTHER: False},
    )

    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == "STIB-MIVB"
    assert result["data"] == MOCK_CONFIG
    _assert_monitor_options(
        result["options"],
        [
            {
                CONF_NAME: "T81 ESPLANADE",
                CONF_STOP_ID: "3751",
                CONF_LINE_ID: "T81",
                CONF_DESTINATION: "NEERPEDE",
                CONF_LIMIT: 5,
            }
        ],
    )
    assert result["result"]


async def test_successful_config_flow_without_monitor(
    hass,
    bypass_get_data,
    bypass_discovery_data,
):
    """Test config flow can finish without a departure monitor."""
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], user_input=MOCK_CONFIG
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        user_input={CONF_LINE_ID: ""},
    )

    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["options"] == {CONF_MONITORS: []}


async def test_config_flow_accepts_multiple_monitors(
    hass,
    bypass_get_data,
    bypass_discovery_data,
):
    """Test config flow can collect multiple departure monitors."""
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], user_input=MOCK_CONFIG
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        user_input={CONF_LINE_ID: "T81"},
    )
    direction_key = _select_option_value(result, "NEERPEDE - Suburb")
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        user_input={CONF_SELECTED_DIRECTION: direction_key},
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        user_input={CONF_STOP_ID: "3751"},
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        user_input={
            CONF_NAME: "T81 ESPLANADE",
            CONF_DESTINATION: "NEERPEDE",
            CONF_LIMIT: 5,
        },
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        user_input={CONF_ADD_ANOTHER: True},
    )
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "line"

    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        user_input={CONF_LINE_ID: ""},
    )

    assert result["type"] is FlowResultType.CREATE_ENTRY
    _assert_monitor_options(
        result["options"],
        [
            {
                CONF_NAME: "T81 ESPLANADE",
                CONF_STOP_ID: "3751",
                CONF_LINE_ID: "T81",
                CONF_DESTINATION: "NEERPEDE",
                CONF_LIMIT: 5,
            },
        ],
    )


async def test_config_flow_uses_duplicate_safe_default_name(
    hass,
    bypass_get_data,
    bypass_discovery_data,
):
    """Test duplicate monitor defaults get a suffix."""
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], user_input=MOCK_CONFIG
    )
    for expected_name in (
        "T81 - ESPLANADE - NEERPEDE",
        "T81 - ESPLANADE - NEERPEDE 2",
    ):
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"],
            user_input={CONF_LINE_ID: "T81"},
        )
        direction_key = _select_option_value(result, "NEERPEDE - Suburb")
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"],
            user_input={CONF_SELECTED_DIRECTION: direction_key},
        )
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"],
            user_input={CONF_STOP_ID: "3751"},
        )
        name_field = next(iter(result["data_schema"].schema))
        assert name_field.default() == expected_name
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"],
            user_input={
                CONF_NAME: expected_name,
                CONF_DESTINATION: "NEERPEDE",
                CONF_LIMIT: 5,
            },
        )
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"],
            user_input={
                CONF_ADD_ANOTHER: expected_name == "T81 - ESPLANADE - NEERPEDE"
            },
        )

    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert [monitor[CONF_NAME] for monitor in result["options"][CONF_MONITORS]] == [
        "T81 - ESPLANADE - NEERPEDE",
        "T81 - ESPLANADE - NEERPEDE 2",
    ]


async def test_config_flow_falls_back_to_manual_monitor(
    hass,
    bypass_get_data,
    error_on_discovery_data,
):
    """Test config flow falls back when static discovery loading fails."""
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], user_input=MOCK_CONFIG
    )

    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "monitor"

    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        user_input={
            CONF_NAME: "Manual T81",
            CONF_STOP_ID: "3751",
            CONF_LINE_ID: "T81",
            CONF_DESTINATION: "NEERPEDE",
            CONF_LIMIT: 3,
            CONF_ADD_ANOTHER: False,
        },
    )

    assert result["type"] is FlowResultType.CREATE_ENTRY
    _assert_monitor_options(
        result["options"],
        [
            {
                CONF_NAME: "Manual T81",
                CONF_STOP_ID: "3751",
                CONF_LINE_ID: "T81",
                CONF_DESTINATION: "NEERPEDE",
                CONF_LIMIT: 3,
            }
        ],
    )


# In this case, we want to simulate a failure during the config flow.
# We use the `error_on_get_data` mock instead of `bypass_get_data`
# (note the function parameters) to raise an Exception during
# validation of the input config.
async def test_failed_config_flow(hass, error_on_auth):
    """Test a failed config flow due to credential validation failure."""

    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )

    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "user"

    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], user_input=MOCK_CONFIG
    )

    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": "auth"}


# Our config flow also has an options flow, so we must test it as well.
async def test_options_flow(hass, error_on_discovery_data):
    """Test an options flow."""
    # Create a new MockConfigEntry and add to HASS (we're bypassing config
    # flow entirely)
    entry = MockConfigEntry(domain=DOMAIN, data=MOCK_CONFIG, entry_id="test")
    entry.add_to_hass(hass)

    # Initialize an options flow
    await hass.config_entries.async_setup(entry.entry_id)
    result = await hass.config_entries.options.async_init(entry.entry_id)

    # Verify that the first options step is a user form
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "user"

    # Enter some fake data into the form
    result = await hass.config_entries.options.async_configure(
        result["flow_id"],
        user_input={
            CONF_NAME: "",
            CONF_STOP_ID: "",
            CONF_LINE_ID: "",
            CONF_DESTINATION: "",
            CONF_LIMIT: 5,
            CONF_ADD_ANOTHER: False,
        },
    )

    # Verify that the flow finishes
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == "STIB-MIVB"

    # Verify that the options were updated
    assert entry.options == {CONF_MONITORS: []}


async def test_options_flow_accepts_monitors(hass, error_on_discovery_data):
    """Test options flow validates and stores departure monitors."""
    entry = MockConfigEntry(domain=DOMAIN, data=MOCK_CONFIG, entry_id="test")
    entry.add_to_hass(hass)

    await hass.config_entries.async_setup(entry.entry_id)
    result = await hass.config_entries.options.async_init(entry.entry_id)
    result = await hass.config_entries.options.async_configure(
        result["flow_id"],
        user_input={
            CONF_NAME: "Esplanade T81",
            CONF_STOP_ID: "3751",
            CONF_LINE_ID: "T81",
            CONF_DESTINATION: "",
            CONF_LIMIT: 3,
            CONF_ADD_ANOTHER: False,
        },
    )

    assert result["type"] is FlowResultType.CREATE_ENTRY
    _assert_monitor_options(
        entry.options,
        [
            {
                CONF_NAME: "Esplanade T81",
                CONF_STOP_ID: "3751",
                CONF_LINE_ID: "T81",
                CONF_DESTINATION: None,
                CONF_LIMIT: 3,
            }
        ],
    )


async def test_options_flow_removes_existing_monitor(hass, error_on_discovery_data):
    """Test options flow can remove existing monitors."""
    entry = MockConfigEntry(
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
                },
                {
                    CONF_MONITOR_ID: "monitor_central",
                    CONF_NAME: "Central 1",
                    CONF_STOP_ID: "8122",
                    CONF_LINE_ID: "1",
                    CONF_DESTINATION: None,
                    CONF_LIMIT: 5,
                },
            ]
        },
    )
    entry.add_to_hass(hass)

    await hass.config_entries.async_setup(entry.entry_id)
    result = await hass.config_entries.options.async_init(entry.entry_id)

    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "remove_monitors"

    result = await hass.config_entries.options.async_configure(
        result["flow_id"],
        user_input={CONF_REMOVE_MONITORS: ["0"], CONF_ADD_ANOTHER: False},
    )

    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert entry.options == {
        CONF_MONITORS: [
            {
                CONF_MONITOR_ID: "monitor_central",
                CONF_NAME: "Central 1",
                CONF_STOP_ID: "8122",
                CONF_LINE_ID: "1",
                CONF_DESTINATION: None,
                CONF_LIMIT: 5,
            }
        ]
    }


async def test_options_flow_edits_existing_monitor(hass, error_on_discovery_data):
    """Test options flow can edit an existing monitor."""
    entry = MockConfigEntry(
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
            ]
        },
    )
    entry.add_to_hass(hass)

    await hass.config_entries.async_setup(entry.entry_id)
    result = await hass.config_entries.options.async_init(entry.entry_id)
    result = await hass.config_entries.options.async_configure(
        result["flow_id"],
        user_input={
            CONF_REMOVE_MONITORS: [],
            CONF_EDIT_MONITOR: "0",
            CONF_ADD_ANOTHER: False,
        },
    )

    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "edit_monitor"

    result = await hass.config_entries.options.async_configure(
        result["flow_id"],
        user_input={
            CONF_NAME: "Edited Esplanade",
            CONF_DESTINATION: "MONTGOMERY",
            CONF_LIMIT: 7,
        },
    )

    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert entry.options == {
        CONF_MONITORS: [
            {
                CONF_MONITOR_ID: "monitor_esplanade",
                CONF_NAME: "Edited Esplanade",
                CONF_STOP_ID: "3751",
                CONF_LINE_ID: "T81",
                CONF_DESTINATION: "MONTGOMERY",
                CONF_LIMIT: 7,
            }
        ]
    }


async def test_options_flow_adds_monitor_from_discovery(hass, bypass_discovery_data):
    """Test options flow can add a monitor from discovery dropdowns."""
    entry = MockConfigEntry(domain=DOMAIN, data=MOCK_CONFIG, entry_id="test")
    entry.add_to_hass(hass)

    await hass.config_entries.async_setup(entry.entry_id)
    result = await hass.config_entries.options.async_init(entry.entry_id)

    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "line"

    result = await hass.config_entries.options.async_configure(
        result["flow_id"],
        user_input={CONF_LINE_ID: "T81"},
    )
    direction_key = _select_option_value(result, "NEERPEDE - Suburb")
    result = await hass.config_entries.options.async_configure(
        result["flow_id"],
        user_input={CONF_SELECTED_DIRECTION: direction_key},
    )
    result = await hass.config_entries.options.async_configure(
        result["flow_id"],
        user_input={CONF_STOP_ID: "3751"},
    )

    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "details"

    result = await hass.config_entries.options.async_configure(
        result["flow_id"],
        user_input={
            CONF_NAME: "T81 ESPLANADE",
            CONF_DESTINATION: "NEERPEDE",
            CONF_LIMIT: 4,
        },
    )
    result = await hass.config_entries.options.async_configure(
        result["flow_id"],
        user_input={CONF_ADD_ANOTHER: False},
    )

    assert result["type"] is FlowResultType.CREATE_ENTRY
    _assert_monitor_options(
        entry.options,
        [
            {
                CONF_NAME: "T81 ESPLANADE",
                CONF_STOP_ID: "3751",
                CONF_LINE_ID: "T81",
                CONF_DESTINATION: "NEERPEDE",
                CONF_LIMIT: 4,
            }
        ],
    )


async def test_options_flow_removes_then_adds_monitor(hass, bypass_discovery_data):
    """Test options flow can remove existing monitors and add a replacement."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        data=MOCK_CONFIG,
        entry_id="test",
        options={
            CONF_MONITORS: [
                {
                    CONF_MONITOR_ID: "monitor_old",
                    CONF_NAME: "Old T81",
                    CONF_STOP_ID: "3751",
                    CONF_LINE_ID: "T81",
                    CONF_DESTINATION: "NEERPEDE",
                    CONF_LIMIT: 3,
                }
            ]
        },
    )
    entry.add_to_hass(hass)

    await hass.config_entries.async_setup(entry.entry_id)
    result = await hass.config_entries.options.async_init(entry.entry_id)
    result = await hass.config_entries.options.async_configure(
        result["flow_id"],
        user_input={CONF_REMOVE_MONITORS: ["0"], CONF_ADD_ANOTHER: True},
    )

    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "line"

    result = await hass.config_entries.options.async_configure(
        result["flow_id"],
        user_input={CONF_LINE_ID: ""},
    )

    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert entry.options == {CONF_MONITORS: []}


async def test_options_flow_rejects_invalid_monitors(hass, error_on_discovery_data):
    """Test options flow rejects invalid manual monitor input."""
    entry = MockConfigEntry(domain=DOMAIN, data=MOCK_CONFIG, entry_id="test")
    entry.add_to_hass(hass)

    await hass.config_entries.async_setup(entry.entry_id)
    result = await hass.config_entries.options.async_init(entry.entry_id)
    result = await hass.config_entries.options.async_configure(
        result["flow_id"],
        user_input={
            CONF_NAME: "Missing stop",
            CONF_STOP_ID: "",
            CONF_LINE_ID: "",
            CONF_DESTINATION: "",
            CONF_LIMIT: 5,
            CONF_ADD_ANOTHER: False,
        },
    )

    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": "invalid_monitor"}
