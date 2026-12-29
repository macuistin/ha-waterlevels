"""Switzerland: how a station of the FOEN appears. The service reads it."""

from __future__ import annotations

from ..const import (
    FOEN_HYDRODATA_URL,
    SOURCE_CH,
    WATER_LEVEL,
)
from ..coordinator import StationCoordinator
from ..country import CountryProvider
from .existenz import Existenz

FOEN_ATTRIBUTION = "Source: Federal Office for the Environment FOEN."


class SwitzerlandCoordinator(StationCoordinator):
    """How one Swiss station appears."""

    source = SOURCE_CH
    manufacturer = "Federal Office for the Environment FOEN"
    attribution = FOEN_ATTRIBUTION
    # Heights are metres above sea level, up to the highest lakes
    threshold_limits = (0.0, 2500.0)
    # A station can have only a discharge
    reading_keys = (WATER_LEVEL, "discharge")

    @property
    def configuration_url(self) -> str | None:
        return FOEN_HYDRODATA_URL


class SwitzerlandProvider(CountryProvider):
    """Switzerland, from the FOEN's data."""

    source = SOURCE_CH
    country_name = "Switzerland"
    country_code = "CH"
    publisher = "Federal Office for the Environment FOEN"
    attribution = FOEN_ATTRIBUTION
    licence = "Open use, must provide the source"
    bounds = ((45.8, 5.9, 47.9, 10.6),)
    coordinator_class = SwitzerlandCoordinator
    beside_class = Existenz
