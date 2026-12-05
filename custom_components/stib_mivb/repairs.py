"""Repairs issues for STIB-MIVB."""

from __future__ import annotations

from typing import cast

import probatio as vol
from homeassistant.components.repairs import RepairsFlow, RepairsFlowResult
from homeassistant.config_entries import ConfigEntry, ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.helpers import issue_registry as ir
from homeassistant.helpers.httpx_client import get_async_client

from .adapters.stib.api_client import (
    StibMivbApiClient,
    StibMivbApiError,
    StibMivbAuthError,
)
from .const import CONF_API_KEY, DOMAIN

INVALID_API_KEY_ISSUE = "invalid_api_key"


def _issue_id(entry: ConfigEntry) -> str:
    """Return the repairs issue ID for an entry."""
    return f"{INVALID_API_KEY_ISSUE}_{entry.entry_id}"


def async_create_invalid_api_key_issue(
    hass: HomeAssistant,
    entry: ConfigEntry,
) -> None:
    """Create a repairs issue for a rejected API key."""
    ir.async_create_issue(
        hass,
        DOMAIN,
        _issue_id(entry),
        is_fixable=True,
        is_persistent=True,
        data={"entry_id": entry.entry_id},
        severity=ir.IssueSeverity.ERROR,
        translation_key=INVALID_API_KEY_ISSUE,
        translation_placeholders={"entry_title": entry.title},
    )


def async_delete_invalid_api_key_issue(
    hass: HomeAssistant,
    entry: ConfigEntry,
) -> None:
    """Delete the rejected API key repairs issue for an entry."""
    ir.async_delete_issue(hass, DOMAIN, _issue_id(entry))


class InvalidApiKeyRepairFlow(RepairsFlow):
    """Repair flow for replacing a rejected API key."""

    def __init__(self, entry: ConfigEntry) -> None:
        """Initialize the repair flow."""
        super().__init__()
        self.entry = entry

    async def async_step_init(
        self,
        user_input: dict[str, str] | None = None,
    ) -> RepairsFlowResult:
        """Handle the API key replacement step."""
        errors: dict[str, str] = {}

        if user_input is not None:
            api_key = user_input[CONF_API_KEY]
            client = StibMivbApiClient(
                api_key,
                client=get_async_client(self.hass),
            )
            try:
                await client.async_get_data()
            except StibMivbAuthError:
                errors["base"] = "auth"
            except StibMivbApiError:
                errors["base"] = "cannot_connect"
            else:
                changed = self.hass.config_entries.async_update_entry(
                    self.entry,
                    data={**self.entry.data, CONF_API_KEY: api_key},
                )
                if not changed or self.entry.state is not ConfigEntryState.LOADED:
                    await self.hass.config_entries.async_reload(self.entry.entry_id)
                return self.async_create_entry(data={})

        return self.async_show_form(
            step_id="init",
            data_schema=vol.Schema({vol.Required(CONF_API_KEY): str}),
            errors=errors,
        )


async def async_create_fix_flow(
    hass: HomeAssistant,
    issue_id: str,
    data: dict[str, str | int | float | None] | None,
) -> RepairsFlow:
    """Create a repair flow for an issue."""
    assert issue_id.startswith(INVALID_API_KEY_ISSUE)
    assert data is not None
    entry_id = cast(str, data["entry_id"])
    entry = hass.config_entries.async_get_entry(entry_id)
    assert entry is not None
    return InvalidApiKeyRepairFlow(entry)
