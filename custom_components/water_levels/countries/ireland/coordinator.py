"""Coordinator for stations published by waterlevel.ie (OPW)."""

from __future__ import annotations

import asyncio
import contextlib
from datetime import datetime, timedelta
import logging
from typing import Any

from homeassistant.config_entries import ConfigEntry, ConfigSubentry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.update_coordinator import UpdateFailed
from homeassistant.util import dt as dt_util

from ...api import Reading, StationNotFound, WaterlevelApi, WaterlevelError
from ...const import (
    CONF_FLOW_PERCENTILES,
    CONF_STATION_INFO,
    CONF_SUGGESTED_THRESHOLDS,
    DOMAIN,
    FLOW_PERCENTILE,
    HYDRO_SENSOR_TYPES,
    SENSOR_TYPES,
    SUMMARY_SENSOR_TYPES,
    THRESHOLD_ENTITIES,
    TREND_RATE,
    WATER_LEVEL,
)
from ...coordinator import LATEST_FEED_TTL, StationCoordinator, trend_rate
from ...flow import flow_percentile
from ...thresholds import alarm_thresholds, datum_offset, suggest_thresholds

_LOGGER = logging.getLogger(__name__)
# Daily summaries only change once a day
SUMMARY_TTL = timedelta(hours=1)
# Trend threshold: ±this many metres vs a reading TREND_LOOKBACK earlier = rising/falling
TREND_THRESHOLD = 0.02
TREND_LOOKBACK = timedelta(hours=2)
# The reference reading may be this far from TREND_LOOKBACK before there is no trend
TREND_LOOKBACK_TOLERANCE = timedelta(minutes=45)
DATA_LATEST = f"{DOMAIN}_latest"


class LatestReadings:
    """Shared copy of the all-stations latest-readings feed.

    Every station's coordinator reads from one copy, so the feed is fetched at
    most once per LATEST_FEED_TTL however many stations are configured.
    """

    def __init__(self, api: WaterlevelApi) -> None:
        self._api = api
        self._data: dict[str, dict[str, Reading]] = {}
        self._fetched: datetime | None = None
        self._lock = asyncio.Lock()

    async def get(self, station: str) -> dict[str, Reading]:
        """Latest readings for one station, as {sensor: Reading}."""
        async with self._lock:
            now = dt_util.utcnow()
            if self._fetched is None or now - self._fetched >= LATEST_FEED_TTL:
                # Set before fetching so a broken feed isn't retried by every station
                self._fetched = now
                try:
                    self._data = await self._api.latest()
                except WaterlevelError as err:
                    _LOGGER.debug("Latest-readings feed unavailable: %s", err)
        return self._data.get(station, {})


def async_get_latest(hass: HomeAssistant) -> LatestReadings:
    """Return the shared latest-readings feed, creating it on first use.

    It is shared by every config entry, so it lives in hass.data rather than in one
    entry's runtime_data.
    """
    latest: LatestReadings | None = hass.data.get(DATA_LATEST)
    if latest is None:
        latest = hass.data[DATA_LATEST] = LatestReadings(
            WaterlevelApi(async_get_clientsession(hass))
        )
    return latest


