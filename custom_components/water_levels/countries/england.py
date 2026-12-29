"""England: how its stations appear. The service reads them."""

from __future__ import annotations

from ..const import CONF_RLOI_ID, EA_STATION_PAGE_URL, SOURCE_EA
from ..coordinator import StationCoordinator
from ..country import CountryProvider
from ..thresholds import stage_scale_thresholds


class EnglandCoordinator(StationCoordinator):
    """How one English station appears."""

    source = SOURCE_EA
    manufacturer = "Environment Agency"
    # Levels are on the station's own datum, which can be well above sea level
    threshold_limits = (-50.0, 1000.0)

    @property
    def configuration_url(self) -> str | None:
        """The station's page, by a number that isn't the station's own; not all have one."""
        if not (page := self.entry_data.get(CONF_RLOI_ID)):
            return None
        return EA_STATION_PAGE_URL.format(rloi_id=page)

    def default_thresholds(self) -> tuple[dict[str, float | None], str]:
        """Thresholds from the station's stage scale; unset where it has none."""
        levels = (self.station_info or {}).get("levels", {})
        if (scale := stage_scale_thresholds(levels)) is not None:
            return dict(scale), "stage_scale"
        return super().default_thresholds()


class EnglandProvider(CountryProvider):
    """England, from the Environment Agency's real-time flood-monitoring API."""

    source = SOURCE_EA
    country_name = "England"
    country_code = "GB"
    publisher = "Environment Agency"
    attribution = (
        "This uses Environment Agency flood and river level data from the real-time data API"
        " (Beta)."
    )
    licence = "Open Government Licence v3.0"
    bounds = ((49.8, -6.5, 55.9, 1.9),)
    coordinator_class = EnglandCoordinator
