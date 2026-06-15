"""Global fixtures for STIB-MIVB integration."""

from unittest.mock import patch

import pytest

from custom_components.stib_mivb.domain.datasets import DatasetPage
from custom_components.stib_mivb.domain.models import WaitingTime

pytest_plugins = "pytest_homeassistant_custom_component"


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(enable_custom_integrations):
    """Enable custom integrations defined in the test dir."""
    yield


# This fixture is used to prevent HomeAssistant from attempting to create and dismiss persistent
# notifications. These calls would fail without this fixture since the persistent_notification
# integration is never loaded during a test.
@pytest.fixture(name="skip_notifications", autouse=True)
def skip_notifications_fixture():
    """Skip notification calls."""
    with (
        patch("homeassistant.components.persistent_notification.async_create"),
        patch("homeassistant.components.persistent_notification.async_dismiss"),
    ):
        yield


# This fixture, when used, will result in calls to async_get_data returning a successful payload.
@pytest.fixture(name="bypass_get_data")
def bypass_get_data_fixture():
    """Skip calls to get data from API."""
    with patch(
        "custom_components.stib_mivb.adapters.stib.api_client.StibMivbApiClient.async_get_data",
        return_value=DatasetPage(
            results=[
                WaitingTime(
                    stop_id="3751",
                    stop_name="Central Station",
                    line_id=None,
                    destination=None,
                    minutes=5,
                    expected_arrival=None,
                )
            ],
            total_count=1,
        ),
    ):
        yield


# In this fixture, we are forcing calls to async_get_data to raise an auth error.
@pytest.fixture(name="error_on_auth")
def error_on_auth_fixture():
    """Simulate auth failure when retrieving data from API."""
    from custom_components.stib_mivb.adapters.stib.api_client import (
        StibMivbAuthError,
    )

    with patch(
        "custom_components.stib_mivb.adapters.stib.api_client.StibMivbApiClient.async_get_data",
        side_effect=StibMivbAuthError("auth"),
    ):
        yield


# In this fixture, we are forcing calls to async_get_data to raise an Exception. This is useful
# for exception handling.
@pytest.fixture(name="error_on_get_data")
def error_get_data_fixture():
    """Simulate error when retrieving data from API."""
    from custom_components.stib_mivb.adapters.stib.api_client import StibMivbApiError

    with patch(
        "custom_components.stib_mivb.adapters.stib.api_client.StibMivbApiClient.async_get_data",
        side_effect=StibMivbApiError("error"),
    ):
        yield
