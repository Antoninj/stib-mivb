"""Test STIB-MIVB setup process."""

from unittest.mock import AsyncMock, Mock, call, patch

import pytest
from homeassistant.config_entries import ConfigEntryAuthFailed, ConfigEntryState
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.exceptions import ConfigEntryNotReady
from homeassistant.helpers import issue_registry as ir
from homeassistant.helpers.update_coordinator import UpdateFailed
from pytest_homeassistant.common import MockConfigEntry

from custom_components.stib_mivb import async_setup_entry
from custom_components.stib_mivb.adapters.stib.api_client import (
    StibMivbApiError,
    StibMivbAuthError,
    StibMivbRateLimitError,
)
from custom_components.stib_mivb.const import (
    CONF_LINE_ID,
    CONF_MONITOR_ID,
    CONF_MONITORS,
    CONF_NAME,
    CONF_STOP_ID,
    DOMAIN,
)
from custom_components.stib_mivb.coordinator import (
    RATE_LIMIT_RETRY_INTERVAL,
    SCAN_INTERVAL,
    StibMivbDataUpdateCoordinator,
)
from custom_components.stib_mivb.domain.datasets import DatasetPage
from custom_components.stib_mivb.domain.models import WaitingTime
from custom_components.stib_mivb.repairs import INVALID_API_KEY_ISSUE

from .const import MOCK_CONFIG


# We can pass fixtures as defined in conftest.py to tell pytest to use the fixture
# for a given test. We can also leverage fixtures and mocks that are available in
# Home Assistant using the pytest_homeassistant plugin.
# Assertions allow you to verify that the return value of whatever is on the left
# side of the assertion matches with the right side.
async def test_setup_unload_and_reload_entry(hass, bypass_get_data):
    """Test entry setup and unload."""
    # Create a mock entry so we don't have to go through config flow
    config_entry = MockConfigEntry(domain=DOMAIN, data=MOCK_CONFIG, entry_id="test")
    config_entry.add_to_hass(hass)

    # Set up the entry and assert that the values set during setup are where we expect
    # them to be. Because we have patched the StibMivbDataUpdateCoordinator.async_get_data
    # call, no code from custom_components/stib_mivb/api.py actually runs.
    assert await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()
    assert DOMAIN in hass.data and config_entry.entry_id in hass.data[DOMAIN]
    assert (
        type(hass.data[DOMAIN][config_entry.entry_id]) == StibMivbDataUpdateCoordinator
    )

    # Reload the entry and assert that the data from above is still there
    await hass.config_entries.async_reload(config_entry.entry_id)
    await hass.async_block_till_done()
    assert DOMAIN in hass.data and config_entry.entry_id in hass.data[DOMAIN]
    assert (
        type(hass.data[DOMAIN][config_entry.entry_id]) == StibMivbDataUpdateCoordinator
    )

    # Unload the entry and verify that the data has been removed
    assert await hass.config_entries.async_unload(config_entry.entry_id)
    await hass.async_block_till_done()
    assert config_entry.entry_id not in hass.data[DOMAIN]


async def test_setup_entry_exception(hass, error_on_get_data):
    """Test ConfigEntryNotReady when API raises an exception during entry setup."""
    config_entry = MockConfigEntry(domain=DOMAIN, data=MOCK_CONFIG, entry_id="test")
    config_entry.add_to_hass(hass)

    # In this case we are testing the condition where async_setup_entry raises
    # ConfigEntryNotReady using the `error_on_get_data` fixture which simulates
    # an error.
    assert not await hass.config_entries.async_setup(config_entry.entry_id)
    assert config_entry.state is ConfigEntryState.SETUP_RETRY


