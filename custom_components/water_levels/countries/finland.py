"""Finland: how a station of the Finnish Environment Institute appears. The service reads it."""

from __future__ import annotations

from ..const import (
    SOURCE_FI,
    WATER_LEVEL,
)
from ..coordinator import StationCoordinator
from ..country import CountryProvider

# SYKE publishes one value a day, so a station is read every three hours (the longest
# interval the options allow) and a day-old value is not stale
SYKE_SCAN_INTERVAL = 180
SYKE_STALE_HOURS = 48


class FinlandCoordinator(StationCoordinator):
    """How one Finnish place appears."""

    source = SOURCE_FI
    manufacturer = "Suomen ympäristökeskus"
    # Levels are on the gauge's own zero, and a lake gauge can read well above a river's
    threshold_limits = (-50.0, 100.0)
    default_scan_interval = SYKE_SCAN_INTERVAL
    default_stale_hours = SYKE_STALE_HOURS
    # A discharge place has no level
    reading_keys = (WATER_LEVEL, "discharge")


class FinlandProvider(CountryProvider):
    """Finland, from SYKE's hydrology data."""

    source = SOURCE_FI
    country_name = "Finland"
    country_code = "FI"
    publisher = "Suomen ympäristökeskus"
    attribution = "Source: Finnish Environment Institute (SYKE), hydrological data."
    licence = "CC BY 4.0"
    bounds = ((59.7, 19.0, 70.2, 31.7),)
    coordinator_class = FinlandCoordinator
