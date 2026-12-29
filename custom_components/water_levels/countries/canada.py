"""Canada: how a station of Environment and Climate Change Canada appears. The service reads it."""

from __future__ import annotations

from ..const import (
    ECCC_STATION_PAGE_URL,
    SOURCE_ECCC,
)
from ..coordinator import StationCoordinator
from ..country import CountryProvider


class EcccCoordinator(StationCoordinator):
    """How one Canadian station appears."""

    source = SOURCE_ECCC
    manufacturer = "Environment and Climate Change Canada"
    # Levels are on the station's own datum, which can be well above sea level
    threshold_limits = (-50.0, 5000.0)

    @property
    def configuration_url(self) -> str | None:
        return ECCC_STATION_PAGE_URL.format(station=self.station)


class CanadaProvider(CountryProvider):
    """Canada, from Environment and Climate Change Canada's real-time hydrometric data."""

    source = SOURCE_ECCC
    country_name = "Canada"
    country_code = "CA"
    publisher = "Environment and Climate Change Canada"
    attribution = "Data Source: Environment and Climate Change Canada."
    licence = "ECCC Data Services End-use Licence"
    bounds = ((41.6, -141.1, 83.2, -52.5),)
    coordinator_class = EcccCoordinator
