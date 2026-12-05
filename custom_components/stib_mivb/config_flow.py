"""Set up the STIB-MIVB account and departure monitors."""

from __future__ import annotations

from typing import Any
from uuid import uuid4

import probatio as vol
from homeassistant.config_entries import (
    SOURCE_RECONFIGURE,
    ConfigEntry,
    ConfigFlow,
    ConfigFlowResult,
    ConfigSubentryFlow,
    SubentryFlowResult,
)
from homeassistant.core import callback
from homeassistant.helpers import selector
from homeassistant.helpers.httpx_client import get_async_client
from pydantic import ValidationError

from .adapters.ha.monitor_options import (
    monitor_from_form,
    monitor_from_subentry,
    monitor_to_option,
)
from .adapters.stib.api_client import (
    StibMivbApiClient,
    StibMivbApiError,
    StibMivbAuthError,
)
from .application.discovery import (
    DirectionChoice,
    StibMivbDiscoveryData,
    StopChoice,
    async_get_discovery_data,
    direction_label,
)
from .const import (
    CONF_API_KEY,
    CONF_DESTINATION,
    CONF_LIMIT,
    CONF_LINE_ID,
    CONF_SELECTED_DIRECTION,
    CONF_STOP_ID,
    CONFIG_ENTRY_VERSION,
    DOMAIN,
    MONITOR_SUBENTRY,
    NAME,
)
from .domain.models import DepartureMonitor
from .flow_helpers import DEPARTURE_OPTIONS, monitor_default_name, monitor_schema


class StibMivbFlowHandler(ConfigFlow, domain=DOMAIN):
    """Set up an account shared by its departure monitors."""

    VERSION = CONFIG_ENTRY_VERSION

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Check the API key and create the account."""
        errors: dict[str, str] = {}
        if user_input is not None:
            api_key = user_input[CONF_API_KEY].strip()
            api = StibMivbApiClient(api_key, client=get_async_client(self.hass))
            try:
                await api.async_get_data()
            except StibMivbAuthError:
                errors["base"] = "auth"
            except StibMivbApiError:
                errors["base"] = "cannot_connect"
            else:
                return self.async_create_entry(title=NAME, data={CONF_API_KEY: api_key})

        return self.async_show_form(
            step_id="user",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_API_KEY): selector.TextSelector(
                        selector.TextSelectorConfig(
                            type=selector.TextSelectorType.PASSWORD
                        )
                    )
                }
            ),
            errors=errors,
        )

    @classmethod
    @callback
    def async_get_supported_subentry_types(
        cls, config_entry: ConfigEntry
    ) -> dict[str, type[ConfigSubentryFlow]]:
        """Expose Home Assistant's add, reconfigure, and remove controls."""
        return {MONITOR_SUBENTRY: DepartureMonitorFlow}


