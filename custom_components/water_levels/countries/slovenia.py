"""Slovenia: how a station of the Slovenian Environment Agency appears. The service reads it."""

from __future__ import annotations

from ..const import (
    ARSO_WEB_URL,
    SOURCE_SI,
    WATER_LEVEL,
)
from ..coordinator import StationCoordinator
from ..country import CountryProvider

ARSO_ATTRIBUTION = "Source: Slovenian Environment Agency (ARSO), Agencija RS za okolje."
# ARSO refreshes its file every 30 minutes
ARSO_SCAN_INTERVAL = 30


class SloveniaCoordinator(StationCoordinator):
    """How one Slovenian station appears."""

    source = SOURCE_SI
    manufacturer = "Slovenian Environment Agency"
    attribution = ARSO_ATTRIBUTION
    # Levels are metres on the gauge's own zero
    threshold_limits = (-5.0, 20.0)
    default_scan_interval = ARSO_SCAN_INTERVAL
    # A station can have only a discharge
    reading_keys = (WATER_LEVEL, "discharge")

    @property
    def configuration_url(self) -> str | None:
        return ARSO_WEB_URL

    def default_thresholds(self) -> tuple[dict[str, float | None], str]:
        """ARSO's three flood levels, where the gauge has them."""
        levels = (self.station_info or {}).get("levels", {})
        if any(key in levels for key in ("vv1", "vv2", "vv3")):
            return {
                "watch": levels.get("vv1"),
                "alert": levels.get("vv2"),
                "serious": levels.get("vv3"),
            }, "alarm_levels"
        return super().default_thresholds()


class SloveniaProvider(CountryProvider):
    """Slovenia, from ARSO's latest data."""

    source = SOURCE_SI
    country_name = "Slovenia"
    country_code = "SI"
    publisher = "Slovenian Environment Agency (ARSO)"
    attribution = ARSO_ATTRIBUTION
    licence = "Slovenian public sector information re-use rules"
    bounds = ((45.4, 13.3, 46.9, 16.6),)
    coordinator_class = SloveniaCoordinator
