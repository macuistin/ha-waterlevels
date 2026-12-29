"""Czechia: how a station of the Czech Hydrometeorological Institute appears."""

from __future__ import annotations

from ..const import (
    SOURCE_CZ,
)
from ..coordinator import StationCoordinator
from ..country import CountryProvider

# The files change every 10 minutes at most and CHMI asks for no excessive downloading,
# so a station is read every 30 minutes
CHMI_SCAN_INTERVAL = 30


class CzechiaCoordinator(StationCoordinator):
    """How one Czech station appears."""

    source = SOURCE_CZ
    manufacturer = "ČHMÚ"
    # ČHMÚ's terms bar using its data to issue warnings: the integration raises no flood
    # alert, stage or threshold for Czechia. The flood degrees stay on Station Information
    # for the user's own automations
    supports_alerts = False
    default_scan_interval = CHMI_SCAN_INTERVAL
    min_scan_interval = CHMI_SCAN_INTERVAL

    def default_thresholds(self) -> tuple[dict[str, float | None], str]:
        """No thresholds: the flood degrees are published as they are, not turned into stages."""
        return super().default_thresholds()[0], "flood_degrees"


class CzechiaProvider(CountryProvider):
    """Czechia, from CHMI's open data."""

    bounds = ((48.4, 12.0, 51.2, 19.0),)
    source = SOURCE_CZ
    country_name = "Czechia"
    country_code = "CZ"
    publisher = "ČHMÚ"
    attribution = (
        "Source: Czech Hydrometeorological Institute (ČHMÚ). "
        "The data may not be used to issue flood warnings."
    )
    licence = "CC BY 4.0 and ČHMÚ's terms of use"
    coordinator_class = CzechiaCoordinator
