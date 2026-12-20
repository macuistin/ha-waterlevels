"""Data coordinator for Environment and Climate Change Canada stations."""

from __future__ import annotations

from datetime import timedelta
import logging
import math
from typing import Any

from homeassistant.config_entries import ConfigEntry, ConfigSubentry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.update_coordinator import UpdateFailed
from homeassistant.util import dt as dt_util

from ...api import WaterlevelError
from ...const import (
    CONF_AVAILABLE_SENSORS,
    CONF_LATITUDE,
    CONF_LONGITUDE,
    CONF_SOURCE,
    CONF_STATION,
    CONF_STATION_INFO,
    CONF_STATION_NAME,
    CONF_SUGGESTED_THRESHOLDS,
    DOMAIN,
    ECCC_STATION_PAGE_URL,
    SOURCE_ECCC,
    THRESHOLD_ENTITIES,
    TREND_RATE,
    WATER_LEVEL,
)
from ...coordinator import TREND_WINDOW, StationCoordinator, trend_rate
from ...country import CountryProvider, Found
from ...thresholds import suggest_thresholds
from .api import EcccApi

_LOGGER = logging.getLogger(__name__)
# Each update reads this much history: enough for the trend, and the latest reading
RECENT_PERIOD = TREND_WINDOW + timedelta(minutes=30)
# A Canadian station must have reported a level this recently to be added
ECCC_PROBE_PERIOD = timedelta(hours=6)


class EcccCoordinator(StationCoordinator):
    """Coordinator that fetches the Water Level and Discharge of one Canadian station."""

    manufacturer = "Environment and Climate Change Canada"
    # Levels are on the station's own datum, which can be well above sea level
    threshold_limits = (-50.0, 5000.0)

    def __init__(
        self,
        hass: HomeAssistant,
        entry: ConfigEntry[Any],
        subentry: ConfigSubentry | None = None,
    ) -> None:
        super().__init__(hass, entry, subentry)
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
        self._async_store(**{CONF_SUGGESTED_THRESHOLDS: self.suggested})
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


def _found(station: dict[str, Any]) -> Found:
    return Found(
        SOURCE_ECCC,
        station["station"],
        station["name"],
        station["latitude"],
        station["longitude"],
        station["river"],
        station,
    )


def canada_station_data(station: dict[str, Any], readings: dict[str, Any]) -> dict[str, Any]:
    """The subentry data for an ECCC station, with Discharge when it reports a flow."""
    return {
        CONF_SOURCE: SOURCE_ECCC,
        CONF_STATION: station["station"],
        CONF_STATION_NAME: station["name"],
        CONF_AVAILABLE_SENSORS: [WATER_LEVEL] + (["discharge"] if readings["discharge"] else []),
        CONF_LATITUDE: station["latitude"],
        CONF_LONGITUDE: station["longitude"],
        CONF_STATION_INFO: {"details": {"province": station["river"]} if station["river"] else {}},
    }


class CanadaProvider(CountryProvider):
    """Canada, from Environment and Climate Change Canada's real-time hydrometric data."""

    source = SOURCE_ECCC
    country_name = "Canada"
    country_code = "CA"
    publisher = "Environment and Climate Change Canada"
    attribution = "Data Source: Environment and Climate Change Canada."
    licence = "ECCC Data Services End-use Licence"
    bounds = (41.6, -141.1, 83.2, -52.5)
    # The middle of Canada's box is in the far north, where gauges are sparse
    search_start = (49.9, -97.1)
    coordinator_class = EcccCoordinator

    def __init__(self, hass: HomeAssistant) -> None:
        super().__init__(hass)
        self.api = EcccApi(async_get_clientsession(hass))

    async def async_search(self, latitude: float, longitude: float, radius: float) -> list[Found]:
        # A degree of latitude is about 111 km; a degree of longitude shrinks with latitude
        d_lat = radius / 1000 / 111
        d_lon = d_lat / max(math.cos(math.radians(latitude)), 0.01)
        stations = await self.api.stations_in(
            longitude - d_lon, latitude - d_lat, longitude + d_lon, latitude + d_lat
        )
        return [_found(item) for item in stations]

    async def async_subentry_data(self, found: Found) -> dict[str, Any]:
        readings = await self.api.probe(found.ref, dt_util.utcnow() - ECCC_PROBE_PERIOD)
        return canada_station_data(found.data, readings)
