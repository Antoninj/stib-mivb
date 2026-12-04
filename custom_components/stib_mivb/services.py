"""Services for STIB-MIVB."""

from __future__ import annotations

from typing import cast

from homeassistant.core import (
    HomeAssistant,
    ServiceCall,
    ServiceResponse,
    SupportsResponse,
)
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError

from ._schema_compat import vol
from .adapters.stib.api_client import StibMivbApiError, StibMivbAuthError
from .application.discovery import query_stop_details, query_stops_by_line
from .application.waiting_times import query_waiting_times
from .const import (
    CONF_DESTINATION,
    CONF_DIRECTION,
    CONF_LIMIT,
    CONF_LINE_ID,
    CONF_NAME,
    CONF_STOP_ID,
    DOMAIN,
    SERVICE_GET_STOP_DETAILS,
    SERVICE_GET_STOPS_BY_LINE,
    SERVICE_GET_WAITING_TIMES,
)
from .repairs import (
    async_create_invalid_api_key_issue,
    async_delete_invalid_api_key_issue,
)
from .schema_validation import vol

DEFAULT_LIMIT = 5
MAX_LIMIT = 50

GET_WAITING_TIMES_SCHEMA = vol.Schema(
    {
        vol.Optional(CONF_STOP_ID): vol.Coerce(str),
        vol.Optional(CONF_LINE_ID): vol.Coerce(str),
        vol.Optional(CONF_DESTINATION): vol.Coerce(str),
        vol.Optional(CONF_LIMIT, default=DEFAULT_LIMIT): vol.All(
            vol.Coerce(int),
            vol.Range(min=1, max=MAX_LIMIT),
        ),
    }
)

GET_STOP_DETAILS_SCHEMA = vol.Schema(
    {
        vol.Optional(CONF_STOP_ID): vol.Coerce(str),
        vol.Optional(CONF_NAME): vol.Coerce(str),
        vol.Optional(CONF_LIMIT, default=DEFAULT_LIMIT): vol.All(
            vol.Coerce(int),
            vol.Range(min=1, max=MAX_LIMIT),
        ),
    }
)

GET_STOPS_BY_LINE_SCHEMA = vol.Schema(
    {
        vol.Required(CONF_LINE_ID): vol.Coerce(str),
        vol.Optional(CONF_DIRECTION): vol.Coerce(str),
        vol.Optional(CONF_DESTINATION): vol.Coerce(str),
        vol.Optional(CONF_LIMIT, default=DEFAULT_LIMIT): vol.All(
            vol.Coerce(int),
            vol.Range(min=1, max=MAX_LIMIT),
        ),
    }
)


def async_setup_services(hass: HomeAssistant) -> None:
    """Set up services for STIB-MIVB."""
    if hass.services.has_service(DOMAIN, SERVICE_GET_WAITING_TIMES):
        return

    hass.services.async_register(
        DOMAIN,
        SERVICE_GET_WAITING_TIMES,
        _async_get_waiting_times,
        schema=GET_WAITING_TIMES_SCHEMA,
        supports_response=SupportsResponse.ONLY,
    )
    hass.services.async_register(
        DOMAIN,
        SERVICE_GET_STOP_DETAILS,
        _async_get_stop_details,
        schema=GET_STOP_DETAILS_SCHEMA,
        supports_response=SupportsResponse.ONLY,
    )
    hass.services.async_register(
        DOMAIN,
        SERVICE_GET_STOPS_BY_LINE,
        _async_get_stops_by_line,
        schema=GET_STOPS_BY_LINE_SCHEMA,
        supports_response=SupportsResponse.ONLY,
    )


def async_unload_services(hass: HomeAssistant) -> None:
    """Unload services for STIB-MIVB."""
    hass.services.async_remove(DOMAIN, SERVICE_GET_WAITING_TIMES)
    hass.services.async_remove(DOMAIN, SERVICE_GET_STOP_DETAILS)
    hass.services.async_remove(DOMAIN, SERVICE_GET_STOPS_BY_LINE)


async def _async_get_waiting_times(call: ServiceCall) -> ServiceResponse:
    """Return waiting times for an ad hoc query."""
    coordinator = _get_first_coordinator(call.hass)
    stop_id = call.data.get(CONF_STOP_ID)
    line_id = call.data.get(CONF_LINE_ID)
    destination = call.data.get(CONF_DESTINATION)
    limit = call.data[CONF_LIMIT]

    try:
        page = await query_waiting_times(
            coordinator.api,
            stop_id=stop_id,
            line_id=line_id,
            destination=destination,
            limit=limit,
        )
    except StibMivbAuthError as exception:
        async_create_invalid_api_key_issue(call.hass, coordinator.entry)
        raise HomeAssistantError("The configured API key was rejected.") from exception
    except StibMivbApiError as exception:
        raise HomeAssistantError(
            "Could not fetch STIB-MIVB waiting times."
        ) from exception

    async_delete_invalid_api_key_issue(call.hass, coordinator.entry)

    return cast(
        ServiceResponse,
        {
            "departures": [
                departure.model_dump(mode="json") for departure in page.results
            ],
            "total_count": page.total_count,
        },
    )


async def _async_get_stop_details(call: ServiceCall) -> ServiceResponse:
    """Return stop details for an ad hoc query."""
    coordinator = _get_first_coordinator(call.hass)
    stop_id = call.data.get(CONF_STOP_ID)
    name = call.data.get(CONF_NAME)
    limit = call.data[CONF_LIMIT]

    try:
        page = await query_stop_details(
            coordinator.api,
            stop_id=stop_id,
            name=name,
            limit=limit,
        )
    except StibMivbAuthError as exception:
        async_create_invalid_api_key_issue(call.hass, coordinator.entry)
        raise HomeAssistantError("The configured API key was rejected.") from exception
    except StibMivbApiError as exception:
        raise HomeAssistantError(
            "Could not fetch STIB-MIVB stop details."
        ) from exception

    async_delete_invalid_api_key_issue(call.hass, coordinator.entry)

    return cast(
        ServiceResponse,
        {
            "stops": [stop.model_dump(mode="json") for stop in page.results],
            "total_count": page.total_count,
        },
    )


async def _async_get_stops_by_line(call: ServiceCall) -> ServiceResponse:
    """Return stops by line for an ad hoc query."""
    coordinator = _get_first_coordinator(call.hass)
    line_id = call.data[CONF_LINE_ID]
    direction = call.data.get(CONF_DIRECTION)
    destination = call.data.get(CONF_DESTINATION)
    limit = call.data[CONF_LIMIT]

    try:
        page = await query_stops_by_line(
            coordinator.api,
            line_id=line_id,
            direction=direction,
            destination=destination,
            limit=limit,
        )
    except StibMivbAuthError as exception:
        async_create_invalid_api_key_issue(call.hass, coordinator.entry)
        raise HomeAssistantError("The configured API key was rejected.") from exception
    except StibMivbApiError as exception:
        raise HomeAssistantError(
            "Could not fetch STIB-MIVB stops by line."
        ) from exception

    async_delete_invalid_api_key_issue(call.hass, coordinator.entry)

    return cast(
        ServiceResponse,
        {
            "lines": [
                line_sequence.model_dump(mode="json") for line_sequence in page.results
            ],
            "total_count": page.total_count,
        },
    )


def _get_first_coordinator(hass: HomeAssistant):
    coordinators = hass.data.get(DOMAIN, {})
    if not coordinators:
        raise ServiceValidationError("No STIB-MIVB config entry is loaded.")
    return next(iter(coordinators.values()))
