"""Germany: how a station of PEGELONLINE appears. The service reads it."""

from __future__ import annotations

from ..const import (
    PEGELONLINE_STATION_PAGE_URL,
    SOURCE_PEGELONLINE,
)
from ..coordinator import StationCoordinator
from ..country import CountryProvider
from ..thresholds import gauge_mark_thresholds


class PegelonlineCoordinator(StationCoordinator):
    """How one German station appears."""

    source = SOURCE_PEGELONLINE
    manufacturer = "WSV (PEGELONLINE)"
    # Levels are in metres above the gauge's zero, and tidal gauges can read below it
    threshold_limits = (-10.0, 30.0)

    @classmethod
    def device_key_of(cls, ref: str) -> str:
        return f"de_{ref}"

    @property
    def configuration_url(self) -> str | None:
        return PEGELONLINE_STATION_PAGE_URL.format(station=self.station)

    def default_thresholds(self) -> tuple[dict[str, float | None], str]:
        """Thresholds from the gauge's navigation marks; unset where it has none.

        Every gauge measures from its own zero and most have no marks, so a gauge without
        them has no defaults and the flood entities stay unknown until the user sets
        thresholds.
        """
        levels = (self.station_info or {}).get("levels", {})
        if (marks := gauge_mark_thresholds(levels)) is not None:
            return dict(marks), "gauge_marks"
        return super().default_thresholds()

    def default_low_water(self) -> float | None:
        """The gauge's mean low water (MNW), where it publishes one."""
        mnw: float | None = (self.station_info or {}).get("levels", {}).get("mnw")
        return mnw


class GermanyProvider(CountryProvider):
    """Germany, from PEGELONLINE of the federal waterways authority (WSV)."""

    source = SOURCE_PEGELONLINE
    country_name = "Germany"
    country_code = "DE"
    publisher = "WSV (PEGELONLINE)"
    attribution = (
        "Data from PEGELONLINE, provided by the Wasserstraßen- und Schifffahrtsverwaltung"
        " des Bundes (WSV)."
    )
    licence = "Data licence Germany, Zero, version 2.0"
    bounds = ((47.2, 5.8, 55.1, 15.1),)
    coordinator_class = PegelonlineCoordinator
    # 2: stations already added get their mean low water (the default Low Water Level)
    sensors_version = 2
