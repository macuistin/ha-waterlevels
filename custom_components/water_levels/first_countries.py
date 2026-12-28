"""Ireland, England and Scotland: how their stations appear.

These three were the first sources, when every station was its own config entry, so Ireland's
stations keep a device key with no prefix. The service reads all three.
"""

from __future__ import annotations

from .const import (
    CONF_RLOI_ID,
    EA_STATION_PAGE_URL,
    SEPA_SCAN_INTERVAL,
    SEPA_STATION_PAGE_URL,
    SOURCE_EA,
    SOURCE_OPW,
    SOURCE_SEPA,
    STATION_PAGE_URL,
)
from .coordinator import StationCoordinator
from .country import CountryProvider
from .thresholds import alarm_thresholds, stage_scale_thresholds


class IrelandCoordinator(StationCoordinator):
    """How one Irish station appears."""

    source = SOURCE_OPW
    manufacturer = "OPW Ireland"

    @property
    def device_key(self) -> str:
        """The station's 5-digit number alone, which has never changed."""
        return self.station

    @property
    def device_model(self) -> str:
        return f"Gauge Station {self.station}"

    @property
    def configuration_url(self) -> str | None:
        return STATION_PAGE_URL.format(station_padded=self.station.zfill(10))

    def default_thresholds(self) -> tuple[dict[str, float | None], str]:
        """The station's OPW alarm levels, where it has them; unset otherwise."""
        levels = (self.station_info or {}).get("levels", {})
        if (alarm := alarm_thresholds(levels)) is not None:
            return dict(alarm), "alarm_levels"
        return super().default_thresholds()


class IrelandProvider(CountryProvider):
    """Ireland, from waterlevel.ie (OPW)."""

    source = SOURCE_OPW
    country_name = "Ireland"
    country_code = "IE"
    publisher = "Office of Public Works"
    attribution = (
        "Contains Irish Public Sector Information licensed under a Creative Commons Attribution"
        " 4.0 International (CC BY 4.0) licence (source http://waterlevel.ie — provided by the"
        " Office of Public Works.)"
    )
    licence = "Creative Commons Attribution 4.0"
    bounds = (51.3, -10.8, 55.5, -5.9)
    coordinator_class = IrelandCoordinator


class EnglandCoordinator(StationCoordinator):
    """How one English station appears."""

    source = SOURCE_EA
    manufacturer = "Environment Agency"
    # Levels are on the station's own datum, which can be well above sea level
    threshold_limits = (-50.0, 1000.0)

    @property
    def configuration_url(self) -> str | None:
        """The station's page, by a number that isn't the station's own; not all have one."""
        if not (page := self.entry_data.get(CONF_RLOI_ID)):
            return None
        return EA_STATION_PAGE_URL.format(rloi_id=page)

    def default_thresholds(self) -> tuple[dict[str, float | None], str]:
        """Thresholds from the station's stage scale; unset where it has none."""
        levels = (self.station_info or {}).get("levels", {})
        if (scale := stage_scale_thresholds(levels)) is not None:
            return dict(scale), "stage_scale"
        return super().default_thresholds()


class EnglandProvider(CountryProvider):
    """England, from the Environment Agency's real-time flood-monitoring API."""

    source = SOURCE_EA
    country_name = "England"
    country_code = "GB"
    publisher = "Environment Agency"
    attribution = (
        "This uses Environment Agency flood and river level data from the real-time data API"
        " (Beta)."
    )
    licence = "Open Government Licence v3.0"
    bounds = (49.8, -6.5, 55.9, 1.9)
    coordinator_class = EnglandCoordinator


class ScotlandCoordinator(StationCoordinator):
    """How one Scottish station appears."""

    source = SOURCE_SEPA
    manufacturer = "SEPA"
    # Levels are in metres above Ordnance Datum, which can be high in the Highlands
    threshold_limits = (-50.0, 1500.0)
    # SEPA limits how much may be read in a day, so update half as often
    default_scan_interval = SEPA_SCAN_INTERVAL
    min_scan_interval = SEPA_SCAN_INTERVAL

    @property
    def configuration_url(self) -> str | None:
        return SEPA_STATION_PAGE_URL.format(station=self.station)


class ScotlandProvider(CountryProvider):
    """Scotland, from SEPA's time series service."""

    source = SOURCE_SEPA
    country_name = "Scotland"
    country_code = "GB"
    publisher = "SEPA"
    attribution = "Contains SEPA data © Scottish Environment Protection Agency and database right."
    licence = "Open Government Licence v3.0"
    bounds = (54.5, -8.8, 61.0, -0.6)
    coordinator_class = ScotlandCoordinator
