"""Shared fixtures for Waterlevel.ie tests."""

from collections.abc import Generator
import inspect
from unittest.mock import AsyncMock, PropertyMock, patch

import pytest
from pytest_homeassistant_custom_component.test_util.aiohttp import (
    AiohttpClientMocker,
    AiohttpClientMockResponse,
)

from custom_components.water_levels.const import SERVICE_ACCOUNT_URL, SERVICE_READINGS_URL
from custom_components.water_levels.country import COUNTRY_PROVIDERS
from custom_components.water_levels.providers import OWN_PROVIDERS

from .fake_country import fake_country  # noqa: F401  (registers the fake country)
from .fake_service import service  # noqa: F401  (the pretend service)

# The countries the integration registers
REGISTERED_COUNTRIES = dict(COUNTRY_PROVIDERS)
# The three every test has, read by the integration itself. The others join when a test asks for
# `real_countries`, so a search of every country only needs their mocks in the tests about them.
FIRST_COUNTRIES = ("opw", "ea", "sepa")


@pytest.fixture(autouse=True)
def no_countries() -> Generator[None]:
    """Start every test with Ireland, England and Scotland only."""
    COUNTRY_PROVIDERS.clear()
    COUNTRY_PROVIDERS.update({key: OWN_PROVIDERS[key] for key in FIRST_COUNTRIES})
    yield
    COUNTRY_PROVIDERS.clear()
    COUNTRY_PROVIDERS.update(REGISTERED_COUNTRIES)


@pytest.fixture
def real_countries() -> None:
    """Register every country as the integration reads it itself, for a test of one of them."""
    COUNTRY_PROVIDERS.update(OWN_PROVIDERS)


@pytest.fixture
def service_countries() -> None:
    """Register the countries the integration ships, most of them read through the service."""
    COUNTRY_PROVIDERS.update(REGISTERED_COUNTRIES)


# Hydro-Data files read once per station, in the background. A test that doesn't
# mock them gets a 404, as for a station with no such file.
_OPTIONAL_HYDRO_FILES = ("/index.json", "/alarmlevel.json")


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(enable_custom_integrations):
    """Load custom_components/ in every test."""
    yield


@pytest.fixture(autouse=True)
def frozen_now(freezer):
    """Run every test at a fixed time just after the readings in the test data.

    Readings older than the stale limit make a station unavailable, so tests must
    not depend on the real clock.
    """
    freezer.move_to("2026-10-19T18:30:00Z")
    return freezer


@pytest.fixture
def mock_setup_entry() -> Generator[AsyncMock]:
    """Stop a finished config flow from setting the entry up for real."""
    with patch("custom_components.water_levels.async_setup_entry", return_value=True) as mock_setup:
        yield mock_setup


@pytest.fixture
def entity_registry_enabled_by_default() -> Generator[None]:
    """Create entities that are disabled by default as enabled."""
    with patch(
        "homeassistant.helpers.entity.Entity.entity_registry_enabled_default",
        new_callable=PropertyMock,
        return_value=True,
    ):
        yield


@pytest.fixture(autouse=True)
def optional_hydro_files_are_missing(aioclient_mock: AiohttpClientMocker) -> Generator[None]:
    """Answer 404 for a station's metadata and alarm-level files unless a test mocks them.

    The service answers 503, so no test reaches it by accident or needs a mock of it.
    """
    original = AiohttpClientMocker.match_request

    async def match_request(self, method, url, *args, **kwargs):
        try:
            result = original(self, method, url, *args, **kwargs)
            return await result if inspect.isawaitable(result) else result
        except AssertionError:
            if "/hydro-data/" in str(url) and str(url).endswith(_OPTIONAL_HYDRO_FILES):
                return AiohttpClientMockResponse(method, url, status=404)
            if str(url).startswith((SERVICE_ACCOUNT_URL, SERVICE_READINGS_URL)):
                return AiohttpClientMockResponse(method, url, status=503)
            raise

    with patch.object(AiohttpClientMocker, "match_request", match_request):
        yield
