"""Denmark: how a station of Danmarks Miljøportal appears. The service reads it."""

from __future__ import annotations

from ..const import (
    SOURCE_DK,
    VANDAH_WEB_URL,
    WATER_LEVEL,
)
from ..coordinator import StationCoordinator
from ..country import CountryProvider

VANDAH_ATTRIBUTION = (
    "Source: Danmarks Miljøportal, VanDa. Indeholder data, som benyttes i henhold til "
    "vilkår for brug af danske offentlige data."
)


class DenmarkCoordinator(StationCoordinator):
    """How one Danish station appears."""

    source = SOURCE_DK
    manufacturer = "Danmarks Miljøportal"
    attribution = VANDAH_ATTRIBUTION
    # Levels are staff gauge readings in metres, from a gauge's own zero
    threshold_limits = (-10.0, 50.0)
    # A station can have only a discharge
    reading_keys = (WATER_LEVEL, "discharge")

    @property
    def configuration_url(self) -> str | None:
        return VANDAH_WEB_URL


class DenmarkProvider(CountryProvider):
    """Denmark, from the VanDa hydrometry API."""

    source = SOURCE_DK
    country_name = "Denmark"
    country_code = "DK"
    publisher = "Danmarks Miljøportal"
    attribution = VANDAH_ATTRIBUTION
    licence = "Danish public data terms of use"
    bounds = ((54.5, 8.0, 57.8, 15.2),)
    coordinator_class = DenmarkCoordinator
    # 2: battery voltage
    sensors_version = 2
