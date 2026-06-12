"""Adds config flow for STIB-MIVB."""

import voluptuous as vol
from homeassistant import config_entries
from homeassistant.core import callback

from .api import StibMivbApiClient, StibMivbApiError, StibMivbAuthError
from .const import CONF_API_KEY, DOMAIN, PLATFORMS


class StibMivbFlowHandler(config_entries.ConfigFlow, domain=DOMAIN):
    """Config flow for stib_mivb."""

    VERSION = 1
    CONNECTION_CLASS = config_entries.CONN_CLASS_CLOUD_POLL

    def __init__(self):
        """Initialize."""
        self._errors = {}

    async def async_step_user(self, user_input=None):
        """Handle a flow initialized by the user."""
        self._errors = {}

        # Uncomment the next 2 lines if only a single instance of the integration is allowed:
        # if self._async_current_entries():
        #     return self.async_abort(reason="single_instance_allowed")

        if user_input is not None:
            valid = await self._test_credentials(user_input[CONF_API_KEY])
            if valid:
                return self.async_create_entry(
                    title="STIB-MIVB",
                    data=user_input,
                )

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
            client = StibMivbApiClient(api_key)
            await client.async_get_data()
            return True
        except StibMivbAuthError:
            self._errors["base"] = "auth"
        except StibMivbApiError:
            self._errors["base"] = "cannot_connect"
        return False


class StibMivbOptionsFlowHandler(config_entries.OptionsFlow):
    """Config flow options handler for stib_mivb."""

    async def async_step_init(self, user_input=None):  # pylint: disable=unused-argument
        """Manage the options."""
        return await self.async_step_user()

    async def async_step_user(self, user_input=None):
        """Handle a flow initialized by the user."""
        options = dict(self.config_entry.options)

        if user_input is not None:
            options.update(user_input)
            return self.async_create_entry(
                title="STIB-MIVB",
                data=options,
            )

        return self.async_show_form(
            step_id="user",
            data_schema=vol.Schema(
                {
                    vol.Required(x, default=options.get(x, True)): bool
                    for x in sorted(PLATFORMS)
                }
            ),
        )