class WaterlevelCoordinator(StationCoordinator):
    """Coordinator that fetches data for all sensors on one OPW station."""

    supports_redetect = True

    def __init__(
        self,
        hass: HomeAssistant,
        entry: ConfigEntry[Any],
        subentry: ConfigSubentry | None = None,
    ) -> None:
        super().__init__(hass, entry, subentry)
        self.api = WaterlevelApi(async_get_clientsession(hass))
        self._latest = async_get_latest(hass)
        # The last good week of water levels, kept across updates like the readings
        self._week: dict[str, list[Reading]] = {}
        # Daily summaries by source sensor, refreshed every SUMMARY_TTL
        self._summaries: dict[str, dict[str, float | None]] = {}
        self._summaries_fetched: datetime | None = None
        # Only attempt the GeoJSON coordinate fetch once per session
        self._coord_fetch_attempted: bool = False

    async def async_prepare(self) -> None:
        # Before the first update, so the percentile has its flows from the start
        await self.async_load_flow_percentiles()

    async def async_load_background(self) -> None:
        """Look up what Hydro-Data holds about the station, once: thresholds, then details."""
        await self.async_load_suggested_thresholds()
        await self.async_load_station_info()

    def default_thresholds(self) -> tuple[dict[str, float | None], str]:
        """The thresholds used until the user sets their own, and where they come from.

        The source is "alarm_levels" (the station's OPW alarm levels), "history"
        (percentiles of its daily record) or "fallback" (none: a station with neither
        has no levels of its own, so Flood Stage is unknown until you set them).
        """
        if alarm := alarm_thresholds((self.station_info or {}).get("levels", {})):
            return dict(alarm), "alarm_levels"
        if self.suggested and all(key in self.suggested for key in THRESHOLD_ENTITIES):
            return {key: self.suggested[key] for key in THRESHOLD_ENTITIES}, "history"
        # The fixed Barrow values mean nothing at another gauge (a tidal pier, say)
        return {key: None for key in THRESHOLD_ENTITIES}, "fallback"

    async def async_load_suggested_thresholds(self) -> None:
        """Look up thresholds from the station's OPW Hydro-Data history, once.

        Thresholds the user hasn't set move to the suggestions. The result is kept in
        the config entry so the (large) history file is only fetched once per station.
        """
        if self.suggested is not None or WATER_LEVEL not in self.available_sensors:
            return
        try:
            history = await self.api.hydro_series(self.station, "S", "year", "WEB.Day.Mean")
            recent = await self.api.hydro_series(self.station, "S", "week")
        except StationNotFound:
            history = recent = []
        except WaterlevelError as err:
            # Try again next time the station is set up
            _LOGGER.debug("Could not fetch history for station %s: %s", self.station, err)
            return
        offset = datum_offset(self._week.get(WATER_LEVEL, []), recent)
        self.suggested = (suggest_thresholds(history, offset) if offset is not None else None) or {}
        _LOGGER.debug("Suggested thresholds for station %s: %s", self.station, self.suggested)
        self._async_store(**{CONF_SUGGESTED_THRESHOLDS: self.suggested})
        self._apply_default_thresholds()
        self.async_update_listeners()

    async def async_load_station_info(self) -> None:
        """Look up the station's Hydro-Data details and alarm levels, once.

        The alarm levels are on Hydro-Data's absolute datum, so they are shifted onto
        the staff gauge the Water Level sensor reads, the same way the threshold
        suggestions are. The result is kept in the config entry.
        """
        if self.station_info is not None:
            return
        info: dict[str, str | float] = {}
        absolute: dict[str, float] = {}
        recent: list[Reading] = []
        try:
            with contextlib.suppress(StationNotFound):
                info = await self.api.station_info(self.station)
            if WATER_LEVEL in self.available_sensors:
                with contextlib.suppress(StationNotFound):
                    absolute = await self.api.alarm_levels(self.station)
                if absolute:
                    with contextlib.suppress(StationNotFound):
                        recent = await self.api.hydro_series(self.station, "S", "week")
        except WaterlevelError as err:
            # Try again next time the station is set up
            _LOGGER.debug("Could not fetch details for station %s: %s", self.station, err)
            return
        levels: dict[str, float] = {}
        if (offset := datum_offset(self._week.get(WATER_LEVEL, []), recent)) is not None:
            levels = {name: round(value + offset, 2) for name, value in absolute.items()}
        self.station_info = {"details": info, "levels": levels}
        _LOGGER.debug("Details for station %s: %s", self.station, self.station_info)
        self._async_store(**{CONF_STATION_INFO: self.station_info})
        self._apply_default_thresholds()
        self.async_update_listeners()

    async def async_load_flow_percentiles(self) -> None:
        """Look up the station's flow percentiles from Hydro-Data, once.

        They describe the station's whole record, so the result is kept in the config entry.
        """
        if self.flow_percentiles is not None or "discharge" not in self.available_sensors:
            return
        try:
            percentiles = await self.api.flow_percentiles(self.station)
        except StationNotFound:
            percentiles = {}
        except WaterlevelError as err:
            # Try again next time the station is set up
            _LOGGER.debug("Could not fetch flow percentiles for station %s: %s", self.station, err)
            return
        self.flow_percentiles = percentiles
        self._async_store(**{CONF_FLOW_PERCENTILES: percentiles})

    async def _async_update_data(self) -> dict[str, Any]:
        self.sensor_attrs = {}  # a failed fetch must not leave last update's attributes behind
        await self._async_fetch_coordinates_once()

        live_keys = [k for k in self.available_sensors if k in SENSOR_TYPES]
        summary_keys = [k for k in self.available_sensors if k in SUMMARY_SENSOR_TYPES]

        latest = await self._latest.get(self.station)
        if WATER_LEVEL in live_keys and (fetched := await self._fetch_week(WATER_LEVEL)):
            self._week[WATER_LEVEL] = fetched
        await self._refresh_summaries(summary_keys)

        data: dict[str, Any] = {}
        for key in live_keys:
            data[key] = self._keep_reading(key, await self._current_reading(key, latest))
        await self._read_hydro_sensors(data)
        self._add_flow_percentile(data)
        self._add_trend_rate(data)
        self._raise_if_never_read(live_keys)
        for key in summary_keys:
            summary_config = SUMMARY_SENSOR_TYPES[key]
            data[key] = self._summaries.get(summary_config["summary_source"], {}).get(
                summary_config["summary_col"]
            )
        self._add_water_level_trend()
        return data

    async def _async_fetch_coordinates_once(self) -> None:
        """Look up the station's position once per session when setup had none."""
        if self.latitude is None and not self._coord_fetch_attempted:
            self._coord_fetch_attempted = True
            if coords := await self.api.station_coords(self.station):
                self.latitude, self.longitude = coords

    async def _current_reading(self, key: str, latest: dict[str, Reading]) -> Reading | None:
        """The newest reading of a live sensor, from the feed or the station's CSVs."""
        reading = latest.get(key)
        if key == WATER_LEVEL and (week := self._week.get(WATER_LEVEL)):
            # The week CSV has the history the trend and week stats need;
            # use whichever of it and the feed is newer for the current value
            if reading is None or week[-1].time > reading.time:
                reading = week[-1]
            values = [r.value for r in week]
            self.sensor_attrs.setdefault(key, {}).update(
                week_min=round(min(values), 3), week_max=round(max(values), 3)
            )
        if reading is None:
            reading = await self._fetch_last_reading(key)
        return reading

    async def _read_hydro_sensors(self, data: dict[str, Any]) -> None:
        """Add the sensors that only Hydro-Data publishes."""
        for key in (k for k in self.available_sensors if k in HYDRO_SENSOR_TYPES):
            hydro_config = HYDRO_SENSOR_TYPES[key]
            try:
                readings = await self.api.hydro_series(
                    self.station, hydro_config["hydro_param"], "week", hydro_config["hydro_series"]
                )
            except WaterlevelError as err:
                _LOGGER.debug("Failed to fetch %s for station %s: %s", key, self.station, err)
                readings = []
            data[key] = self._keep_reading(key, readings[-1] if readings else None)

    def _add_flow_percentile(self, data: dict[str, Any]) -> None:
        if self.flow_percentiles and "discharge" in data:
            data[FLOW_PERCENTILE] = flow_percentile(data["discharge"], self.flow_percentiles)
            # The percentile is as old as the flow it comes from
            self.sensor_attrs[FLOW_PERCENTILE] = {
                k: v
                for k, v in self.sensor_attrs.get("discharge", {}).items()
                if k in ("last_reported", "stale")
            }

    def _add_trend_rate(self, data: dict[str, Any]) -> None:
        """Rate of change from the last few hours of water levels."""
        if week := self._week.get(WATER_LEVEL):
            current = self._readings.get(WATER_LEVEL)
            if current and current.time > week[-1].time:
                week = [*week, current]
            data[TREND_RATE] = trend_rate(week)

    def _raise_if_never_read(self, live_keys: list[str]) -> None:
        """Fail the update only for a station nothing has ever been read from.

        With no reading there is no last value to show, so entities go unavailable
        (and setup retries). Once there is a reading, it is kept through any outage
        and Data Stale reports its age. The coordinator logs this once, and again
        when the station recovers.
        """
        if live_keys and self.last_reading_time is None:
            raise UpdateFailed(
                translation_domain=DOMAIN,
                translation_key="update_failed",
                translation_placeholders={
                    "station": self.station,
                    "error": "no reading available",
                },
            )

    def _add_water_level_trend(self) -> None:
        """Compare the water level with a reading from about TREND_LOOKBACK earlier."""
        current = self._readings.get(WATER_LEVEL)
        week = self._week.get(WATER_LEVEL)
        if not (current and week):
            return
        target = current.time - TREND_LOOKBACK
        earlier = min(week, key=lambda r: abs(r.time - target))
        if abs(earlier.time - target) > TREND_LOOKBACK_TOLERANCE:
            return
        delta = current.value - earlier.value
        if delta > TREND_THRESHOLD:
            trend = "rising"
        elif delta < -TREND_THRESHOLD:
            trend = "falling"
        else:
            trend = "steady"
        self.sensor_attrs.setdefault(WATER_LEVEL, {})["trend"] = trend

    async def _fetch_week(self, sensor: str) -> list[Reading]:
        """Week of readings for a sensor, or [] if it can't be fetched."""
        try:
            return await self.api.series(self.station, sensor, "week")
        except WaterlevelError as err:
            _LOGGER.debug("Failed to fetch %s for station %s: %s", sensor, self.station, err)
            return []

    async def _fetch_last_reading(self, sensor: str) -> Reading | None:
        """Last reading from the day CSV, falling back to the week CSV."""
        for period in ("day", "week"):
            try:
                if readings := await self.api.series(self.station, sensor, period):
                    return readings[-1]
            except WaterlevelError as err:
                _LOGGER.debug(
                    "Failed to fetch %s %s for station %s: %s", period, sensor, self.station, err
                )
        return None

    async def _refresh_summaries(self, summary_keys: list[str]) -> None:
        """Re-fetch daily summaries when older than SUMMARY_TTL; keep old ones on failure."""
        now = dt_util.utcnow()
        if not summary_keys or (
            self._summaries_fetched and now - self._summaries_fetched < SUMMARY_TTL
        ):
            return
        self._summaries_fetched = now
        sources = list(
            dict.fromkeys(SUMMARY_SENSOR_TYPES[k]["summary_source"] for k in summary_keys)
        )
        results = await asyncio.gather(
            *(self.api.daily_summary(self.station, src) for src in sources),
            return_exceptions=True,
        )
        for src, result in zip(sources, results, strict=True):
            if isinstance(result, BaseException):
                _LOGGER.debug(
                    "Failed to fetch summary for station %s / %s: %s", self.station, src, result
                )
            elif result:
                self._summaries[src] = result
