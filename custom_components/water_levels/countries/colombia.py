"""Colombia: how a station of IDEAM appears. The service reads it."""

from __future__ import annotations

from ..const import (
    IDEAM_WEB_URL,
    SOURCE_CO,
)
from ..coordinator import StationCoordinator
from ..country import CountryProvider

IDEAM_ATTRIBUTION = (
    "Source: Instituto de Hidrología, Meteorología y Estudios Ambientales (IDEAM), datos.gov.co. "
    "Raw data, not validated."
)
# The portal is filled in a daily batch, so a station is read every 3 hours
IDEAM_SCAN_INTERVAL = 180
# Its newest value is a day or two old, so a reading is stale only after three days
IDEAM_STALE_HOURS = 72


class ColombiaCoordinator(StationCoordinator):
    """How one Colombian station appears."""

    source = SOURCE_CO
    manufacturer = "IDEAM"
    attribution = IDEAM_ATTRIBUTION
    # Levels are metres above the gauge's own reference, up to the big rivers' floods
    threshold_limits = (-5.0, 100.0)
    default_scan_interval = IDEAM_SCAN_INTERVAL
    default_stale_hours = IDEAM_STALE_HOURS

    @property
    def configuration_url(self) -> str | None:
        return IDEAM_WEB_URL


class ColombiaProvider(CountryProvider):
    """Colombia, from IDEAM's raw river levels."""

    source = SOURCE_CO
    country_name = "Colombia"
    country_code = "CO"
    publisher = "IDEAM"
    attribution = IDEAM_ATTRIBUTION
    licence = "Creative Commons Attribution-ShareAlike 4.0"
    bounds = ((-4.3, -79.1, 13.5, -66.8),)
    coordinator_class = ColombiaCoordinator
