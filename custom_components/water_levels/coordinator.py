"""Data coordinator for the Waterlevel.ie integration."""

from __future__ import annotations

from collections.abc import Mapping
from datetime import datetime, timedelta
import logging
from typing import Any

from homeassistant.components.sensor import SensorEntity
from homeassistant.config_entries import ConfigEntry, ConfigSubentry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator
from homeassistant.util import dt as dt_util

from .api import Reading
from .const import (
    CONF_ALERT_STAGE,
    CONF_AVAILABLE_SENSORS,
    CONF_FLOW_PERCENTILES,
    CONF_LATITUDE,
    CONF_LONGITUDE,
    CONF_SCAN_INTERVAL,
    CONF_STALE_HOURS,
    CONF_STATION,
    CONF_STATION_INFO,
    CONF_STATION_NAME,
    CONF_SUGGESTED_THRESHOLDS,
    DEFAULT_ALERT_STAGE,
    DEFAULT_SCAN_INTERVAL,
    DEFAULT_STALE_HOURS,
    DOMAIN,
    FLOOD_STAGES,
    MIN_SCAN_INTERVAL,
    SENSOR_TYPES,
    STATION_PAGE_URL,
    THRESHOLD_ENTITIES,
    WATER_LEVEL,
)

_LOGGER = logging.getLogger(__name__)
# OPW asks for bulk files to be fetched no more than once every 15 minutes
LATEST_FEED_TTL = timedelta(minutes=15)
# The trend rate is fitted over this much recent history...
TREND_WINDOW = timedelta(hours=3)
# ...and needs readings spanning at least this long
TREND_MIN_SPAN = timedelta(minutes=45)

type WaterlevelConfigEntry = ConfigEntry[StationCoordinator]


def trend_rate(readings: list[Reading]) -> float | None:
    """Rate of change in m/h: the least-squares slope over the last TREND_WINDOW.

    readings must be oldest first. Returns None without enough recent readings.
    """
    if not readings:
        return None
    recent = [r for r in readings if r.time >= readings[-1].time - TREND_WINDOW]
    if len(recent) < 3 or recent[-1].time - recent[0].time < TREND_MIN_SPAN:
        return None
    hours = [(r.time - recent[0].time).total_seconds() / 3600 for r in recent]
    mean_h = sum(hours) / len(hours)
    mean_v = sum(r.value for r in recent) / len(recent)
    slope = sum((h - mean_h) * (r.value - mean_v) for h, r in zip(hours, recent, strict=True))
    return round(slope / sum((h - mean_h) ** 2 for h in hours), 3)


