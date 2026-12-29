"""Lithuania: how a station of the Lithuanian Hydrometeorological Service appears."""

from __future__ import annotations

from ..const import (
    SOURCE_LT,
)
from ..coordinator import StationCoordinator
from ..country import CountryProvider

# Gauges report once an hour, so a station is read every 30 minutes
LHMT_SCAN_INTERVAL = 30


class LithuaniaCoordinator(StationCoordinator):
    """How one Lithuanian station appears."""

    source = SOURCE_LT
    manufacturer = "Lietuvos hidrometeorologijos tarnyba"
    # Levels are on the gauge's own zero, in metres
    threshold_limits = (-50.0, 100.0)
    default_scan_interval = LHMT_SCAN_INTERVAL


class LithuaniaProvider(CountryProvider):
    """Lithuania, from LHMT's open API."""

    source = SOURCE_LT
    country_name = "Lithuania"
    country_code = "LT"
    publisher = "Lietuvos hidrometeorologijos tarnyba"
    attribution = "Source: Lithuanian Hydrometeorological Service (LHMT), meteo.lt."
    licence = "CC BY-SA 4.0"
    bounds = ((53.8, 20.9, 56.5, 26.9),)
    coordinator_class = LithuaniaCoordinator
