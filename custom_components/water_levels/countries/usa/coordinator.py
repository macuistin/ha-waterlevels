"""USA: stations read from USGS, with flood stages from NOAA's National Water Prediction Service."""

from __future__ import annotations

from datetime import timedelta
import logging
from typing import Any

from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.util import dt as dt_util

from ...api import Reading, WaterlevelError
from ...const import (
    CONF_AVAILABLE_SENSORS,
    CONF_LATITUDE,
    CONF_LONGITUDE,
    CONF_STATION,
    CONF_STATION_INFO,
    CONF_STATION_NAME,
    SOURCE_US,
    THRESHOLD_ENTITIES,
    TREND_RATE,
    WATER_LEVEL,
)
from ...coordinator import TREND_WINDOW, trend_rate
from ...country import CountryProvider, CountryStationCoordinator, Found, SharedFetch
from .api import EXTRA_KEYS, FLOOD_STAGES, FLOW, LEVEL, UsgsApi

_LOGGER = logging.getLogger(__name__)
# Readings are fetched from this far back for the trend, which needs TREND_WINDOW of them
_FETCH_WINDOW = TREND_WINDOW + timedelta(hours=1)
type Recent = dict[str, dict[str, list[Reading]]]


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


class UsaCoordinator(CountryStationCoordinator):
    """Coordinator for one US station's Water Level, Discharge and water quality readings."""

    source = SOURCE_US
    manufacturer = "USGS"
    # Gage heights are on each site's own datum
    threshold_limits = (-50.0, 1000.0)
    provider: UsaProvider

    async def async_prepare(self) -> None:
        self.provider.sites.add(self.station)
        self.provider.extras |= {
            code for key, code in EXTRA_KEYS.items() if key in self.available_sensors
        }

    def default_thresholds(self) -> tuple[dict[str, float | None], str]:
        """NOAA's flood stages for the gauge, where it has them; unset otherwise."""
        levels = (self.station_info or {}).get("levels", {})
        if (stages := flood_stage_thresholds(levels)) is not None:
            return dict(stages), "flood_stages"
        return super().default_thresholds()

    async def _async_update_data(self) -> dict[str, Any]:
        self.sensor_attrs = {}
        mine = (await self.provider.recent.get()).get(self.station, {})
        levels = mine.get(LEVEL, [])
        data: dict[str, Any] = {}
        if WATER_LEVEL in self.available_sensors:
            data[WATER_LEVEL] = self._keep_reading(WATER_LEVEL, levels[-1] if levels else None)
        if "discharge" in self.available_sensors:
            flows = mine.get(FLOW, [])
            data["discharge"] = self._keep_reading("discharge", flows[-1] if flows else None)
        for key, code in EXTRA_KEYS.items():
            if key in self.available_sensors:
                readings = mine.get(code, [])
                data[key] = self._keep_reading(key, readings[-1] if readings else None)
        if self.last_reading_time is None:
            raise self.no_reading()
        if current := self._readings.get(WATER_LEVEL):
            if not levels or current.time > levels[-1].time:
                levels = [*levels, current]
            data[TREND_RATE] = trend_rate(levels)
        return data


class UsaProvider(CountryProvider):
    """The USA, from USGS. One request serves every station."""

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
    # The contiguous states, then Alaska, Hawaii and Puerto Rico with the Virgin Islands
    home_areas = (
        (24.4, -125.0, 49.4, -66.9),
        (51.0, -180.0, 71.5, -129.9),
        (18.9, -160.3, 22.3, -154.8),
        (17.6, -67.3, 18.6, -64.5),
    )
    # A wide search of USGS returns thousands of sites, each needing its name looked up
    nearest_reach = 100_000

    def __init__(self, hass: HomeAssistant) -> None:
        super().__init__(hass)
        self.api = UsgsApi(async_get_clientsession(hass))
        # Every station of the entry, so one request reads them all
        self.sites: set[str] = set()
        # The codes of the other parameters (see EXTRA_PARAMETERS) any station has
        self.extras: set[str] = set()
        self.recent: SharedFetch[Recent] = SharedFetch(self._fetch_recent, {})

    async def _fetch_recent(self) -> Recent:
        return await self.api.recent(
            sorted(self.sites), dt_util.utcnow() - _FETCH_WINDOW, frozenset(self.extras)
        )

    async def async_search(self, latitude: float, longitude: float, radius: float) -> list[Found]:
        stations = await self.api.stations_near(latitude, longitude, radius / 1000)
        return [
            Found(
                SOURCE_US,
                s["station"],
                s["name"],
                s["latitude"],
                s["longitude"],
                data=s,
            )
            for s in stations
        ]

    async def async_subentry_data(self, found: Found) -> dict[str, Any]:
        available = await self.api.sensors(found.ref, dt_util.utcnow())
        details: dict[str, Any] = {"state": found.data.get("state", "")}
        levels: dict[str, float] = {}
        if WATER_LEVEL in available and found.latitude is not None and found.longitude is not None:
            try:
                stages = await self.api.flood_stages(found.ref, found.latitude, found.longitude)
            except WaterlevelError as err:
                # The flood stages are optional, so the station is still added without them
                _LOGGER.debug("No NOAA flood stages for site %s: %s", found.ref, err)
            else:
                levels = stages.get("levels", {})
                if "lid" in stages:
                    details["noaa_gauge"] = stages["lid"]
        return {
            CONF_STATION: found.ref,
            CONF_STATION_NAME: found.name,
            CONF_AVAILABLE_SENSORS: available,
            CONF_LATITUDE: found.latitude,
            CONF_LONGITUDE: found.longitude,
            CONF_STATION_INFO: {
                "details": {k: v for k, v in details.items() if v},
                "levels": levels,
            },
        }
