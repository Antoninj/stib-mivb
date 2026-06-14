"""Adds config flow for STIB-MIVB."""

from uuid import uuid4

import voluptuous as vol
from homeassistant import config_entries
from homeassistant.core import callback
from homeassistant.helpers import selector
from homeassistant.helpers.httpx_client import get_async_client
from pydantic import ValidationError

from .api import StibMivbApiClient, StibMivbApiError, StibMivbAuthError
from .const import (
    CONF_ADD_ANOTHER,
    CONF_API_KEY,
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
from .discovery import async_get_discovery_data, direction_label
from .monitors import DepartureMonitor, monitor_to_option, monitors_from_entry

DEFAULT_LIMIT = 5
MAX_LIMIT = 50


class StibMivbFlowHandler(config_entries.ConfigFlow, domain=DOMAIN):
    """Config flow for stib_mivb."""

    VERSION = 1
    CONNECTION_CLASS = config_entries.CONN_CLASS_CLOUD_POLL

    def __init__(self):
        """Initialize."""
        self._errors = {}
        self._data = {}
        self._monitors = []
        self._api = None
        self._discovery = None
        self._selected_line_id = None
        self._selected_direction = None
        self._selected_stop_id = None

    async def async_step_user(self, user_input=None):
        """Handle a flow initialized by the user."""
        self._errors = {}

        # Uncomment the next 2 lines if only a single instance of the integration is allowed:
        # if self._async_current_entries():
        #     return self.async_abort(reason="single_instance_allowed")

        if user_input is not None:
            valid = await self._test_credentials(user_input[CONF_API_KEY])
            if valid:
                self._data = user_input
                await self._load_discovery_data()
                if self._discovery is None:
                    return await self.async_step_manual_monitor()
                return await self.async_step_line()

            return await self._show_config_form(user_input)

        return await self._show_config_form(user_input)

    @staticmethod
    @callback
    def async_get_options_flow(config_entry):  # pylint: disable=unused-argument
        return StibMivbOptionsFlowHandler()

    async def _show_config_form(self, user_input):  # pylint: disable=unused-argument
        """Show the configuration form to edit location data."""
        return self.async_show_form(
            step_id="user",
            data_schema=vol.Schema({vol.Required(CONF_API_KEY): str}),
            errors=self._errors,
        )

    async def _test_credentials(self, api_key):
        """Return true if credentials are valid."""
        try:
            client = StibMivbApiClient(api_key, client=get_async_client(self.hass))
            await client.async_get_data()
            self._api = client
            return True
        except StibMivbAuthError:
            self._errors["base"] = "auth"
        except StibMivbApiError:
            self._errors["base"] = "cannot_connect"
        return False

    async def _load_discovery_data(self) -> None:
        """Load static setup discovery data."""
        if self._api is None:
            return
        try:
            self._discovery = await async_get_discovery_data(self._api)
        except StibMivbApiError:
            self._discovery = None
        except KeyError, ValueError:
            self._discovery = None

    async def async_step_line(self, user_input=None):
        """Select a line for a departure monitor."""
        if self._discovery is None:
            return await self.async_step_manual_monitor(user_input)
        if user_input is not None:
            line_id = user_input[CONF_LINE_ID]
            if line_id == "":
                return self._create_entry()
            self._selected_line_id = line_id
            return await self.async_step_direction()

        return self.async_show_form(
            step_id="line",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_LINE_ID): selector.SelectSelector(
                        selector.SelectSelectorConfig(
                            options=[{"value": "", "label": "Finish setup"}]
                            + [
                                {"value": line.line_id, "label": line.label}
                                for line in self._discovery.lines
                            ],
                            mode=selector.SelectSelectorMode.DROPDOWN,
                        )
                    )
                }
            ),
        )

    async def async_step_direction(self, user_input=None):
        """Select a direction for a departure monitor."""
        if self._discovery is None or self._selected_line_id is None:
            return await self.async_step_manual_monitor(user_input)
        directions = self._discovery.directions_for_line(self._selected_line_id)
        if user_input is not None:
            self._selected_direction = user_input[CONF_SELECTED_DIRECTION]
            return await self.async_step_stop()

        return self.async_show_form(
            step_id="direction",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_SELECTED_DIRECTION): selector.SelectSelector(
                        selector.SelectSelectorConfig(
                            options=[
                                {
                                    "value": direction.key,
                                    "label": direction_label(direction),
                                }
                                for direction in directions
                            ],
                            mode=selector.SelectSelectorMode.DROPDOWN,
                        )
                    )
                }
            ),
        )

    async def async_step_stop(self, user_input=None):
        """Select a stop for a departure monitor."""
        if self._discovery is None or self._selected_direction is None:
            return await self.async_step_manual_monitor(user_input)
        stops = self._discovery.stops_for_direction(self._selected_direction)
        if user_input is not None:
            self._selected_stop_id = user_input[CONF_STOP_ID]
            return await self.async_step_details()

        return self.async_show_form(
            step_id="stop",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_STOP_ID): selector.SelectSelector(
                        selector.SelectSelectorConfig(
                            options=[
                                {
                                    "value": stop.stop_id,
                                    "label": stop.label,
                                }
                                for stop in stops
                            ],
                            mode=selector.SelectSelectorMode.DROPDOWN,
                        )
                    )
                }
            ),
        )

    async def async_step_details(self, user_input=None):
        """Confirm monitor details before saving it."""
        if (
            self._discovery is None
            or self._selected_direction is None
            or self._selected_stop_id is None
        ):
            return await self.async_step_manual_monitor(user_input)
        direction = self._discovery.direction_by_key(self._selected_direction)
        if direction is None:
            return await self.async_step_line()
        stop = self._selected_stop()
        default_name = self._unique_monitor_name(
            _monitor_default_name(
                line_id=direction.line_id,
                stop_name=stop.name if stop else None,
                stop_id=self._selected_stop_id,
                destination=direction.destination,
            )
        )

        if user_input is not None:
            monitor = self._parse_monitor(
                {
                    **user_input,
                    CONF_STOP_ID: self._selected_stop_id,
                    CONF_LINE_ID: direction.line_id,
                }
            )
            if monitor is not None:
                self._monitors.append(monitor)
                return await self.async_step_more_monitors()

        return self.async_show_form(
            step_id="details",
            data_schema=_details_schema(
                default_name=default_name,
                default_destination="",
            ),
            errors=self._errors,
        )

    async def async_step_more_monitors(self, user_input=None):
        """Ask whether to add another monitor."""
        if user_input is not None:
            if user_input[CONF_ADD_ANOTHER]:
                self._selected_line_id = None
                self._selected_direction = None
                self._selected_stop_id = None
                return await self.async_step_line()
            return self._create_entry()

        return self.async_show_form(
            step_id="more_monitors",
            data_schema=vol.Schema(
                {
                    vol.Required(
                        CONF_ADD_ANOTHER,
                        default=False,
                    ): selector.BooleanSelector()
                }
            ),
        )

    async def async_step_manual_monitor(self, user_input=None):
        """Handle departure monitor setup."""
        self._errors = {}

        if user_input is not None:
            monitor = self._parse_monitor(user_input)
            if monitor is None and not self._errors:
                return self._create_entry()
            if monitor is not None:
                self._monitors.append(monitor)
                if user_input.get(CONF_ADD_ANOTHER):
                    return await self._show_monitor_form()
                return self._create_entry()

        return await self._show_monitor_form()

    async def async_step_monitor(self, user_input=None):
        """Handle manual departure monitor setup fallback."""
        return await self.async_step_manual_monitor(user_input)

    def _create_entry(self):
        """Create the config entry with collected options."""
        return self.async_create_entry(
            title="STIB-MIVB",
            data=self._data,
            options={
                CONF_MONITORS: [
                    monitor_to_option(monitor) for monitor in self._monitors
                ]
            },
        )

    def _parse_monitor(self, user_input):
        """Parse one monitor form submission."""
        name = user_input.get(CONF_NAME, "").strip()
        stop_id = user_input.get(CONF_STOP_ID, "").strip()
        if not name and not stop_id:
            return None
        if not name or not stop_id:
            self._errors["base"] = "invalid_monitor"
            return None

        try:
            return DepartureMonitor.model_validate(
                {
                    CONF_MONITOR_ID: uuid4().hex,
                    **user_input,
                }
            )
        except ValidationError:
            self._errors["base"] = "invalid_monitor"
            return None

    def _selected_stop(self):
        """Return the selected stop choice."""
        if self._discovery is None or self._selected_direction is None:
            return None
        return next(
            (
                stop
                for stop in self._discovery.stops_for_direction(
                    self._selected_direction
                )
                if stop.stop_id == self._selected_stop_id
            ),
            None,
        )

    def _unique_monitor_name(self, name: str) -> str:
        """Return a monitor name that does not duplicate existing monitor names."""
        existing_names = {monitor.name.casefold() for monitor in self._monitors}
        if name.casefold() not in existing_names:
            return name
        suffix = 2
        while f"{name} {suffix}".casefold() in existing_names:
            suffix += 1
        return f"{name} {suffix}"

    async def _show_monitor_form(self):
        """Show the departure monitor form."""
        return self.async_show_form(
            step_id="monitor",
            data_schema=_monitor_schema(),
            errors=self._errors,
        )