class StationCoordinator(DataUpdateCoordinator[dict[str, Any]]):
    """What every source's coordinator shares: one station's readings and flood stage.

    A source (OPW, the Environment Agency, ...) subclasses this, reads its own API in
    _async_update_data and says how its station appears as a device. The platforms only
    use what is defined here, so they work for every source.
    """

    # A station's own config entry, or the country entry that holds it as a subentry
    config_entry: ConfigEntry[Any]
    # How the station appears in Home Assistant's device registry
    manufacturer: str = "OPW Ireland"
    # The credit a source's terms ask to be shown with its data; shown on every entity
    attribution: str | None = None
    # Limits of the flood threshold number entities, in metres
    threshold_limits: tuple[float, float] = (0.0, 15.0)
    # Update interval in minutes: the default, and the shortest the options allow
    default_scan_interval: int = DEFAULT_SCAN_INTERVAL
    # How old the newest reading may be before the station counts as stale. A source that
    # publishes one value a day says so here.
    default_stale_hours: int = DEFAULT_STALE_HOURS
    min_scan_interval: int = MIN_SCAN_INTERVAL
    # The sensors whose newest reading says whether the station is reporting. A source with
    # stations that have no level, only a flow, names both.
    reading_keys: tuple[str, ...] = SENSOR_TYPES
    # Whether the integration raises flood alerts for the source: Flood Alert, Flood Stage,
    # the threshold numbers and the alert stage option. A source whose terms bar using its
    # data for warnings sets this False and leaves alerting to the user's own automations
    supports_alerts: bool = True
    # Whether the options can look the station's sensors up again (a source's sensors may be fixed)
    supports_redetect: bool = False

    def __init__(
        self,
        hass: HomeAssistant,
        entry: ConfigEntry[Any],
        subentry: ConfigSubentry | None = None,
    ) -> None:
        # A country entry holds each station as a subentry: the station's own data is
        # there, and the options (intervals, alert stage) are the country's
        self.subentry = subentry
        data = subentry.data if subentry is not None else entry.data
        self.entry_data: Mapping[str, Any] = data
        self.station: str = data[CONF_STATION]
        self.station_name: str = data[CONF_STATION_NAME]
        self.available_sensors: list[str] = data.get(CONF_AVAILABLE_SENSORS, [])
        self.latitude: float | None = data.get(CONF_LATITUDE)
        self.longitude: float | None = data.get(CONF_LONGITUDE)
        # Thresholds suggested from the station's history: None until looked up,
        # {} when the station has no usable history
        self.suggested: dict[str, float] | None = data.get(CONF_SUGGESTED_THRESHOLDS)
        # What the source publishes about the station, None until looked up: its
        # details, and reference levels in the same units as the Water Level sensor
        self.station_info: dict[str, Any] | None = data.get(CONF_STATION_INFO)
        # The station's flow percentiles ({"p50": m³/s, ...}): None until looked up,
        # {} when the source publishes none
        self.flow_percentiles: dict[str, float] | None = data.get(CONF_FLOW_PERCENTILES)
        # Flood thresholds start at the defaults (see default_thresholds) and are
        # overridden by the number entities
        self._thresholds: dict[str, float | None] = dict(self.default_thresholds()[0])
        # Thresholds set by the user (or restored from a previous run)
        self._user_thresholds: set[str] = set()
        # The level at or below which the water is low, and whether the user set it
        self._low_water: float | None = self.default_low_water()
        self._low_water_set = False
        # Lowest flood stage that turns Flood Alert on
        self.alert_stage: str = entry.options.get(CONF_ALERT_STAGE, DEFAULT_ALERT_STAGE)
        # Extra per-sensor metadata (e.g. last_reported, week_min/max, trend)
        self.sensor_attrs: dict[str, dict[str, Any]] = {}
        # Last good reading per sensor, kept across updates so a short outage doesn't
        # blank the sensors
        self._readings: dict[str, Reading] = {}
        # A station counts as stale (likely offline) after this long without a reading.
        # Readings are kept through any outage; stale ones are flagged, not hidden.
        self.stale_after = timedelta(
            hours=entry.options.get(CONF_STALE_HOURS, self.default_stale_hours)
        )
        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=f"{DOMAIN}_{self.device_key}",
            update_interval=timedelta(
                minutes=entry.options.get(CONF_SCAN_INTERVAL, self.default_scan_interval)
            ),
        )

    def _async_store(self, **changes: Any) -> None:
        """Keep what was looked up about the station, in its subentry or its own entry."""
        if self.subentry is None:
            self.hass.config_entries.async_update_entry(
                self.config_entry, data={**self.config_entry.data, **changes}
            )
            return
        # The subentry object is replaced on every update, so read the current one
        subentry = self.config_entry.subentries[self.subentry.subentry_id]
        self.hass.config_entries.async_update_subentry(
            self.config_entry, subentry, data={**subentry.data, **changes}
        )

    @property
    def device_key(self) -> str:
        """The station's key in unique ids and device identifiers.

        OPW stations use their 5-digit number, which has never changed. Every other
        source prefixes its own station reference, so the keys can't collide.
        """
        return self.station

    @property
    def device_model(self) -> str:
        """The device's model, shown in the device registry."""
        return f"Gauge Station {self.station}"

    @property
    def configuration_url(self) -> str | None:
        """A page about the station on its publisher's site."""
        return STATION_PAGE_URL.format(station_padded=self.station.zfill(10))

    async def async_prepare(self) -> None:
        """Load what the first update needs. A source overrides this if it has something."""

    async def async_load_background(self) -> None:
        """Look up slow, optional details after setup. A source overrides this when it has any."""

    def extra_sensors(self) -> list[SensorEntity]:
        """Sensors only this source has, added to the ones every source shares."""
        return []

    def default_thresholds(self) -> tuple[dict[str, float | None], str]:
        """The thresholds used until the user sets their own, and where they come from.

        The base class has no data to suggest from, so it returns the fixed fallback.
        """
        return {
            key: threshold_defaults["default"]
            for key, threshold_defaults in THRESHOLD_ENTITIES.items()
        }, "fallback"

    def default_low_water(self) -> float | None:
        """The low-water level the source publishes for the station, or None.

        Most sources publish none, and then Low Water stays unknown until the user sets one.
        """
        return None

    def _apply_default_thresholds(self) -> None:
        """Move every threshold the user hasn't set to the current defaults."""
        if not self._low_water_set:
            self._low_water = self.default_low_water()
        defaults, _ = self.default_thresholds()
        for key, value in defaults.items():
            if key not in self._user_thresholds:
                self._thresholds[key] = value

    def get_threshold(self, key: str) -> float | None:
        """Return the current flood threshold (set by number entity)."""
        return self._thresholds.get(key)

    def set_threshold(self, key: str, value: float | None) -> None:
        """Store a flood threshold from the number entity and refresh the flood entities.

        The stage is worked out from the reading already held, so this makes no request.
        """
        self._thresholds[key] = value
        self._user_thresholds.add(key)
        self.async_update_listeners()

    def get_low_water(self) -> float | None:
        """Return the level at or below which the water counts as low."""
        return self._low_water

    def set_low_water(self, value: float | None) -> None:
        """Store the low-water level from its number entity and refresh the entities."""
        self._low_water = value
        self._low_water_set = True
        self.async_update_listeners()

    def is_low_water(self) -> bool | None:
        """True at or below the low-water level; None without a level or a low-water level."""
        level = (self.data or {}).get(WATER_LEVEL)
        if not self.supports_alerts or level is None or self._low_water is None:
            return None
        return bool(level <= self._low_water)

    @property
    def last_reading_time(self) -> datetime | None:
        """Time of the newest reading from any of the station's live sensors."""
        times = [r.time for k, r in self._readings.items() if k in self.reading_keys]
        return max(times, default=None)

    def is_stale(self) -> bool:
        """True when no live sensor has a reading newer than stale_after."""
        last = self.last_reading_time
        return last is None or dt_util.utcnow() - last > self.stale_after

    def is_alert(self) -> bool | None:
        """True when the flood stage is at or above the alert stage option; None if unknown."""
        if not self.supports_alerts or (stage := self.flood_stage()) is None:
            return None
        return FLOOD_STAGES.index(stage) >= FLOOD_STAGES.index(self.alert_stage)

    def flood_stage(self) -> str | None:
        """Return the flood stage for the latest water level, or None when it is unknown."""
        level = (self.data or {}).get(WATER_LEVEL)
        if (
            not self.supports_alerts
            or level is None
            or all(value is None for value in self._thresholds.values())
        ):
            return None
        stage = "normal"
        # The set thresholds are sorted, so Watch above Serious still gives sensible
        # stages: the lowest value is the Watch level, and so on up
        keys = [k for k in THRESHOLD_ENTITIES if self._thresholds.get(k) is not None]
        values = sorted(v for v in self._thresholds.values() if v is not None)
        for key, threshold in zip(keys, values, strict=True):
            if level >= threshold:
                stage = key
        return stage

    def _keep_reading(self, key: str, reading: Reading | None) -> float | None:
        """Record a sensor's reading and return its value.

        Keeps the last good reading through outages (its timestamp shows its age),
        and never lets an older reading replace a newer one.
        """
        if (previous := self._readings.get(key)) and (
            reading is None or previous.time > reading.time
        ):
            reading = previous
        if reading is None:
            return None
        self._readings[key] = reading
        attrs = self.sensor_attrs.setdefault(key, {})
        attrs["last_reported"] = reading.time.isoformat()
        # True once this reading is older than stale_after, so automations can tell
        # a kept last value from a current one
        attrs["stale"] = dt_util.utcnow() - reading.time > self.stale_after
        return reading.value
