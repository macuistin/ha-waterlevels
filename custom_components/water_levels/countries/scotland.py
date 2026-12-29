"""Scotland: how its stations appear. The service reads them."""

from __future__ import annotations

from ..const import SEPA_SCAN_INTERVAL, SEPA_STATION_PAGE_URL, SOURCE_SEPA
from ..coordinator import StationCoordinator
from ..country import CountryProvider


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
    bounds = ((54.5, -8.8, 61.0, -0.6),)
    coordinator_class = ScotlandCoordinator
