"""What every station's coordinator shares, whoever reads its publisher."""

from __future__ import annotations

from collections.abc import Mapping
from datetime import datetime, timedelta
import logging
from typing import TYPE_CHECKING, Any, ClassVar

from homeassistant.components.sensor import SensorEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.util import dt as dt_util

from .api import Reading, StationNotFound
from .away_from_water import device_model, measured_away_from_water
from .const import (
    CONF_ALERT_STAGE,
    CONF_AVAILABLE_SENSORS,
    CONF_ENTRY_KIND,
    CONF_FLOW_PERCENTILES,
    CONF_KEPT_OPTIONS,
    CONF_LATITUDE,
    CONF_LONGITUDE,
    CONF_PAST_FLOODS,
    CONF_SCAN_INTERVAL,
    CONF_STALE_HOURS,
    CONF_STATION,
    CONF_STATION_INFO,
    CONF_STATION_NAME,
    CONF_SUGGESTED_THRESHOLDS,
    CONF_WANTS_PAST_MONTH,
    DEFAULT_ALERT_STAGE,
    DEFAULT_SCAN_INTERVAL,
    DEFAULT_STALE_HOURS,
    DOMAIN,
    ENTRY_KIND_SHARED,
    FLOOD_STAGES,
    MIN_SCAN_INTERVAL,
    SENSOR_TYPES,
    THRESHOLD_ENTITIES,
    WATER_LEVEL,
)
from .kept_readings import async_get_kept_readings
from .past_floods import PastFloods
from .service_sensors import SERVICE_SENSORS
from .stations import Station, async_store_in_station, station_of

if TYPE_CHECKING:
    from .country import CountryProvider

_LOGGER = logging.getLogger(__name__)
# Trend threshold: ±this many metres vs a reading TREND_LOOKBACK earlier = rising/falling
TREND_THRESHOLD = 0.02
TREND_LOOKBACK = timedelta(hours=2)
# The reference reading may be this far from TREND_LOOKBACK before there is no trend
TREND_LOOKBACK_TOLERANCE = timedelta(minutes=45)
# The trend rate is fitted over this much recent history...
TREND_WINDOW = timedelta(hours=3)
# ...and needs readings spanning at least this long
TREND_MIN_SPAN = timedelta(minutes=45)


# Sensors of the gauge itself, which say nothing about whether the river is being measured
OF_THE_GAUGE = frozenset({"0003", "0013", "0014", "gauge_temperature"})


def _keys_that_show_life(usual: tuple[str, ...], available: list[str]) -> tuple[str, ...]:
    """The sensors that say whether a station reports: a country's usual ones, if it has any.

    Some have only a flow, and others only waves, wind or the quality of the water.
    """
    for keys in (usual, ("discharge",)):
        if any(key in available and key not in OF_THE_GAUGE for key in keys):
            return keys
    return tuple(key for key in available if key not in OF_THE_GAUGE)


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


def trend_word(current: Reading | None, levels: list[Reading]) -> str | None:
    """Rising, falling or steady: the current level against one about TREND_LOOKBACK earlier."""
    if current is None or not levels:
        return None
    target = current.time - TREND_LOOKBACK
    earlier = min(levels, key=lambda r: abs(r.time - target))
    if abs(earlier.time - target) > TREND_LOOKBACK_TOLERANCE:
        return None
    change = current.value - earlier.value
    if abs(change) <= TREND_THRESHOLD:
        return "steady"
    return "rising" if change > 0 else "falling"


