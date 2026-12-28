"""Wales: how a station of Natural Resources Wales appears. Only the service reads it."""

from __future__ import annotations

from .const import NRW_WEB_URL, SOURCE_NRW
from .country import CountryProvider, CountryStationCoordinator

NRW_ATTRIBUTION = (
    "Contains Natural Resources Wales information © Natural Resources Wales and Database Right. "
    "All rights reserved."
)


class WalesCoordinator(CountryStationCoordinator):
    """How one Welsh station appears."""

    source = SOURCE_NRW
    manufacturer = "Natural Resources Wales"
    attribution = NRW_ATTRIBUTION
    # Levels are in metres on each gauge's own zero
    threshold_limits = (-10.0, 50.0)

    @property
    def configuration_url(self) -> str | None:
        return NRW_WEB_URL


class WalesProvider(CountryProvider):
    """Wales, from NRW, which asks each reader for a key. The service has one."""

    source = SOURCE_NRW
    country_name = "Wales"
    country_code = "GB"
    publisher = "Natural Resources Wales"
    attribution = NRW_ATTRIBUTION
    licence = "Open Government Licence v3.0"
    bounds = (51.3, -5.4, 53.5, -2.6)
    reads_itself = False
    coordinator_class = WalesCoordinator
