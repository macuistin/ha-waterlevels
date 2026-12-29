"""Wallonia: stations read from the SPW's hydrometry portal."""

from __future__ import annotations

from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .const import SOURCE_WL, SPW_WEB_URL, WATER_LEVEL
from .spw_api import SpwApi
from .waterinfo_coordinator import KiwisCoordinator, KiwisProvider

SPW_ATTRIBUTION = "Sources des données : Service public de Wallonie (SPW), hydrometrie.wallonie.be"


def alarm_thresholds(levels: dict[str, float]) -> dict[str, float | None] | None:
    """Watch, alert and serious from the station's first three alarm thresholds.

    The fourth is shown on Station Information only. None where a station publishes none.
    """
    thresholds: dict[str, float | None] = {
        "watch": levels.get("seuil1"),
        "alert": levels.get("seuil2"),
        "serious": levels.get("seuil3"),
    }
    return thresholds if any(value is not None for value in thresholds.values()) else None


class WalloniaCoordinator(KiwisCoordinator):
    """Coordinator for one Walloon station's water level, discharge, temperature and battery."""

    source = SOURCE_WL
    manufacturer = "Service public de Wallonie"
    attribution = SPW_ATTRIBUTION
    # Levels are metres on the gauge's own zero
    threshold_limits = (-10.0, 30.0)
    # The logger's battery keeps reporting when the gauge doesn't, so it doesn't say the
    # station is reporting
    reading_keys = (WATER_LEVEL, "discharge")

    @property
    def configuration_url(self) -> str | None:
        return SPW_WEB_URL

    @staticmethod
    def thresholds_from(levels: dict[str, float]) -> dict[str, float | None] | None:
        return alarm_thresholds(levels)


class WalloniaProvider(KiwisProvider):
    """Wallonia, from the SPW's hydrometry portal. A station is one request."""

    source = SOURCE_WL
    country_name = "Wallonia"
    country_code = "BE"
    publisher = "Service public de Wallonie"
    attribution = SPW_ATTRIBUTION
    licence = "SPW terms of use"
    bounds = ((49.49, 2.84, 50.82, 6.41),)
    coordinator_class = WalloniaCoordinator
    # 2: water temperature and battery voltage
    sensors_version = 2

    def __init__(self, hass: HomeAssistant) -> None:
        super().__init__(hass)
        self.api = SpwApi(async_get_clientsession(hass))
