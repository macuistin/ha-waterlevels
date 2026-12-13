"""Data coordinator for PEGELONLINE (Germany) stations."""

from __future__ import annotations

import logging
from typing import Any

from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.update_coordinator import UpdateFailed

from .api import Reading, WaterlevelError
from .const import DOMAIN, PEGELONLINE_STATION_PAGE_URL, TREND_RATE, WATER_LEVEL
from .coordinator import StationCoordinator, WaterlevelConfigEntry, trend_rate
from .pegelonline_api import EXTRA_SERIES, FLOW_SERIES, LEVEL_SERIES, PegelonlineApi
from .thresholds import gauge_mark_thresholds

_LOGGER = logging.getLogger(__name__)
# Each update reads this much history: enough for the trend
RECENT_PERIOD = "PT3H"
EXTRA_KEYS = {key for key, _, _ in EXTRA_SERIES.values()}


class PegelonlineCoordinator(StationCoordinator):
    """Coordinator that fetches the Water Level and Discharge of one German station."""

    manufacturer = "WSV (PEGELONLINE)"
    # Levels are in metres above the gauge's zero, and tidal gauges can read below it
    threshold_limits = (-10.0, 30.0)

    def __init__(self, hass: HomeAssistant, entry: WaterlevelConfigEntry) -> None:
        super().__init__(hass, entry)
        self.api = PegelonlineApi(async_get_clientsession(hass))

    @property
    def device_key(self) -> str:
        return f"de_{self.station}"

    @property
    def device_model(self) -> str:
        return "River gauge station"

    @property
    def configuration_url(self) -> str | None:
        return PEGELONLINE_STATION_PAGE_URL.format(station=self.station)

    def default_thresholds(self) -> tuple[dict[str, float | None], str]:
        """Thresholds from the gauge's navigation marks; unset where it has none.

        Every gauge measures from its own zero and most have no marks, so a gauge without
        them has no defaults and the flood entities stay unknown until the user sets
        thresholds.
        """
        levels = (self.station_info or {}).get("levels", {})
        if (marks := gauge_mark_thresholds(levels)) is not None:
            return dict(marks), "gauge_marks"
        return {"watch": None, "alert": None, "serious": None}, "fallback"

    async def _async_update_data(self) -> dict[str, Any]:
        data: dict[str, Any] = {}
        # Reset per-update metadata, so stale attributes don't survive a failed fetch
        self.sensor_attrs = {}
        try:
            current = await self.api.current(self.station)
        except WaterlevelError as err:
            _LOGGER.debug("Failed to fetch readings for station %s: %s", self.station, err)
            current = {}
        try:
            recent = await self.api.recent_levels(self.station, RECENT_PERIOD)
        except WaterlevelError as err:
            _LOGGER.debug("Failed to fetch %s for station %s: %s", WATER_LEVEL, self.station, err)
            recent = []
        level: Reading | None = current.get(LEVEL_SERIES)
        if recent and (level is None or recent[-1].time > level.time):
            level = recent[-1]
        data[WATER_LEVEL] = self._keep_reading(WATER_LEVEL, level)
        if "discharge" in self.available_sensors:
            data["discharge"] = self._keep_reading("discharge", current.get(FLOW_SERIES))
        for key in (k for k in self.available_sensors if k in EXTRA_KEYS):
            data[key] = self._keep_reading(key, current.get(key))

        if self.last_reading_time is None:
            # Nothing has ever been read, so there is no last value to show. Entities
            # go unavailable (and setup retries); once there is a reading, it is kept
            # through any outage and Data Stale reports its age.
            raise UpdateFailed(
                translation_domain=DOMAIN,
                translation_key="update_failed",
                translation_placeholders={
                    "station": self.station,
                    "error": "no reading available",
                },
            )
        if (kept := self._readings.get(WATER_LEVEL)) and (
            not recent or kept.time > recent[-1].time
        ):
            recent = [*recent, kept]
        data[TREND_RATE] = trend_rate(recent)
        return data
