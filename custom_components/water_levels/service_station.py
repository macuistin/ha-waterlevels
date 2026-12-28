"""One station read through the Water Levels service, whatever its country."""

from __future__ import annotations

from datetime import timedelta
import logging
from typing import TYPE_CHECKING, Any
from zoneinfo import ZoneInfo

from homeassistant.config_entries import ConfigEntry, ConfigSubentry
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
from homeassistant.util import dt as dt_util

from .api import Reading, WaterlevelError
from .const import (
    CONF_FLOW_PERCENTILES,
    CONF_MEASUREMENTS,
    CONF_RLOI_ID,
    CONF_SERVICE_STATION,
    CONF_SUGGESTED_THRESHOLDS,
    DOMAIN,
    FLOW_PERCENTILE,
    SOURCE_EA,
    SOURCE_OPW,
    SOURCE_PEGELONLINE,
    SOURCE_US,
    SUMMARY_SENSOR_TYPES,
    THRESHOLD_ENTITIES,
    TREND_RATE,
    WATER_LEVEL,
)
from .coordinator import StationCoordinator, trend_rate, trend_word
from .flow import flow_percentile
from .service_api import series_path
from .service_sensors import day_so_far, in_our_unit
from .thresholds import suggest_thresholds

if TYPE_CHECKING:
    from .service_country import ServiceCountryProvider

_LOGGER = logging.getLogger(__name__)
# Days and weeks of an Irish station are counted where the gauge stands
IRISH_ZONE = "Europe/Dublin"
# The week of levels behind the lowest and highest of the week hardly changes in this long
WEEK_TTL = timedelta(hours=6)
# What a source calls the levels it publishes, for Station Information
PUBLISHED_AS = {
    SOURCE_EA: "stage_scale",
    SOURCE_PEGELONLINE: "gauge_marks",
    SOURCE_US: "flood_stages",
}


