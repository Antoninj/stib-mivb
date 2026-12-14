"""Set up the STIB-MIVB account and departure monitors."""

from __future__ import annotations

from collections.abc import Mapping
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
from homeassistant.helpers import entity_registry as er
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
    transport_mode_symbol,
)
from .const import (
    CONF_API_KEY,
    CONF_DESTINATION,
    CONF_LIMIT,
    CONF_LINE_ID,
    CONF_NAME,
    CONF_SELECTED_DIRECTION,
    CONF_STOP_ID,
    CONFIG_ENTRY_VERSION,
    DOMAIN,
    MONITOR_SUBENTRY,
    NAME,
)
from .domain.models import DepartureMonitor
from .flow_helpers import (
    CHANGE_ROUTE,
    DEPARTURE_OPTIONS,
    monitor_default_name,
    monitor_schema,
)

_API_KEY_SCHEMA = vol.Schema(
    {
        vol.Required(CONF_API_KEY): selector.TextSelector(
            selector.TextSelectorConfig(type=selector.TextSelectorType.PASSWORD)
        )
    }
)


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
            if (error := await self._async_check_api_key(api_key)) is None:
                return self.async_create_entry(title=NAME, data={CONF_API_KEY: api_key})
            errors["base"] = error

        return self.async_show_form(
            step_id="user", data_schema=_API_KEY_SCHEMA, errors=errors
        )

    async def async_step_reauth(
        self, entry_data: Mapping[str, Any]
    ) -> ConfigFlowResult:
        """Open the replacement API key form after an authentication failure."""
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Validate a replacement API key and reload the existing account."""
        errors: dict[str, str] = {}
        if user_input is not None:
            api_key = user_input[CONF_API_KEY].strip()
            if (error := await self._async_check_api_key(api_key)) is None:
                return self.async_update_reload_and_abort(
                    self._get_reauth_entry(), data_updates={CONF_API_KEY: api_key}
                )
            errors["base"] = error

        return self.async_show_form(
            step_id="reauth_confirm", data_schema=_API_KEY_SCHEMA, errors=errors
        )

    async def _async_check_api_key(self, api_key: str) -> str | None:
        """Return the form error for a rejected key or an unavailable API."""
        api = StibMivbApiClient(api_key, client=get_async_client(self.hass))
        try:
            await api.async_get_data()
        except StibMivbAuthError:
            return "auth"
        except StibMivbApiError:
            return "cannot_connect"
        return None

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
        self._stop: StopChoice | None = None
        self._line_id: str | None = None
        self._direction: DirectionChoice | None = None
        self._discovery_unavailable = False

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> SubentryFlowResult:
        """Open the line picker directly."""
        return await self.async_step_by_line(user_input)

    async def async_step_reconfigure(
        self, user_input: dict[str, Any] | None = None
    ) -> SubentryFlowResult:
        """Open the current departure monitor details."""
        self._previous = monitor_from_subentry(self._get_reconfigure_subentry())
        return await self.async_step_details(user_input)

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

    @callback
    def _save_route(self, direction: DirectionChoice) -> SubentryFlowResult:
        """Save the selected route with a matching generated name."""
        assert self._stop is not None
        name = monitor_default_name(
            line_id=direction.line_id,
            stop_name=self._stop.name,
            stop_id=self._stop.stop_id,
            destination=direction.destination,
        )
        result = self._save_monitor(
            {
                CONF_NAME: f"{transport_mode_symbol(direction.mode)} {name}".strip(),
                CONF_STOP_ID: self._stop.stop_id,
                CONF_LINE_ID: direction.line_id,
                CONF_DESTINATION: direction.destination,
            }
        )
        assert result is not None
        return result

    async def async_step_by_line(
        self, user_input: dict[str, Any] | None = None
    ) -> SubentryFlowResult:
        """Find stops by line."""
        discovery = await self._async_discover()
        if discovery is None:
            return await self.async_step_manual()
        # The searchable picker shows the submitted value after selection.
        line_ids_by_label = {line.label: line.line_id for line in discovery.lines}
        if user_input is not None:
            selection = user_input[CONF_LINE_ID]
            line_id = line_ids_by_label.get(selection, selection)
            if discovery.directions_for_line(line_id):
                self._line_id = line_id
                return await self.async_step_direction()

        return self.async_show_form(
            step_id="by_line",
            data_schema=_choice_schema(
                CONF_LINE_ID,
                [
                    {"value": line.label, "label": line.label}
                    for line in discovery.lines
                ],
                searchable=True,
            ),
            errors={CONF_LINE_ID: "invalid_line_choice"}
            if user_input is not None
            else {},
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
        stop_ids_by_label = {stop.label: stop.stop_id for stop in stops.values()}
        if user_input is not None:
            selection = user_input[CONF_STOP_ID]
            self._stop = stops.get(stop_ids_by_label.get(selection, selection))
            if self._stop is not None:
                return self._save_route(self._direction)
        return self.async_show_form(
            step_id="stop_on_route",
            data_schema=_choice_schema(
                CONF_STOP_ID,
                [{"value": stop.label, "label": stop.label} for stop in stops.values()],
                searchable=True,
            ),
            errors={CONF_STOP_ID: "invalid_stop_choice"}
            if user_input is not None
            else {},
            last_step=True,
        )

    async def async_step_details(
        self, user_input: dict[str, Any] | None = None
    ) -> SubentryFlowResult:
        """Edit an existing monitor or open the route picker."""
        previous = self._previous
        assert previous is not None
        if user_input and user_input.get(CHANGE_ROUTE):
            self._previous = previous.model_copy(
                update={
                    "name": user_input.get(CONF_NAME, previous.name).strip()
                    or previous.name,
                    "limit": user_input.get(CONF_LIMIT, previous.limit),
                }
            )
            return await self.async_step_by_line()

        line_id, stop_id = previous.line_id, previous.stop_id
        entity_id = er.async_get(self.hass).async_get_entity_id(
            "sensor", DOMAIN, f"{self._get_entry().entry_id}_{previous.monitor_id}"
        )
        state = self.hass.states.get(entity_id) if entity_id else None
        stop_label = (state.attributes.get("stop_name") if state else None) or stop_id

        if (
            user_input is not None
            and (
                result := self._save_monitor(
                    {
                        **user_input,
                        CONF_STOP_ID: stop_id,
                        CONF_LINE_ID: line_id,
                    }
                )
            )
            is not None
        ):
            return result

        return self.async_show_form(
            step_id="details",
            data_schema=monitor_schema(
                previous=previous,
                default_name=previous.name,
                default_destination=previous.destination,
                can_change_route=True,
            ),
            description_placeholders={
                "stop": stop_label,
                "line": line_id or "—",
                "destination": previous.destination or "—",
            },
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
    field: str, options: list[selector.SelectOptionDict], *, searchable: bool = False
) -> vol.Schema:
    mode = selector.SelectSelectorMode.LIST
    if searchable or len(options) >= 6:
        mode = selector.SelectSelectorMode.DROPDOWN
    return vol.Schema(
        {
            vol.Required(field): selector.SelectSelector(
                selector.SelectSelectorConfig(
                    options=options, mode=mode, custom_value=searchable
                )
            )
        }
    )
