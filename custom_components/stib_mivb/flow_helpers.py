"""Shared helpers for the config and options flows."""

from __future__ import annotations

from homeassistant.helpers import selector

from ._schema_compat import vol
from .const import (
    CONF_ADD_ANOTHER,
    CONF_DESTINATION,
    CONF_LIMIT,
    CONF_LINE_ID,
    CONF_NAME,
    CONF_STOP_ID,
)
from .schema_validation import vol

DEFAULT_LIMIT = 5
MAX_LIMIT = 50


def monitor_schema() -> vol.Schema:
    """Return the monitor setup form schema."""
    return vol.Schema(
        {
            vol.Optional(CONF_NAME, default=""): selector.TextSelector(),
            vol.Optional(CONF_STOP_ID, default=""): selector.TextSelector(),
            vol.Optional(CONF_LINE_ID, default=""): selector.TextSelector(),
            vol.Optional(CONF_DESTINATION, default=""): selector.TextSelector(),
            vol.Optional(CONF_LIMIT, default=DEFAULT_LIMIT): selector.NumberSelector(
                selector.NumberSelectorConfig(
                    min=1,
                    max=MAX_LIMIT,
                    mode=selector.NumberSelectorMode.BOX,
                )
            ),
            vol.Optional(CONF_ADD_ANOTHER, default=False): selector.BooleanSelector(),
        }
    )


def details_schema(
    *,
    default_name: str,
    default_destination: str,
    default_limit: int = DEFAULT_LIMIT,
) -> vol.Schema:
    """Return the selected monitor confirmation schema."""
    return vol.Schema(
        {
            vol.Required(CONF_NAME, default=default_name): selector.TextSelector(),
            vol.Optional(
                CONF_DESTINATION,
                default=default_destination,
            ): selector.TextSelector(),
            vol.Optional(CONF_LIMIT, default=default_limit): selector.NumberSelector(
                selector.NumberSelectorConfig(
                    min=1,
                    max=MAX_LIMIT,
                    mode=selector.NumberSelectorMode.BOX,
                )
            ),
        }
    )


def monitor_default_name(
    *,
    line_id: str,
    stop_name: str | None,
    stop_id: str | None,
    destination: str | None,
) -> str:
    """Return a human-friendly default monitor name."""
    stop_label = stop_name or stop_id or "Unknown stop"
    parts = [line_id, stop_label]
    if destination:
        parts.append(destination)
    return " - ".join(parts)