class ServiceStation(StationCoordinator):
    """Reads a station from the service.

    It is put in front of a country's own coordinator (see `through_service`), which still says how
    the station appears, its limits and its default thresholds. Only the reading is replaced.
    """

    def __init__(
        self,
        hass: HomeAssistant,
        entry: ConfigEntry[Any],
        subentry: ConfigSubentry,
        provider: ServiceCountryProvider,
    ) -> None:
        # First, as the shared part works out the default thresholds, which ask for the source
        self.provider = provider
        self.source = provider.source
        # Not the country's own: that one makes the publisher's client, which nothing here uses
        StationCoordinator.__init__(self, hass, entry, subentry)
        self.rloi_id: str | None = self.entry_data.get(CONF_RLOI_ID) or None
        self._service_station: str = self.entry_data.get(CONF_SERVICE_STATION, self.station)
        self._measurements: dict[str, str] = self._read_measurements()
        self._week: list[Reading] = []
        self._week_read = dt_util.utc_from_timestamp(0)
        provider.readings.want(
            (self._path(name) for name in self._measurements.values()), self.update_every
        )

    @property
    def update_every(self) -> timedelta:
        """The station's update interval, which is always set."""
        assert self.update_interval is not None
        return self.update_interval

    def _path(self, measurement: str) -> str:
        return series_path(self.provider.service_code, self._service_station, measurement)

    def _read_measurements(self) -> dict[str, str]:
        """The sensors to read: not those the user has switched off, which would cost a request.

        Switching one on again reloads the entry, so it is read from then on.
        """
        registry = er.async_get(self.hass)
        known: dict[str, str] = self.entry_data.get(CONF_MEASUREMENTS, {WATER_LEVEL: "level"})
        return {key: name for key, name in known.items() if not self._is_off(registry, key)}

    def _is_off(self, registry: er.EntityRegistry, key: str) -> bool:
        if key == WATER_LEVEL or (key == "discharge" and self.flow_percentiles):
            # The stage, the trend and the percentile come from these
            return False
        unique_id = f"{DOMAIN}_{self.device_key}_{key}"
        entity_id = registry.async_get_entity_id("sensor", DOMAIN, unique_id)
        entity = registry.async_get(entity_id) if entity_id else None
        return entity is not None and entity.disabled

    def default_thresholds(self) -> tuple[dict[str, float | None], str]:
        """As the country's own reader gives them, then the service's levels, then the history."""
        defaults, origin = super().default_thresholds()
        if origin != "fallback":
            return defaults, origin
        levels = (self.station_info or {}).get("levels", {})
        if any(stage in levels for stage in THRESHOLD_ENTITIES):
            published = {stage: levels.get(stage) for stage in THRESHOLD_ENTITIES}
            return published, PUBLISHED_AS.get(self.source, "alarm_levels")
        if self.suggested and all(stage in self.suggested for stage in THRESHOLD_ENTITIES):
            return {stage: self.suggested[stage] for stage in THRESHOLD_ENTITIES}, "history"
        return {stage: None for stage in THRESHOLD_ENTITIES}, "fallback"

    async def async_prepare(self) -> None:
        """Look up an Irish station's flow percentiles, once, so the first update has them."""
        if (
            self.source != SOURCE_OPW
            or self.flow_percentiles is not None
            or "discharge" not in self.available_sensors
        ):
            return
        try:
            self.flow_percentiles = await self.provider.client.flow_percentiles(
                self.provider.service_code, self._service_station
            )
        except WaterlevelError as err:
            # Try again next time the station is set up
            _LOGGER.debug("Could not fetch flow percentiles for station %s: %s", self.station, err)
            return
        self._async_store(**{CONF_FLOW_PERCENTILES: self.flow_percentiles})

    async def async_load_background(self) -> None:
        """Suggest thresholds from the station's history, once, where it publishes no levels."""
        if (
            self.suggested is not None
            or not self.provider.has_days
            or not self.supports_alerts
            or WATER_LEVEL not in self.available_sensors
            or self.default_thresholds()[1] != "fallback"
        ):
            return
        try:
            days = await self.provider.client.days(
                self.provider.service_code, self._service_station
            )
        except WaterlevelError as err:
            # Try again next time the station is set up
            _LOGGER.debug("Could not fetch history for station %s: %s", self.station, err)
            return
        self.suggested = suggest_thresholds(days, 0.0) or {}
        self._async_store(**{CONF_SUGGESTED_THRESHOLDS: self.suggested})
        self._apply_default_thresholds()
        self.async_update_listeners()

    async def _async_update_data(self) -> dict[str, Any]:
        self.sensor_attrs = {}
        levels: list[Reading] = []
        data: dict[str, Any] = {}
        for key, measurement in self._measurements.items():
            newest = await self.provider.readings.newest(self._path(measurement))
            readings = in_our_unit(measurement, newest)
            data[key] = self._keep_reading(key, readings[-1] if readings else None)
            if key == WATER_LEVEL:
                levels = readings
        if self.last_reading_time is None:
            raise self.no_reading()
        self._add_flow_percentile(data)
        if WATER_LEVEL in self._measurements:
            data[TREND_RATE] = trend_rate(levels)
            self._add_trend(levels)
        if self.source == SOURCE_OPW:
            await self._add_irish_extras(data, levels)
        return data

    def _add_trend(self, levels: list[Reading]) -> None:
        if trend := trend_word(self._readings.get(WATER_LEVEL), levels):
            self.sensor_attrs.setdefault(WATER_LEVEL, {})["trend"] = trend

    def _add_flow_percentile(self, data: dict[str, Any]) -> None:
        """Where the flow sits in the station's record, for a station that has its percentiles."""
        if not self.flow_percentiles or "discharge" not in data:
            return
        data[FLOW_PERCENTILE] = flow_percentile(data["discharge"], self.flow_percentiles)
        # The percentile is as old as the flow it comes from
        flow = self.sensor_attrs.get("discharge", {})
        self.sensor_attrs[FLOW_PERCENTILE] = {
            name: flow[name] for name in ("last_reported", "stale") if name in flow
        }

    async def _add_irish_extras(self, data: dict[str, Any], levels: list[Reading]) -> None:
        """The day's and the week's lowest and highest level, which Irish stations always had."""
        zone = await dt_util.async_get_time_zone(IRISH_ZONE) or ZoneInfo(IRISH_ZONE)
        day = day_so_far(levels, zone)
        for key, summary in SUMMARY_SENSOR_TYPES.items():
            if key in self.available_sensors:
                data[key] = day.get(summary["summary_col"])
        await self._refresh_week()
        if week := [r.value for r in [*self._week, *levels]]:
            self.sensor_attrs.setdefault(WATER_LEVEL, {}).update(
                week_min=round(min(week), 3), week_max=round(max(week), 3)
            )

    async def _refresh_week(self) -> None:
        """Read the last week of levels, seldom: each day's are read anyway."""
        now = dt_util.utcnow()
        if now - self._week_read < WEEK_TTL:
            return
        self._week_read = now
        try:
            self._week = await self.provider.client.series(f"{self._path('level')}&span=week")
        except WaterlevelError as err:
            _LOGGER.debug("Could not fetch the week of station %s: %s", self.station, err)