class DepartureMonitorFlow(ConfigSubentryFlow):
    """Create or change one departure monitor."""

    def __init__(self) -> None:
        """Initialize the route selection."""
        self._discovery: StibMivbDiscoveryData | None = None
        self._previous: DepartureMonitor | None = None
        self._line_id: str | None = None
        self._direction: DirectionChoice | None = None
        self._stop: StopChoice | None = None
        self._discovery_unavailable = False

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> SubentryFlowResult:
        """Choose how to find a stop."""
        return self.async_show_menu(
            step_id="user", menu_options=["by_stop", "by_line", "manual"]
        )

    async def async_step_reconfigure(
        self, user_input: dict[str, Any] | None = None
    ) -> SubentryFlowResult:
        """Choose which part of an existing monitor to change."""
        self._previous = monitor_from_subentry(self._get_reconfigure_subentry())
        return self.async_show_menu(
            step_id="reconfigure",
            menu_options=["details", "by_stop", "by_line", "manual"],
        )

    async def _async_discover(self) -> StibMivbDiscoveryData | None:
        if self._discovery is None and not self._discovery_unavailable:
            api = StibMivbApiClient(
                self._get_entry().data[CONF_API_KEY], client=get_async_client(self.hass)
            )
            try:
                discovery = await async_get_discovery_data(api)
            except StibMivbApiError:
                self._discovery_unavailable = True
            else:
                if discovery.stops:
                    self._discovery = discovery
                else:
                    self._discovery_unavailable = True
        return self._discovery

    async def async_step_by_stop(
        self, user_input: dict[str, Any] | None = None
    ) -> SubentryFlowResult:
        """Find a stop by name or ID."""
        discovery = await self._async_discover()
        if discovery is None:
            return await self.async_step_manual()
        if user_input is not None:
            self._stop = discovery.stops[user_input[CONF_STOP_ID]]
            return await self.async_step_route_at_stop()

        return self.async_show_form(
            step_id="by_stop",
            data_schema=_choice_schema(
                CONF_STOP_ID,
                [
                    {"value": stop.stop_id, "label": stop.label}
                    for stop in discovery.stops.values()
                ],
                drop_down=True,
            ),
            last_step=False,
        )

    async def async_step_route_at_stop(
        self, user_input: dict[str, Any] | None = None
    ) -> SubentryFlowResult:
        """Choose a line and direction serving the selected stop."""
        assert self._discovery is not None and self._stop is not None
        directions = self._discovery.directions_for_stop(self._stop.stop_id)
        if len(directions) == 1:
            self._direction = directions[0]
            return await self.async_step_details()
        if user_input is not None:
            self._direction = next(
                direction
                for direction in directions
                if direction.key == user_input[CONF_SELECTED_DIRECTION]
            )
            return await self.async_step_details()

        return self.async_show_form(
            step_id="route_at_stop",
            data_schema=_choice_schema(
                CONF_SELECTED_DIRECTION,
                [
                    {
                        "value": direction.key,
                        "label": f"{direction.line_id} · {direction_label(direction)}",
                    }
                    for direction in directions
                ],
            ),
            description_placeholders={"stop": self._stop.label},
            last_step=False,
        )

    async def async_step_by_line(
        self, user_input: dict[str, Any] | None = None
    ) -> SubentryFlowResult:
        """Find stops by line."""
        discovery = await self._async_discover()
        if discovery is None:
            return await self.async_step_manual()
        if user_input is not None:
            self._line_id = user_input[CONF_LINE_ID]
            return await self.async_step_direction()

        return self.async_show_form(
            step_id="by_line",
            data_schema=_choice_schema(
                CONF_LINE_ID,
                [
                    {"value": line.line_id, "label": line.label}
                    for line in discovery.lines
                ],
                drop_down=True,
            ),
            last_step=False,
        )

    async def async_step_direction(
        self, user_input: dict[str, Any] | None = None
    ) -> SubentryFlowResult:
        """Choose the direction on the selected line."""
        assert self._discovery is not None and self._line_id is not None
        directions = self._discovery.directions_for_line(self._line_id)
        if len(directions) == 1:
            self._direction = directions[0]
            return await self.async_step_stop_on_route()
        if user_input is not None:
            self._direction = next(
                direction
                for direction in directions
                if direction.key == user_input[CONF_SELECTED_DIRECTION]
            )
            return await self.async_step_stop_on_route()
        return self.async_show_form(
            step_id="direction",
            data_schema=_choice_schema(
                CONF_SELECTED_DIRECTION,
                [
                    {"value": direction.key, "label": direction_label(direction)}
                    for direction in directions
                ],
            ),
            last_step=False,
        )

    async def async_step_stop_on_route(
        self, user_input: dict[str, Any] | None = None
    ) -> SubentryFlowResult:
        """Choose a stop along the selected line and direction."""
        assert self._discovery is not None and self._direction is not None
        stops = {
            stop.stop_id: stop
            for stop in self._discovery.stops_for_direction(self._direction.key)
        }
        if user_input is not None:
            self._stop = stops[user_input[CONF_STOP_ID]]
            return await self.async_step_details()
        return self.async_show_form(
            step_id="stop_on_route",
            data_schema=_choice_schema(
                CONF_STOP_ID,
                [
                    {"value": stop.stop_id, "label": stop.label}
                    for stop in stops.values()
                ],
                drop_down=True,
            ),
            last_step=False,
        )

    async def async_step_details(
        self, user_input: dict[str, Any] | None = None
    ) -> SubentryFlowResult:
        """Confirm the monitor name and departure settings."""
        previous = self._previous
        if self._stop is not None and self._direction is not None:
            line_id = self._direction.line_id
            stop_id = self._stop.stop_id
            default_name = (
                previous.name
                if previous
                else monitor_default_name(
                    line_id=line_id,
                    stop_name=self._stop.name,
                    stop_id=stop_id,
                    destination=self._direction.destination,
                )
            )
            stop_label = self._stop.label
        else:
            assert previous is not None
            line_id, stop_id = previous.line_id, previous.stop_id
            default_name = previous.name
            stop_label = stop_id

        if (
            user_input is not None
            and (
                result := self._save_monitor(
                    {**user_input, CONF_STOP_ID: stop_id, CONF_LINE_ID: line_id}
                )
            )
            is not None
        ):
            return result

        return self.async_show_form(
            step_id="details",
            data_schema=monitor_schema(previous=previous, default_name=default_name),
            description_placeholders={"stop": stop_label, "line": line_id or "—"},
            errors={"base": "invalid_monitor"} if user_input is not None else {},
        )

    async def async_step_manual(
        self, user_input: dict[str, Any] | None = None
    ) -> SubentryFlowResult:
        """Enter a stop ID without using the static datasets."""
        if (
            user_input is not None
            and (result := self._save_monitor(user_input)) is not None
        ):
            return result
        errors: dict[str, str] = {}
        if user_input is not None:
            errors["base"] = "invalid_monitor"
        elif self._discovery_unavailable:
            errors["base"] = "discovery_unavailable"
        return self.async_show_form(
            step_id="manual",
            data_schema=monitor_schema(previous=self._previous, manual=True),
            errors=errors,
        )

    @callback
    def _save_monitor(self, user_input: dict[str, Any]) -> SubentryFlowResult | None:
        previous = self._previous
        try:
            defaults = (
                {CONF_DESTINATION: previous.destination, CONF_LIMIT: previous.limit}
                if previous
                else {}
            )
            monitor = monitor_from_form(
                {**defaults, **user_input, **user_input.get(DEPARTURE_OPTIONS, {})},
                monitor_id=previous.monitor_id if previous else uuid4().hex,
            )
        except ValidationError:
            return None

        data = monitor_to_option(monitor)
        if self.source == SOURCE_RECONFIGURE:
            return self.async_update_and_abort(
                self._get_entry(),
                self._get_reconfigure_subentry(),
                title=monitor.name,
                data=data,
            )
        return self.async_create_entry(
            title=monitor.name, data=data, unique_id=monitor.monitor_id
        )


def _choice_schema(
    field: str, options: list[selector.SelectOptionDict], *, drop_down: bool = False
) -> vol.Schema:
    mode = selector.SelectSelectorMode.LIST
    if drop_down or len(options) >= 6:
        mode = selector.SelectSelectorMode.DROPDOWN
    return vol.Schema(
        {
            vol.Required(field): selector.SelectSelector(
                selector.SelectSelectorConfig(options=options, mode=mode)
            )
        }
    )