async def test_setup_entry_auth_failure(hass):
    """Test ConfigEntryAuthFailed when the API key is rejected."""
    config_entry = MockConfigEntry(domain=DOMAIN, data=MOCK_CONFIG, entry_id="test")
    config_entry.add_to_hass(hass)

    with patch(
        "custom_components.stib_mivb.StibMivbApiClient.async_get_data",
        side_effect=StibMivbAuthError("auth"),
    ):
        with pytest.raises(ConfigEntryAuthFailed):
            await async_setup_entry(hass, config_entry)

    issue = ir.async_get(hass).async_get_issue(
        DOMAIN,
        f"{INVALID_API_KEY_ISSUE}_{config_entry.entry_id}",
    )
    assert issue is not None
    assert issue.is_persistent
    assert issue.is_fixable
    assert issue.data == {"entry_id": config_entry.entry_id}
    assert issue.severity is ir.IssueSeverity.ERROR
    assert issue.translation_key == INVALID_API_KEY_ISSUE
    assert issue.translation_placeholders == {"entry_title": "Mock Title"}


async def test_setup_entry_clears_api_key_repair_issue(hass, bypass_get_data):
    """Test successful setup clears a stale API key repair issue."""
    config_entry = MockConfigEntry(domain=DOMAIN, data=MOCK_CONFIG, entry_id="test")
    config_entry.add_to_hass(hass)
    issue_id = f"{INVALID_API_KEY_ISSUE}_{config_entry.entry_id}"

    ir.async_create_issue(
        hass,
        DOMAIN,
        issue_id,
        is_fixable=False,
        is_persistent=True,
        severity=ir.IssueSeverity.ERROR,
        translation_key=INVALID_API_KEY_ISSUE,
    )
    assert ir.async_get(hass).async_get_issue(DOMAIN, issue_id) is not None

    assert await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()

    assert ir.async_get(hass).async_get_issue(DOMAIN, issue_id) is None


async def test_coordinator_update_errors(hass):
    """Test coordinator update error handling."""
    config_entry = MockConfigEntry(domain=DOMAIN, data=MOCK_CONFIG, entry_id="test")
    config_entry.add_to_hass(hass)
    api_client = Mock()
    api_client.async_get_data = AsyncMock(side_effect=StibMivbAuthError("auth"))
    coordinator = StibMivbDataUpdateCoordinator(
        hass,
        entry=config_entry,
        client=api_client,
    )

    with pytest.raises(StibMivbAuthError):
        await coordinator._async_update_data()

    issue = ir.async_get(hass).async_get_issue(
        DOMAIN,
        f"{INVALID_API_KEY_ISSUE}_{config_entry.entry_id}",
    )
    assert issue is not None

    api_client.async_get_data = AsyncMock(side_effect=StibMivbApiError("error"))
    coordinator = StibMivbDataUpdateCoordinator(
        hass,
        entry=config_entry,
        client=api_client,
    )

    with pytest.raises(UpdateFailed):
        await coordinator._async_update_data()


async def test_coordinator_parses_waiting_times(hass):
    """Test coordinator exposes typed waiting-time data."""
    config_entry = MockConfigEntry(
        domain=DOMAIN,
        data=MOCK_CONFIG,
        options={
            CONF_MONITORS: [
                {
                    CONF_MONITOR_ID: "central",
                    CONF_NAME: "Central Station",
                    CONF_STOP_ID: "8122",
                    CONF_LINE_ID: "1",
                }
            ]
        },
    )
    config_entry.add_to_hass(hass)
    issue_id = f"{INVALID_API_KEY_ISSUE}_{config_entry.entry_id}"
    ir.async_create_issue(
        hass,
        DOMAIN,
        issue_id,
        is_fixable=False,
        is_persistent=True,
        severity=ir.IssueSeverity.ERROR,
        translation_key=INVALID_API_KEY_ISSUE,
    )
    api_client = Mock()
    departure = WaitingTime(
        stop_id="8122",
        stop_name="Central Station",
        line_id="1",
        destination="Gare de l'Ouest",
        minutes=3,
        expected_arrival=None,
    )
    api_client.async_get_waiting_times = AsyncMock(
        side_effect=[
            DatasetPage(total_count=1001),
            DatasetPage(results=[departure], total_count=1001),
        ]
    )
    coordinator = StibMivbDataUpdateCoordinator(
        hass,
        entry=config_entry,
        client=api_client,
    )

    data = await coordinator._async_update_data()

    assert ir.async_get(hass).async_get_issue(DOMAIN, issue_id) is None
    assert data == {"central": [departure]}
    assert api_client.async_get_waiting_times.await_args_list == [
        call(filters=[("8122", "1")], limit=1000),
        call(filters=[("8122", "1")], limit=1000, offset=1000),
    ]


