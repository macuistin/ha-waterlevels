"""Lombardy: how a station of ARPA Lombardia appears. The service reads it."""

from __future__ import annotations

from ..const import (
    ARPAL_WEB_URL,
    SOURCE_LB,
    WATER_LEVEL,
)
from ..coordinator import StationCoordinator
from ..country import CountryProvider

ARPAL_ATTRIBUTION = "Source: ARPA Lombardia, Regione Lombardia (dati.lombardia.it)."


class LombardyCoordinator(StationCoordinator):
    """How one Lombard station appears."""

    source = SOURCE_LB
    manufacturer = "ARPA Lombardia"
    attribution = ARPAL_ATTRIBUTION
    # Levels are metres on the gauge's own zero
    threshold_limits = (-5.0, 20.0)
    # A station can have only a discharge
    reading_keys = (WATER_LEVEL, "discharge")

    @property
    def configuration_url(self) -> str | None:
        return ARPAL_WEB_URL


class LombardyProvider(CountryProvider):
    """Lombardy, from ARPA Lombardia's open data."""

    source = SOURCE_LB
    country_name = "Lombardy"
    country_code = "IT"
    publisher = "ARPA Lombardia"
    attribution = ARPAL_ATTRIBUTION
    licence = "Creative Commons CC0 1.0"
    bounds = ((44.6, 8.4, 46.7, 11.5),)
    coordinator_class = LombardyCoordinator
