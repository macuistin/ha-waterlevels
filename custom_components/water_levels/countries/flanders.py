"""Flanders: stations read from Waterinfo's KiWIS download service."""

from __future__ import annotations

from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from ..const import SOURCE_FL, WATERINFO_WEB_URL
from .flanders_api import WaterinfoApi
from .kiwis import KiwisCoordinator, KiwisProvider

WATERINFO_ATTRIBUTION = "Source: Waterinfo.be, Vlaamse overheid."


def alarm_thresholds(levels: dict[str, float]) -> dict[str, float | None] | None:
    """Watch, alert and serious from a station's published levels, None without any.

    Watch is the pre-vigilance level (the vigilance level where it has no pre-vigilance
    one), Alert the pre-alarm level and Serious the alarm level. Most stations publish only
    some of them, and the flood stage works with the ones there are.
    """
    thresholds: dict[str, float | None] = {
        "watch": levels.get("prewaak", levels.get("waak")),
        "alert": levels.get("prealarm"),
        "serious": levels.get("alarm"),
    }
    return thresholds if any(value is not None for value in thresholds.values()) else None


class FlandersCoordinator(KiwisCoordinator):
    """Coordinator for one Flemish station's water level, discharge and other readings."""

    source = SOURCE_FL
    manufacturer = "Waterinfo.be"
    attribution = WATERINFO_ATTRIBUTION
    # Levels are metres above the Belgian TAW datum, from the coast to the Ardennes foothills
    threshold_limits = (-10.0, 200.0)

    @property
    def configuration_url(self) -> str | None:
        return WATERINFO_WEB_URL

    @staticmethod
    def thresholds_from(levels: dict[str, float]) -> dict[str, float | None] | None:
        return alarm_thresholds(levels)


class FlandersProvider(KiwisProvider):
    """Flanders, from Waterinfo. A station is one request."""

    source = SOURCE_FL
    country_name = "Flanders"
    country_code = "BE"
    publisher = "Waterinfo.be"
    attribution = WATERINFO_ATTRIBUTION
    licence = "Model licence for free reuse (Flanders) v1.0"
    bounds = ((50.67, 2.54, 51.51, 5.92),)
    coordinator_class = FlandersCoordinator

    def __init__(self, hass: HomeAssistant) -> None:
        super().__init__(hass)
        self.api = WaterinfoApi(async_get_clientsession(hass))
