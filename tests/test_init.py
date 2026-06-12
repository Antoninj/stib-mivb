"""Test STIB-MIVB setup process."""

from unittest.mock import AsyncMock, Mock, patch

import pytest
from homeassistant.config_entries import ConfigEntryAuthFailed, ConfigEntryState
from homeassistant.helpers.update_coordinator import UpdateFailed
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.stib_mivb import (
    async_reload_entry,
    async_setup_entry,
)
from custom_components.stib_mivb.api import StibMivbApiError, StibMivbAuthError
from custom_components.stib_mivb.const import DOMAIN
from custom_components.stib_mivb.coordinator import StibMivbDataUpdateCoordinator

from .const import MOCK_CONFIG


# We can pass fixtures as defined in conftest.py to tell pytest to use the fixture
# for a given test. We can also leverage fixtures and mocks that are available in
# Home Assistant using the pytest_homeassistant_custom_component plugin.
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


async def test_coordinator_update_errors(hass):
    """Test coordinator update error handling."""
    api_client = Mock()
    api_client.async_get_data = AsyncMock(side_effect=StibMivbAuthError("auth"))
    coordinator = StibMivbDataUpdateCoordinator(hass, client=api_client)

    with pytest.raises(StibMivbAuthError):
        await coordinator._async_update_data()

    api_client.async_get_data = AsyncMock(side_effect=StibMivbApiError("error"))
    coordinator = StibMivbDataUpdateCoordinator(hass, client=api_client)

    with pytest.raises(UpdateFailed):
        await coordinator._async_update_data()


async def test_coordinator_parses_waiting_times(hass):
    """Test coordinator exposes typed waiting-time data."""
    api_client = Mock()
    api_client.async_get_data = AsyncMock(
        return_value={
            "results": [
                {
                    "pointid": "8122",
                    "stop_name": "Central Station",
                    "lineid": "1",
                    "destination": "Gare de l'Ouest",
                    "passingtimes": [
                        {
                            "message": "3",
                            "expectedArrivalTime": "2026-06-12T10:03:00+00:00",
                        }
                    ],
                }
            ],
            "total_count": 1,
        }
    )
    coordinator = StibMivbDataUpdateCoordinator(hass, client=api_client)

    data = await coordinator._async_update_data()

    assert len(data) == 1
    assert data[0].stop_id == "8122"
    assert data[0].stop_name == "Central Station"
    assert data[0].line_id == "1"
    assert data[0].destination == "Gare de l'Ouest"
    assert data[0].minutes == 3


async def test_async_reload_entry(hass, bypass_get_data):
    """Test the explicit reload helper."""
    config_entry = MockConfigEntry(domain=DOMAIN, data=MOCK_CONFIG, entry_id="test")
    config_entry.add_to_hass(hass)

    assert await hass.config_entries.async_setup(config_entry.entry_id)
    await async_reload_entry(hass, config_entry)
