"""Netherlands: how a station of Rijkswaterstaat appears. The service reads it."""

from __future__ import annotations

from ..const import (
    RWS_WATERINFO_URL,
    SOURCE_NL,
    WATER_LEVEL,
)
from ..coordinator import StationCoordinator
from ..country import CountryProvider


class NetherlandsCoordinator(StationCoordinator):
    """How one Dutch location appears."""

    source = SOURCE_NL
    manufacturer = "Rijkswaterstaat"
    # Heights are metres on NAP, which runs from below sea level to Limburg's hills
    threshold_limits = (-50.0, 100.0)
    # A discharge-only location has no level
    reading_keys = (WATER_LEVEL, "discharge")

    @property
    def configuration_url(self) -> str | None:
        # Waterinfo has no stable page per location, so the device links to its home page
        return RWS_WATERINFO_URL


class NetherlandsProvider(CountryProvider):
    """The Netherlands, from Rijkswaterstaat's open data."""

    source = SOURCE_NL
    country_name = "Netherlands"
    country_code = "NL"
    publisher = "Rijkswaterstaat"
    attribution = "Source: Rijkswaterstaat (waterinfo.rws.nl)."
    licence = "Public domain"
    bounds = ((50.7, 3.3, 53.6, 7.3),)
    coordinator_class = NetherlandsCoordinator
