"""Ireland: how its stations appear. The service reads them.

This was the first source, when every station was its own config entry, so its stations keep a
device key with no prefix.
"""

from __future__ import annotations

from ..const import SOURCE_OPW, STATION_PAGE_URL
from ..coordinator import StationCoordinator
from ..country import CountryProvider
from ..thresholds import alarm_thresholds


class IrelandCoordinator(StationCoordinator):
    """How one Irish station appears."""

    source = SOURCE_OPW
    manufacturer = "OPW Ireland"

    @classmethod
    def device_key_of(cls, ref: str) -> str:
        """The station's 5-digit number alone, which has never changed."""
        return ref

    @property
    def configuration_url(self) -> str | None:
        return STATION_PAGE_URL.format(station_padded=self.station.zfill(10))

    def default_thresholds(self) -> tuple[dict[str, float | None], str]:
        """The station's OPW alarm levels, where it has them; unset otherwise."""
        levels = (self.station_info or {}).get("levels", {})
        if (alarm := alarm_thresholds(levels)) is not None:
            return dict(alarm), "alarm_levels"
        return super().default_thresholds()


class IrelandProvider(CountryProvider):
    """Ireland, from waterlevel.ie (OPW)."""

    source = SOURCE_OPW
    country_name = "Ireland"
    country_code = "IE"
    publisher = "Office of Public Works"
    attribution = (
        "Contains Irish Public Sector Information licensed under a Creative Commons Attribution"
        " 4.0 International (CC BY 4.0) licence (source http://waterlevel.ie — provided by the"
        " Office of Public Works.)"
    )
    licence = "Creative Commons Attribution 4.0"
    bounds = ((51.3, -10.8, 55.5, -5.9),)
    coordinator_class = IrelandCoordinator
