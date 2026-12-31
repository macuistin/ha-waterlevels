"""One station read through the Water Levels service, whatever its country."""

from __future__ import annotations

from datetime import timedelta, tzinfo
import logging
from typing import TYPE_CHECKING, Any
from zoneinfo import ZoneInfo

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
from homeassistant.util import dt as dt_util

from .api import Reading, WaterlevelError
from .const import (
    CONF_FLOW_PERCENTILES,
    CONF_MEASUREMENTS,
    CONF_PAST_FLOODS,
    CONF_SERVICE_STATION,
    CONF_SILENT_WHEN_ADDED,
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
from .past_floods import READ_AT, PastFloods, is_due
from .seen_levels import SeenLevels
from .service_api import QUIET_SINCE, PlaceInService, Series, Span
from .service_sensors import day_so_far, in_our_unit
from .stations import Station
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
    the station appears, its limits and its default thresholds.
    """

    provider: ServiceCountryProvider

    def __init__(
        self,
        hass: HomeAssistant,
        entry: ConfigEntry[Any],
        saved: Station,
        provider: ServiceCountryProvider,
    ) -> None:
        super().__init__(hass, entry, saved, provider)
        # The station's own update interval. `update_interval` is shorter after a failed read
        assert self.update_interval is not None
        self.update_every: timedelta = self.update_interval
        self._service_station: str = self.entry_data[CONF_SERVICE_STATION]
        self._measurements: dict[str, str] = self._read_measurements()
        self._beside: list[str] = self._read_beside_the_service()
        self._seen = SeenLevels()
        self._asked_since_when = False
        provider.readings.want(
            (self._series(name) for name in self._measurements.values()), self.update_every
        )
        if self.source == SOURCE_OPW:
            provider.readings.want([self._week], WEEK_TTL)

    def _series(self, measurement: str, span: Span = Span.DAY) -> Series:
        return Series(self.provider.service_code, self._service_station, measurement, span)

    def place_in_service(self) -> PlaceInService | None:
        """The station as the service knows it. None for one with no place of its own."""
        if self.latitude is None or self.longitude is None:
            return None
        return PlaceInService(
            self.provider.service_code, self._service_station, self.latitude, self.longitude
        )

    @property
    def _week(self) -> Series:
        """The last week of levels, read seldom: each day's are read anyway."""
        return self._series("level", Span.WEEK)

    def _read_measurements(self) -> dict[str, str]:
        """The sensors to read: not those the user has switched off, which would cost a request.

        Switching one on again reloads the entry, so it is read from then on.
        """
        registry = er.async_get(self.hass)
        known: dict[str, str] = self.entry_data.get(CONF_MEASUREMENTS, {WATER_LEVEL: "level"})
        return {key: name for key, name in known.items() if not self._is_off(registry, key)}

    def _read_beside_the_service(self) -> list[str]:
        """The sensors that the integration reads itself, where the country has such a source."""
        if self.provider.beside is None:
            return []
        registry = er.async_get(self.hass)
        known = self.entry_data.get(CONF_MEASUREMENTS, {})
        return [
            key
            for key in self.available_sensors
            if key not in known and not self._is_off(registry, key)
        ]

    async def _newest_beside(self) -> dict[str, list[Reading]]:
        if self.provider.beside is None or not self._beside:
            return {}
        try:
            newest = await self.provider.beside.newest(self.station)
        except WaterlevelError as err:
            _LOGGER.debug("Could not read more of station %s: %s", self.station, err)
            newest = {}
        return {key: [newest[key]] if key in newest else [] for key in self._beside}

    def _is_off(self, registry: er.EntityRegistry, key: str) -> bool:
        if key == self.main_sensor or (key == "discharge" and self.flow_percentiles):
            # The stage, the trend, the percentile and the station's last reading come from these
            return False
        unique_id = f"{DOMAIN}_{self.device_key}_{key}"
        entity_id = registry.async_get_entity_id("sensor", DOMAIN, unique_id)
        entity = registry.async_get(entity_id) if entity_id else None
        return entity is not None and entity.disabled

    def default_thresholds(self) -> tuple[dict[str, float | None], str]:
        """The country's own, then the service's levels, then the station's history."""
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
        await self._async_look_up_history()
        await self._async_look_up_floods()

    async def _async_look_up_floods(self) -> None:
        """The floods before, once a week at most. A gauge with no level has none to compare."""
        if (
            not self.provider.has_floods
            or WATER_LEVEL not in self.available_sensors
            or not is_due(self.entry_data.get(CONF_PAST_FLOODS))
        ):
            return
        try:
            document = await self.provider.client.past_floods(
                self.provider.service_code, self._service_station
            )
        except WaterlevelError as err:
            # What is known stays, and it is tried again next time the station is set up
            _LOGGER.debug("Could not fetch past floods of station %s: %s", self.station, err)
            return
        self.past_floods = PastFloods.from_document(document)
        self._async_store(**{CONF_PAST_FLOODS: {**document, READ_AT: dt_util.utcnow().isoformat()}})
        self.async_update_listeners()

    async def _async_look_up_history(self) -> None:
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
        self.suggested = suggest_thresholds(days) or {}
        self._async_store(**{CONF_SUGGESTED_THRESHOLDS: self.suggested})
        self._apply_default_thresholds()
        self.async_update_listeners()

    async def async_past_month(self, key: str) -> list[Reading]:
        if (measurement := self._measurements.get(key)) is None:
            return await super().async_past_month(key)
        readings = await self.provider.client.past_month(
            self.provider.service_code, self._service_station, measurement
        )
        return in_our_unit(measurement, readings)

    async def _ask_since_when(self) -> None:
        """When a gauge that has never been read here last reported, where the publisher says."""
        if self._asked_since_when or not self.provider.has_details:
            return
        try:
            details = await self.provider.client.details(
                self.provider.service_code, self._service_station
            )
        except WaterlevelError as err:
            _LOGGER.debug("Could not ask since when %s is quiet: %s", self.station, err)
            return
        self._asked_since_when = True
        since = details.get(QUIET_SINCE)
        self.quiet_since = since if isinstance(since, str) else None

    async def _async_update_data(self) -> dict[str, Any]:
        shared = self.provider.readings
        newest = {
            key: in_our_unit(measurement, await shared.newest(self._series(measurement)))
            for key, measurement in self._measurements.items()
        }
        newest |= await self._newest_beside()
        is_irish = self.source == SOURCE_OPW
        last_week = await shared.newest(self._week) if is_irish else []
        zone = await dt_util.async_get_time_zone(IRISH_ZONE) if is_irish else None
        self.update_interval = min(
            (shared.next_try(self._series(each)) for each in self._measurements.values()),
            default=self.update_every,
        )
        # Nothing waits from here on: the entities may write their states whenever it does, and
        # would show a sensor without its attributes
        self.sensor_attrs = {}
        data: dict[str, Any] = {
            key: self._keep_reading(key, readings[-1] if readings else None)
            for key, readings in newest.items()
        }
        levels = newest.get(WATER_LEVEL, [])
        if WATER_LEVEL in self._beside:
            # Only the newest level is given
            self._seen.add(self._readings.get(WATER_LEVEL))
            levels = self._seen.readings
        # A gauge added while silent has sensors with no value, which is no failure to set up
        if self.last_reading_time is None:
            if not self.entry_data.get(CONF_SILENT_WHEN_ADDED):
                raise self.no_reading()
            await self._ask_since_when()
        self._add_flow_percentile(data)
        if WATER_LEVEL in newest:
            data[TREND_RATE] = trend_rate(levels)
            self._add_trend(levels)
        if is_irish:
            self._add_irish_day(data, levels, zone or ZoneInfo(IRISH_ZONE))
            self._add_irish_week([*last_week, *levels])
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

    def _add_irish_day(self, data: dict[str, Any], levels: list[Reading], zone: tzinfo) -> None:
        """The day's lowest and highest level, which Irish stations always had."""
        day = day_so_far(levels, zone)
        for key, summary in SUMMARY_SENSOR_TYPES.items():
            if key in self.available_sensors:
                data[key] = day.get(summary["summary_col"])

    def _add_irish_week(self, levels: list[Reading]) -> None:
        """The week's lowest and highest level, on the Water Level sensor."""
        if week := [reading.value for reading in levels]:
            self.sensor_attrs.setdefault(WATER_LEVEL, {}).update(
                week_min=round(min(week), 3), week_max=round(max(week), 3)
            )
