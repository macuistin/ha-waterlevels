"""Shared fixtures for the tests."""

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
from custom_components.water_levels.providers import NAMED_PROVIDERS

from .fake_country import fake_country  # noqa: F401  (registers the fake country)
from .fake_service import service  # noqa: F401  (the pretend service)

# The countries the integration registers
REGISTERED_COUNTRIES = dict(COUNTRY_PROVIDERS)
# The three every test has, read through the service. The others join when a test asks for
# `every_country`, so a search of every country only needs their answers in the tests about them.
FIRST_COUNTRIES = ("opw", "ea", "sepa")


@pytest.fixture(autouse=True)
def no_countries() -> Generator[None]:
    """Start every test with Ireland, England and Scotland only."""
    COUNTRY_PROVIDERS.clear()
    COUNTRY_PROVIDERS.update({key: NAMED_PROVIDERS[key] for key in FIRST_COUNTRIES})
    yield
    COUNTRY_PROVIDERS.clear()
    COUNTRY_PROVIDERS.update(REGISTERED_COUNTRIES)


@pytest.fixture
def every_country() -> None:
    """Register every country the integration names, most of them read through the service."""
    COUNTRY_PROVIDERS.update(REGISTERED_COUNTRIES)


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
def the_service_is_down(aioclient_mock: AiohttpClientMocker) -> Generator[None]:
    """Answer 503 for the service, so only a test that uses the `service` fixture reads it."""
    original = AiohttpClientMocker.match_request

    async def match_request(self, method, url, *args, **kwargs):
        try:
            result = original(self, method, url, *args, **kwargs)
            return await result if inspect.isawaitable(result) else result
        except AssertionError:
            if str(url).startswith((SERVICE_ACCOUNT_URL, SERVICE_READINGS_URL)):
                return AiohttpClientMockResponse(method, url, status=503)
            raise

    with patch.object(AiohttpClientMocker, "match_request", match_request):
        yield
