"""Sweden: how a station of SMHI appears. The service reads it."""

from __future__ import annotations

from ..const import (
    SOURCE_SE,
)
from ..coordinator import StationCoordinator
from ..country import CountryProvider

SMHI_ATTRIBUTION = "Source: SMHI (Swedish Meteorological and Hydrological Institute)."


class SwedenCoordinator(StationCoordinator):
    """How one Swedish station appears."""

    source = SOURCE_SE
    manufacturer = "SMHI"
    attribution = SMHI_ATTRIBUTION
    # A Swedish station has a discharge and no level
    reading_keys = ("discharge",)


class SwedenProvider(CountryProvider):
    """Sweden, from SMHI's open data."""

    source = SOURCE_SE
    country_name = "Sweden"
    country_code = "SE"
    publisher = "SMHI"
    attribution = SMHI_ATTRIBUTION
    licence = "CC BY 4.0"
    bounds = ((55.0, 10.9, 69.1, 24.2),)
    coordinator_class = SwedenCoordinator
