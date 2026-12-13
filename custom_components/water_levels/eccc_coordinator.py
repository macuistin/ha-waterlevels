"""Data coordinator for Environment and Climate Change Canada stations."""

from __future__ import annotations

from datetime import timedelta
import logging
from typing import Any

from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.update_coordinator import UpdateFailed
from homeassistant.util import dt as dt_util

from .api import WaterlevelError
from .const import (
    CONF_SUGGESTED_THRESHOLDS,
    DOMAIN,
    ECCC_STATION_PAGE_URL,
    THRESHOLD_ENTITIES,
    TREND_RATE,
    WATER_LEVEL,
)
from .coordinator import TREND_WINDOW, StationCoordinator, WaterlevelConfigEntry, trend_rate
from .eccc_api import EcccApi
from .thresholds import suggest_thresholds

_LOGGER = logging.getLogger(__name__)
# Each update reads this much history: enough for the trend, and the latest reading
RECENT_PERIOD = TREND_WINDOW + timedelta(minutes=30)


class EcccCoordinator(StationCoordinator):
    """Coordinator that fetches the Water Level and Discharge of one Canadian station."""

    manufacturer = "Environment and Climate Change Canada"
    # Levels are on the station's own datum, which can be well above sea level
    threshold_limits = (-50.0, 5000.0)

    def __init__(self, hass: HomeAssistant, entry: WaterlevelConfigEntry) -> None:
        super().__init__(hass, entry)
        self.api = EcccApi(async_get_clientsession(hass))

    @property
    def device_key(self) -> str:
        return f"eccc_{self.station}"

    @property
    def device_model(self) -> str:
        return "River gauge station"

    @property
    def configuration_url(self) -> str | None:
        return ECCC_STATION_PAGE_URL.format(station=self.station)

    def default_thresholds(self) -> tuple[dict[str, float | None], str]:
        """Thresholds from the percentiles of the station's daily record; unset without one.

        ECCC publishes no alarm levels, and every station measures from its own datum, so a
        station without enough history has no defaults and the flood entities stay unknown
        until the user sets thresholds.
        """
        if self.suggested and all(key in self.suggested for key in THRESHOLD_ENTITIES):
            return {key: self.suggested[key] for key in THRESHOLD_ENTITIES}, "history"
        return {key: None for key in THRESHOLD_ENTITIES}, "fallback"

    async def async_load_background(self) -> None:
        await self.async_load_suggested_thresholds()

    async def async_load_suggested_thresholds(self) -> None:
        """Look up thresholds from the station's daily record, once.

        The result is kept in the config entry, so the long history is only read once.
        """
        if self.suggested is not None:
            return
        try:
            history = await self.api.daily_means(self.station)
        except WaterlevelError as err:
            # Try again next time the station is set up
            _LOGGER.debug("Could not fetch history for station %s: %s", self.station, err)
            return
        self.suggested = suggest_thresholds(history, 0.0) or {}
        self.hass.config_entries.async_update_entry(
            self.config_entry,
            data={**self.config_entry.data, CONF_SUGGESTED_THRESHOLDS: self.suggested},
        )
        self._apply_default_thresholds()
        self.async_update_listeners()

    async def _async_update_data(self) -> dict[str, Any]:
        data: dict[str, Any] = {}
        # Reset per-update metadata, so stale attributes don't survive a failed fetch
        self.sensor_attrs = {}
        try:
            series = await self.api.readings_since(self.station, dt_util.utcnow() - RECENT_PERIOD)
        except WaterlevelError as err:
            _LOGGER.debug("Failed to fetch readings for station %s: %s", self.station, err)
            series = {"level": [], "discharge": []}
        level, flow = series["level"], series["discharge"]
        data[WATER_LEVEL] = self._keep_reading(WATER_LEVEL, level[-1] if level else None)
        if "discharge" in self.available_sensors:
            data["discharge"] = self._keep_reading("discharge", flow[-1] if flow else None)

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
        data[TREND_RATE] = trend_rate(level)
        return data