async def test_options_flow_reloads_entry_once(hass, bypass_get_data):
    """Saving options reloads the config entry once without leaving listeners."""
    entry = MockConfigEntry(domain=DOMAIN, data=MOCK_CONFIG)
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)

    with (
        patch(
            "custom_components.stib_mivb.config_flow.async_get_discovery_data",
            side_effect=StibMivbApiError("offline"),
        ),
        patch.object(
            hass.config_entries, "async_reload", wraps=hass.config_entries.async_reload
        ) as reload_entry,
    ):
        for name in ("", "Central Station"):
            result = await hass.config_entries.options.async_init(entry.entry_id)
            with patch(
                "custom_components.stib_mivb.StibMivbApiClient.async_get_waiting_times",
                return_value=DatasetPage(),
            ):
                result = await hass.config_entries.options.async_configure(
                    result["flow_id"],
                    {CONF_NAME: name, CONF_STOP_ID: "8122" if name else ""},
                )
                assert result["type"] is FlowResultType.CREATE_ENTRY
                await hass.async_block_till_done()
            reload_entry.assert_awaited_once_with(entry.entry_id)
            reload_entry.reset_mock()
            assert entry.state is ConfigEntryState.LOADED
            assert not entry.update_listeners
    assert len(hass.data[DOMAIN][entry.entry_id].monitors) == 1


async def test_setup_entry_waits_after_quota_error(hass):
    """The startup credential probe uses the same delay on quota errors."""
    entry = MockConfigEntry(domain=DOMAIN, data=MOCK_CONFIG)
    entry.add_to_hass(hass)
    with (
        patch(
            "custom_components.stib_mivb.StibMivbApiClient.async_get_data",
            side_effect=StibMivbRateLimitError("quota exceeded"),
        ),
        pytest.raises(ConfigEntryNotReady) as error,
    ):
        await async_setup_entry(hass, entry)

    assert error.value.retry_after == 900
    assert entry.entry_id not in hass.data[DOMAIN]


async def test_coordinator_backs_off_until_quota_recovers(hass, caplog):
    """Keep the longer refresh interval until an API request succeeds."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        data=MOCK_CONFIG,
        options={
            CONF_MONITORS: [
                {
                    CONF_MONITOR_ID: "central",
                    CONF_NAME: "Central Station",
                    CONF_STOP_ID: "8122",
                    CONF_LINE_ID: "1",
                },
            ]
        },
    )
    entry.add_to_hass(hass)
    api = Mock(
        async_get_waiting_times=AsyncMock(
            side_effect=[
                StibMivbRateLimitError("quota exceeded"),
                StibMivbRateLimitError("quota exceeded"),
                StibMivbApiError("temporarily offline"),
                DatasetPage(),
            ]
        )
    )
    caplog.set_level("INFO", logger="custom_components.stib_mivb")
    coordinator = StibMivbDataUpdateCoordinator(hass, entry=entry, client=api)

    for _ in range(2):
        with pytest.raises(UpdateFailed) as error:
            await coordinator._async_update_data()
        assert error.value.retry_after == 900
        assert coordinator.update_interval == RATE_LIMIT_RETRY_INTERVAL

    with pytest.raises(UpdateFailed, match="temporarily offline"):
        await coordinator._async_update_data()
    assert coordinator.update_interval == RATE_LIMIT_RETRY_INTERVAL
    assert caplog.text.count("Backing off for 15 minutes") == 1

    assert await coordinator._async_update_data() == {"central": []}
    assert coordinator.update_interval == SCAN_INTERVAL
    assert "quota recovered" in caplog.text
