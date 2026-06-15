"""Tests for STIB-MIVB repairs."""

from unittest.mock import patch

from homeassistant import data_entry_flow
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.stib_mivb.adapters.stib.api_client import StibMivbAuthError
from custom_components.stib_mivb.const import CONF_API_KEY, DOMAIN
from custom_components.stib_mivb.domain.datasets import DatasetPage
from custom_components.stib_mivb.repairs import (
    INVALID_API_KEY_ISSUE,
    async_create_fix_flow,
)

from .const import MOCK_CONFIG


async def test_invalid_api_key_repair_flow_rejects_invalid_key(hass):
    """Test the invalid API key repair flow handles rejected replacement keys."""
    config_entry = MockConfigEntry(domain=DOMAIN, data=MOCK_CONFIG, entry_id="test")
    config_entry.add_to_hass(hass)

    flow = await async_create_fix_flow(
        hass,
        f"{INVALID_API_KEY_ISSUE}_{config_entry.entry_id}",
        {"entry_id": config_entry.entry_id},
    )
    flow.hass = hass

    with patch(
        "custom_components.stib_mivb.repairs.StibMivbApiClient.async_get_data",
        side_effect=StibMivbAuthError("auth"),
    ):
        result = await flow.async_step_init({CONF_API_KEY: "bad"})

    assert result["type"] is data_entry_flow.FlowResultType.FORM
    assert result["errors"] == {"base": "auth"}
    assert config_entry.data[CONF_API_KEY] == MOCK_CONFIG[CONF_API_KEY]


async def test_invalid_api_key_repair_flow_updates_key(hass):
    """Test the invalid API key repair flow updates the config entry."""
    config_entry = MockConfigEntry(domain=DOMAIN, data=MOCK_CONFIG, entry_id="test")
    config_entry.add_to_hass(hass)

    flow = await async_create_fix_flow(
        hass,
        f"{INVALID_API_KEY_ISSUE}_{config_entry.entry_id}",
        {"entry_id": config_entry.entry_id},
    )
    flow.hass = hass

    with (
        patch(
            "custom_components.stib_mivb.repairs.StibMivbApiClient.async_get_data",
            return_value=DatasetPage(results=[], total_count=0),
        ),
        patch.object(hass.config_entries, "async_reload") as async_reload,
    ):
        result = await flow.async_step_init({CONF_API_KEY: "new_api_key"})

    assert result["type"] is data_entry_flow.FlowResultType.CREATE_ENTRY
    assert config_entry.data[CONF_API_KEY] == "new_api_key"
    async_reload.assert_awaited_once_with(config_entry.entry_id)