class StationCoordinator(DataUpdateCoordinator[dict[str, Any]]):
    """What every source's coordinator shares: one station's readings and flood stage.

    A country subclasses this and says how its station appears as a device. `ServiceStation`
    reads it from the service, or the country reads its own API in _async_update_data. The
    platforms only use what is defined here, so they work for every country.
    """

    # The country's key, the prefix of its stations' device keys
    source: ClassVar[str]
    # The entry that holds the station
    config_entry: ConfigEntry[Any]
    # How the station appears in Home Assistant's device registry
    manufacturer: str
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
    # stations that have no level, only a flow, names both. A station that has none of them goes
    # by whatever it measures
    reading_keys: tuple[str, ...] = SENSOR_TYPES
    # Whether the integration raises flood alerts for the source: Flood Alert, Flood Stage,
    # the threshold numbers and the alert stage option. A source whose terms bar using its
    # data for warnings sets this False and leaves alerting to the user's own automations
    supports_alerts: bool = True

    def __init__(
        self,
        hass: HomeAssistant,
        entry: ConfigEntry[Any],
        saved: Station,
        provider: CountryProvider,
    ) -> None:
        self.provider = provider
        # The station's own data is saved with it, and the options (intervals, alert stage)
        # are the entry's
        self.station_id = saved.station_id
        data = saved.data
        self.entry_data: Mapping[str, Any] = data
        self.station: str = data[CONF_STATION]
        self.station_name: str = data[CONF_STATION_NAME]
        self.available_sensors: list[str] = data.get(CONF_AVAILABLE_SENSORS, [])
        self.reading_keys = _keys_that_show_life(self.reading_keys, self.available_sensors)
        self.latitude: float | None = data.get(CONF_LATITUDE)
        self.longitude: float | None = data.get(CONF_LONGITUDE)
        # Thresholds suggested from the station's history: None until looked up,
        # {} when the station has no usable history
        self.suggested: dict[str, float] | None = data.get(CONF_SUGGESTED_THRESHOLDS)
        # What the source publishes about the station, None until looked up: its
        # details, and reference levels in the same units as the Water Level sensor
        self.station_info: dict[str, Any] | None = data.get(CONF_STATION_INFO)
        # The day of the last reading of a gauge silent since before it was added, if known
        self.quiet_since: str | None = None
        self.past_floods = PastFloods.from_document(
            data.get(CONF_PAST_FLOODS) or {"floods": [], "impacts": []}
        )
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
        options = self._station_options(entry, data)
        self.alert_stage: str = options.get(CONF_ALERT_STAGE, DEFAULT_ALERT_STAGE)
        # Extra per-sensor metadata (e.g. last_reported, week_min/max, trend)
        self.sensor_attrs: dict[str, dict[str, Any]] = {}
        # Last good reading per sensor, kept across updates and restarts so an outage doesn't
        # blank the sensors
        self._kept_readings = async_get_kept_readings(hass)
        self._readings = self._kept_readings.of(self.device_key)
        # A station counts as stale (likely offline) after this long without a reading.
        # Readings are kept through any outage; stale ones are flagged, not hidden.
        self.stale_after = timedelta(hours=options.get(CONF_STALE_HOURS, self.default_stale_hours))
        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=f"{DOMAIN}_{self.device_key}",
            update_interval=timedelta(
                minutes=options.get(CONF_SCAN_INTERVAL, self.default_scan_interval)
            ),
        )

    def _station_options(self, entry: ConfigEntry[Any], data: Mapping[str, Any]) -> dict[str, Any]:
        """The entry's options as they apply to this station.

        One entry holds the stations of every country, and some publishers are slow: a station
        is never read more often, or called stale sooner, than its publisher makes sense of. What
        a station kept from its country's own options wins, until the options are saved again.
        """
        options = dict(entry.options)
        if entry.data.get(CONF_ENTRY_KIND) == ENTRY_KIND_SHARED:
            if CONF_SCAN_INTERVAL in options:
                options[CONF_SCAN_INTERVAL] = max(
                    options[CONF_SCAN_INTERVAL], self.default_scan_interval
                )
            if CONF_STALE_HOURS in options and self.default_stale_hours > DEFAULT_STALE_HOURS:
                options[CONF_STALE_HOURS] = max(options[CONF_STALE_HOURS], self.default_stale_hours)
        return {**options, **data.get(CONF_KEPT_OPTIONS, {})}

    def _async_store(self, **changes: Any) -> None:
        """Keep what was looked up about the station, with what it has saved."""
        # What is saved changes with every update, so read it as it is now
        saved = station_of(self.config_entry, self.station_id)
        if saved is not None:
            async_store_in_station(
                self.hass, self.config_entry, self.station_id, {**saved.data, **changes}
            )

    @classmethod
    def device_key_of(cls, ref: str) -> str:
        """The key of the station with a number, in unique ids and device identifiers.

        The country's prefix keeps keys from colliding with any other country's.
        """
        return f"{cls.source}_{ref}"

    @property
    def device_key(self) -> str:
        """The station's key in unique ids and device identifiers."""
        return self.device_key_of(self.station)

    @property
    def device_model(self) -> str:
        """The device's model, shown in the device registry."""
        return device_model(self._names_of_measurements())

    def is_there_for(self, key: str) -> bool:
        """Whether a sensor is what the station is there for, and so is on by default.

        At a gauge in the water that is one sensor. A weather station is there for the weather.
        """
        if key == self.main_sensor:
            return True
        if measured_away_from_water(self._names_of_measurements()) is None:
            return False
        return key not in OF_THE_GAUGE

    def _names_of_measurements(self) -> list[str]:
        """What the station measures, by the service's names."""
        return [SERVICE_SENSORS.get(key, key) for key in self.available_sensors]

    @property
    def configuration_url(self) -> str | None:
        """A page about the station on its publisher's site."""
        return None

    async def async_prepare(self) -> None:
        """Load what the first update needs. A source overrides this if it has something."""

    async def async_load_background(self) -> None:
        """Look up slow, optional details after setup. A source overrides this when it has any."""

    async def async_past_month(self, key: str) -> list[Reading]:
        """The last 30 days of a sensor. Raises StationNotFound where the publisher has none."""
        raise StationNotFound(f"Only the newest readings of {self.station} are published")

    @callback
    def async_note_past_month(self) -> None:
        """The days before the station was added are written, or there are none."""
        self._async_store(**{CONF_WANTS_PAST_MONTH: False})

    def extra_sensors(self) -> list[SensorEntity]:
        """Sensors only this source has, added to the ones every source shares."""
        return []

    def default_thresholds(self) -> tuple[dict[str, float | None], str]:
        """The thresholds used until the user sets their own, and where they come from.

        No fixed fallback: every gauge measures from its own datum. The flood entities stay
        unknown until the user sets thresholds, unless the country publishes the station's own
        and says so by overriding this.
        """
        return {key: None for key in THRESHOLD_ENTITIES}, "fallback"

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
    def main_sensor(self) -> str | None:
        """What the station is there for: its level, or else the first thing it measures."""
        return next((key for key in self.reading_keys if key in self.available_sensors), None)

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

    def no_reading(self) -> UpdateFailed:
        """The error for a station nothing has ever been read from.

        Entities go unavailable and setup retries. Once there is a reading it is kept
        through any outage, and Data Stale reports its age.
        """
        return UpdateFailed(
            translation_domain=DOMAIN,
            translation_key="update_failed",
            translation_placeholders={"station": self.station, "error": "no reading available"},
        )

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
        if reading != previous:
            self._readings[key] = reading
            self._kept_readings.async_save()
        attrs = self.sensor_attrs.setdefault(key, {})
        attrs["last_reported"] = reading.time.isoformat()
        # True once this reading is older than stale_after, so automations can tell
        # a kept last value from a current one
        attrs["stale"] = dt_util.utcnow() - reading.time > self.stale_after
        return reading.value
