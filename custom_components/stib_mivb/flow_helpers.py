"""Shared form fields for departure monitors."""

from __future__ import annotations

import probatio as vol
from homeassistant.data_entry_flow import section
from homeassistant.helpers import selector

from .const import CONF_DESTINATION, CONF_LIMIT, CONF_LINE_ID, CONF_NAME, CONF_STOP_ID
from .domain.models import DepartureMonitor

DEFAULT_LIMIT = 5
MAX_LIMIT = 50
DEPARTURE_OPTIONS = "departure_options"
CHANGE_ROUTE = "change_route"


def monitor_schema(
    *,
    previous: DepartureMonitor | None,
    default_name: str = "",
    default_destination: str | None = None,
    manual: bool = False,
    can_change_route: bool = False,
) -> vol.Schema:
    """Describe a monitor, with route fields visible during manual setup."""
    fields: dict[vol.Required | vol.Optional, object] = {
        vol.Required(CONF_NAME, default=default_name): selector.TextSelector()
    }
    if manual:
        default_destination = previous.destination if previous else None
        fields = {
            vol.Required(
                CONF_NAME, default=previous.name if previous else ""
            ): selector.TextSelector(),
            vol.Required(
                CONF_STOP_ID, default=previous.stop_id if previous else ""
            ): selector.TextSelector(),
            vol.Optional(
                CONF_LINE_ID, default=(previous.line_id or "") if previous else ""
            ): selector.TextSelector(),
        }

    fields[
        vol.Optional(CONF_LIMIT, default=previous.limit if previous else DEFAULT_LIMIT)
    ] = selector.NumberSelector(
        selector.NumberSelectorConfig(
            min=1, max=MAX_LIMIT, step=1, mode=selector.NumberSelectorMode.BOX
        )
    )
    if can_change_route:
        fields[vol.Optional(CHANGE_ROUTE, default=False)] = selector.BooleanSelector()

    return vol.Schema(
        {
            **fields,
            vol.Required(DEPARTURE_OPTIONS, default=dict): section(
                vol.Schema(
                    {
                        vol.Optional(
                            CONF_DESTINATION,
                            default=default_destination or "",
                        ): selector.TextSelector(),
                    }
                ),
                {"collapsed": True},
            ),
        }
    )


def monitor_default_name(
    *, line_id: str, stop_name: str | None, stop_id: str, destination: str | None
) -> str:
    """Return a human-friendly default monitor name."""
    parts = [line_id, stop_name or stop_id]
    if destination:
        parts.append(destination)
    return " - ".join(parts)
