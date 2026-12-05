"""Constants for STIB-MIVB."""

# Base component constants
NAME = "STIB-MIVB"
DOMAIN = "stib_mivb"
DOMAIN_DATA = f"{DOMAIN}_data"
VERSION = "0.1.1"

ATTRIBUTION = "Data provided by Belgian Mobility Company open data portal"
ISSUE_URL = "https://github.com/antoninj/stib-mivb/issues"

# Icons
ICON = "mdi:format-quote-close"

# Device classes
BINARY_SENSOR_DEVICE_CLASS = "connectivity"

# Platforms
SENSOR = "sensor"
PLATFORMS = [SENSOR]


# Configuration and options
CONF_ENABLED = "enabled"
CONF_API_KEY = "api_key"
CONF_ADD_ANOTHER = "add_another"
CONF_DESTINATION = "destination"
CONF_DIRECTION = "direction"
CONF_EDIT_MONITOR = "edit_monitor"
CONF_LINE_ID = "line_id"
CONF_LIMIT = "limit"
CONF_MONITOR_ID = "id"
CONF_MONITORS = "monitors"
CONF_NAME = "name"
CONF_REMOVE_MONITORS = "remove_monitors"
CONF_SELECTED_DIRECTION = "selected_direction"
CONF_STOP_ID = "stop_id"

# Services
SERVICE_GET_STOP_DETAILS = "get_stop_details"
SERVICE_GET_STOPS_BY_LINE = "get_stops_by_line"
SERVICE_GET_WAITING_TIMES = "get_waiting_times"

# Defaults
DEFAULT_NAME = DOMAIN


STARTUP_MESSAGE = f"""
-------------------------------------------------------------------
{NAME}
Version: {VERSION}
This is a custom integration!
If you have any issues with this you need to open an issue here:
{ISSUE_URL}
-------------------------------------------------------------------
"""
