"""Norway: how a station of the NVE appears. Only the service reads it."""

from __future__ import annotations

from .const import NVE_WEB_URL, SOURCE_NO, WATER_LEVEL
from .country import CountryProvider, CountryStationCoordinator

# The gauges send hourly means, so a station is read every 30 minutes
NVE_SCAN_INTERVAL = 30
NVE_ATTRIBUTION = (
    "Source: Norwegian Water Resources and Energy Directorate (NVE), HydAPI. "
    "Licensed under the Norwegian Licence for Open Government Data (NLOD)."
)


class NorwayCoordinator(CountryStationCoordinator):
    """How one Norwegian station appears."""

    source = SOURCE_NO
    manufacturer = "Norwegian Water Resources and Energy Directorate (NVE)"
    attribution = NVE_ATTRIBUTION
    # Levels are in metres, on each gauge's own zero or above the sea
    threshold_limits = (-50.0, 2500.0)
    default_scan_interval = NVE_SCAN_INTERVAL
    reading_keys = (WATER_LEVEL, "discharge")

    @property
    def configuration_url(self) -> str | None:
        return NVE_WEB_URL


class NorwayProvider(CountryProvider):
    """Norway, from the NVE, which asks each reader for a key. The service has one."""

    source = SOURCE_NO
    country_name = "Norway"
    country_code = "NO"
    publisher = "Norwegian Water Resources and Energy Directorate (NVE)"
    attribution = NVE_ATTRIBUTION
    licence = "NLOD"
    bounds = (57.9, 4.4, 71.3, 31.2)
    reads_itself = False
    coordinator_class = NorwayCoordinator