class StibMivbOptionsFlowHandler(config_entries.OptionsFlow):
    """Config flow options handler for stib_mivb."""

    def __init__(self):
        """Initialize options flow."""
        self._errors = {}
        self._monitors = []
        self._discovery = None
        self._selected_line_id = None
        self._selected_direction = None
        self._selected_stop_id = None
        self._edit_index = None

    async def async_step_init(self, user_input=None):  # pylint: disable=unused-argument
        """Manage the options."""
        self._monitors = monitors_from_entry(self.config_entry)
        try:
            api = StibMivbApiClient(
                str(self.config_entry.data[CONF_API_KEY]),
                client=get_async_client(self.hass),
            )
            self._discovery = await async_get_discovery_data(api)
        except KeyError, ValueError, StibMivbApiError:
            self._discovery = None
        if self._monitors:
            return await self.async_step_remove_monitors()
        if self._discovery is None:
            return await self.async_step_user()
        return await self.async_step_line()

    async def async_step_remove_monitors(self, user_input=None):
        """Remove existing monitors before adding new ones."""
        if user_input is not None:
            edit_index = user_input.get(CONF_EDIT_MONITOR)
            if edit_index not in (None, ""):
                self._edit_index = int(edit_index)
                return await self.async_step_edit_monitor()

            remove_indexes = {
                int(index) for index in user_input.get(CONF_REMOVE_MONITORS, [])
            }
            self._monitors = [
                monitor
                for index, monitor in enumerate(self._monitors)
                if index not in remove_indexes
            ]
            if user_input.get(CONF_ADD_ANOTHER):
                if self._discovery is None:
                    return await self.async_step_user()
                return await self.async_step_line()
            return self._create_options_entry()

        return self.async_show_form(
            step_id="remove_monitors",
            data_schema=vol.Schema(
                {
                    vol.Optional(
                        CONF_REMOVE_MONITORS,
                        default=[],
                    ): selector.SelectSelector(
                        selector.SelectSelectorConfig(
                            options=[
                                {"value": str(index), "label": monitor.name}
                                for index, monitor in enumerate(self._monitors)
                            ],
                            multiple=True,
                            mode=selector.SelectSelectorMode.DROPDOWN,
                        )
                    ),
                    vol.Optional(
                        CONF_EDIT_MONITOR,
                        default="",
                    ): selector.SelectSelector(
                        selector.SelectSelectorConfig(
                            options=[{"value": "", "label": "Do not edit a monitor"}]
                            + [
                                {"value": str(index), "label": monitor.name}
                                for index, monitor in enumerate(self._monitors)
                            ],
                            mode=selector.SelectSelectorMode.DROPDOWN,
                        )
                    ),
                    vol.Optional(
                        CONF_ADD_ANOTHER,
                        default=False,
                    ): selector.BooleanSelector(),
                }
            ),
        )

    async def async_step_edit_monitor(self, user_input=None):
        """Edit an existing monitor."""
        if self._edit_index is None or self._edit_index >= len(self._monitors):
            return await self.async_step_remove_monitors()
        monitor = self._monitors[self._edit_index]

        if user_input is not None:
            edited_monitor = self._parse_monitor(
                {
                    **user_input,
                    CONF_MONITOR_ID: monitor.monitor_id,
                    CONF_STOP_ID: monitor.stop_id,
                    CONF_LINE_ID: monitor.line_id,
                }
            )
            if edited_monitor is not None:
                self._monitors[self._edit_index] = edited_monitor
                return self._create_options_entry()

        return self.async_show_form(
            step_id="edit_monitor",
            data_schema=_details_schema(
                default_name=monitor.name,
                default_destination=monitor.destination or "",
                default_limit=monitor.limit,
            ),
            errors=self._errors,
        )

    async def async_step_line(self, user_input=None):
        """Select a line for a departure monitor."""
        if self._discovery is None:
            return await self.async_step_user(user_input)
        if user_input is not None:
            line_id = user_input[CONF_LINE_ID]
            if line_id == "":
                return self._create_options_entry()
            self._selected_line_id = line_id
            return await self.async_step_direction()

        return self.async_show_form(
            step_id="line",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_LINE_ID): selector.SelectSelector(
                        selector.SelectSelectorConfig(
                            options=[{"value": "", "label": "Keep current monitors"}]
                            + [
                                {"value": line.line_id, "label": line.label}
                                for line in self._discovery.lines
                            ],
                            mode=selector.SelectSelectorMode.DROPDOWN,
                        )
                    )
                }
            ),
        )

    async def async_step_direction(self, user_input=None):
        """Select a direction for a departure monitor."""
        if self._discovery is None or self._selected_line_id is None:
            return await self.async_step_user(user_input)
        if user_input is not None:
            self._selected_direction = user_input[CONF_SELECTED_DIRECTION]
            return await self.async_step_stop()

        return self.async_show_form(
            step_id="direction",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_SELECTED_DIRECTION): selector.SelectSelector(
                        selector.SelectSelectorConfig(
                            options=[
                                {
                                    "value": direction.key,
                                    "label": direction_label(direction),
                                }
                                for direction in self._discovery.directions_for_line(
                                    self._selected_line_id
                                )
                            ],
                            mode=selector.SelectSelectorMode.DROPDOWN,
                        )
                    )
                }
            ),
        )

    async def async_step_stop(self, user_input=None):
        """Select a stop for a departure monitor."""
        if self._discovery is None or self._selected_direction is None:
            return await self.async_step_user(user_input)
        stops = self._discovery.stops_for_direction(self._selected_direction)
        if user_input is not None:
            self._selected_stop_id = user_input[CONF_STOP_ID]
            return await self.async_step_details()

        return self.async_show_form(
            step_id="stop",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_STOP_ID): selector.SelectSelector(
                        selector.SelectSelectorConfig(
                            options=[
                                {
                                    "value": stop.stop_id,
                                    "label": stop.label,
                                }
                                for stop in stops
                            ],
                            mode=selector.SelectSelectorMode.DROPDOWN,
                        )
                    )
                }
            ),
        )

    async def async_step_details(self, user_input=None):
        """Confirm monitor details before saving it."""
        if (
            self._discovery is None
            or self._selected_direction is None
            or self._selected_stop_id is None
        ):
            return await self.async_step_user(user_input)
        direction = self._discovery.direction_by_key(self._selected_direction)
        if direction is None:
            return await self.async_step_line()
        stop = self._selected_stop()
        default_name = self._unique_monitor_name(
            _monitor_default_name(
                line_id=direction.line_id,
                stop_name=stop.name if stop else None,
                stop_id=self._selected_stop_id,
                destination=direction.destination,
            )
        )

        if user_input is not None:
            monitor = self._parse_monitor(
                {
                    **user_input,
                    CONF_STOP_ID: self._selected_stop_id,
                    CONF_LINE_ID: direction.line_id,
                }
            )
            if monitor is not None:
                self._monitors.append(monitor)
                return await self.async_step_more_monitors()

        return self.async_show_form(
            step_id="details",
            data_schema=_details_schema(
                default_name=default_name,
                default_destination="",
            ),
            errors=self._errors,
        )

    async def async_step_more_monitors(self, user_input=None):
        """Ask whether to add another monitor."""
        if user_input is not None:
            if user_input[CONF_ADD_ANOTHER]:
                self._selected_line_id = None
                self._selected_direction = None
                self._selected_stop_id = None
                return await self.async_step_line()
            return self._create_options_entry()

        return self.async_show_form(
            step_id="more_monitors",
            data_schema=vol.Schema(
                {
                    vol.Required(
                        CONF_ADD_ANOTHER,
                        default=False,
                    ): selector.BooleanSelector()
                }
            ),
        )

    def _create_options_entry(self):
        options = dict(self.config_entry.options)
        options[CONF_MONITORS] = [
            monitor_to_option(monitor) for monitor in self._monitors
        ]
        return self.async_create_entry(title="STIB-MIVB", data=options)

    async def async_step_user(self, user_input=None):
        """Handle a flow initialized by the user."""
        self._errors = {}
        options = dict(self.config_entry.options)

        if user_input is not None:
            monitor = self._parse_monitor(user_input)
            if monitor is None and not self._errors:
                options[CONF_MONITORS] = [
                    monitor_to_option(monitor) for monitor in self._monitors
                ]
                return self.async_create_entry(
                    title="STIB-MIVB",
                    data=options,
                )
            if monitor is not None:
                self._monitors.append(monitor)
                if user_input.get(CONF_ADD_ANOTHER):
                    return await self._show_monitor_form()
                options[CONF_MONITORS] = [
                    monitor_to_option(monitor) for monitor in self._monitors
                ]
                return self.async_create_entry(title="STIB-MIVB", data=options)

        return await self._show_monitor_form()

    def _selected_stop(self):
        """Return the selected stop choice."""
        if self._discovery is None or self._selected_direction is None:
            return None
        return next(
            (
                stop
                for stop in self._discovery.stops_for_direction(
                    self._selected_direction
                )
                if stop.stop_id == self._selected_stop_id
            ),
            None,
        )

    def _unique_monitor_name(self, name: str) -> str:
        """Return a monitor name that does not duplicate existing monitor names."""
        existing_names = {monitor.name.casefold() for monitor in self._monitors}
        if name.casefold() not in existing_names:
            return name
        suffix = 2
        while f"{name} {suffix}".casefold() in existing_names:
            suffix += 1
        return f"{name} {suffix}"

    def _parse_monitor(self, user_input):
        """Parse one monitor form submission."""
        name = user_input.get(CONF_NAME, "").strip()
        stop_id = user_input.get(CONF_STOP_ID, "").strip()
        if not name and not stop_id:
            return None
        if not name or not stop_id:
            self._errors["base"] = "invalid_monitor"
            return None

        try:
            return DepartureMonitor.model_validate(
                {
                    CONF_MONITOR_ID: uuid4().hex,
                    **user_input,
                }
            )
        except ValidationError:
            self._errors["base"] = "invalid_monitor"
            return None

    async def _show_monitor_form(self):
        """Show the departure monitor form."""
        return self.async_show_form(
            step_id="user",
            data_schema=_monitor_schema(),
            errors=self._errors,
        )


def _monitor_schema() -> vol.Schema:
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


def _details_schema(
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


def _monitor_default_name(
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
