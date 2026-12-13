"""Data coordinator for IMGW-PIB (Poland) stations."""

from __future__ import annotations

import logging
from typing import Any

from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.update_coordinator import UpdateFailed

from .api import Reading, WaterlevelError
from .const import (
    DOMAIN,
    IMGW_ATTRIBUTION,
    IMGW_STATION_PAGE_URL,
    TREND_RATE,
    WATER_LEVEL,
)
from .coordinator import TREND_WINDOW, StationCoordinator, WaterlevelConfigEntry, trend_rate
from .imgw_api import ImgwApi
from .thresholds import imgw_alarm_thresholds

_LOGGER = logging.getLogger(__name__)


class ImgwCoordinator(StationCoordinator):
    """Coordinator that fetches the Water Level and Discharge of one Polish station."""

    manufacturer = "IMGW-PIB"
    attribution = IMGW_ATTRIBUTION
    # Levels are in metres above the gauge's zero
    threshold_limits = (-5.0, 30.0)

    def __init__(self, hass: HomeAssistant, entry: WaterlevelConfigEntry) -> None:
        super().__init__(hass, entry)
        self.api = ImgwApi(async_get_clientsession(hass))
        # IMGW gives only the newest reading, so the trend is worked out from the ones
        # seen since Home Assistant started
        self._history: list[Reading] = []

    @property
    def device_key(self) -> str:
        return f"pl_{self.station}"

    @property
    def device_model(self) -> str:
        return "River gauge station"

    @property
    def configuration_url(self) -> str | None:
        return IMGW_STATION_PAGE_URL.format(station=self.station)

    def default_thresholds(self) -> tuple[dict[str, float | None], str]:
        """Watch and Alert from IMGW's warning and alarm levels; unset where it has none."""
        levels = (self.station_info or {}).get("levels", {})
        if (alarm := imgw_alarm_thresholds(levels)) is not None:
            return alarm, "alarm_levels"
        return {"watch": None, "alert": None, "serious": None}, "fallback"

    def _remember(self, level: Reading | None) -> None:
        """Add a new level to the history the trend is worked out from."""
        if level is None or any(seen.time == level.time for seen in self._history):
            return
        self._history = sorted([*self._history, level], key=lambda reading: reading.time)
        newest = self._history[-1].time
        self._history = [r for r in self._history if r.time >= newest - TREND_WINDOW]

    async def _async_update_data(self) -> dict[str, Any]:
        data: dict[str, Any] = {}
        # Reset per-update metadata, so stale attributes don't survive a failed fetch
        self.sensor_attrs = {}
        station: dict[str, Any] = {}
        try:
            station = await self.api.station(self.station)
        except WaterlevelError as err:
            _LOGGER.debug("Failed to fetch readings for station %s: %s", self.station, err)
        data[WATER_LEVEL] = self._keep_reading(WATER_LEVEL, station.get("level"))
        if "discharge" in self.available_sensors:
            data["discharge"] = self._keep_reading("discharge", station.get("flow"))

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
        self._remember(self._readings.get(WATER_LEVEL))
        data[TREND_RATE] = trend_rate(self._history)
        return data
