"""USA: how a station of the USGS appears. The service reads it."""

from __future__ import annotations

from .const import (
    SOURCE_US,
    THRESHOLD_ENTITIES,
)
from .coordinator import StationCoordinator
from .country import CountryProvider

# NOAA's flood stages, lowest first
FLOOD_STAGES = ("action", "minor", "moderate", "major")


def flood_stage_thresholds(levels: dict[str, float]) -> dict[str, float] | None:
    """Watch, alert and serious from a gauge's NOAA flood stages.

    The first three of action, minor, moderate and major that the gauge defines, so a gauge
    with an action stage starts Watch there, and one without starts at minor flooding. The
    highest stage is still shown on the Station Information sensor. None without any.
    """
    stages = [levels[stage] for stage in FLOOD_STAGES if stage in levels][: len(THRESHOLD_ENTITIES)]
    if len(stages) < len(THRESHOLD_ENTITIES):
        return None
    return dict(zip(THRESHOLD_ENTITIES, stages, strict=True))


class UsaCoordinator(StationCoordinator):
    """How one US station appears."""

    source = SOURCE_US
    manufacturer = "USGS"
    # Gage heights are on each site's own datum
    threshold_limits = (-50.0, 1000.0)

    def default_thresholds(self) -> tuple[dict[str, float | None], str]:
        """NOAA's flood stages for the gauge, where it has them; unset otherwise."""
        levels = (self.station_info or {}).get("levels", {})
        if (stages := flood_stage_thresholds(levels)) is not None:
            return dict(stages), "flood_stages"
        return super().default_thresholds()


class UsaProvider(CountryProvider):
    """The USA, from USGS."""

    source = SOURCE_US
    country_name = "United States"
    country_code = "US"
    publisher = "USGS"
    attribution = (
        "Credit: U.S. Geological Survey. Flood stages: NOAA National Weather Service. "
        "USGS data are provisional and subject to revision."
    )
    licence = "Public domain (US government work)"
    coordinator_class = UsaCoordinator
