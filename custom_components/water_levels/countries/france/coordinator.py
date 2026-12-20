"""France: stations read from Hub'Eau, the Eaufrance API for the Vigicrues network."""

from __future__ import annotations

from datetime import timedelta
from typing import Any

from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.util import dt as dt_util

from ...api import Reading
from ...const import (
    CONF_AVAILABLE_SENSORS,
    CONF_LATITUDE,
    CONF_LONGITUDE,
    CONF_STATION,
    CONF_STATION_INFO,
    CONF_STATION_NAME,
    SOURCE_FR,
    TREND_RATE,
    WATER_LEVEL,
)
from ...coordinator import TREND_WINDOW, trend_rate
from ...country import CountryProvider, CountryStationCoordinator, Found, SharedFetch
from .api import FLOW, LEVEL, HubeauApi

# Readings are fetched from this far back for the trend, which needs TREND_WINDOW of them
_FETCH_WINDOW = TREND_WINDOW + timedelta(hours=1)
type Recent = dict[str, dict[str, list[Reading]]]


class FranceCoordinator(CountryStationCoordinator):
    """Coordinator for one French station's Water Level and Discharge."""

    source = SOURCE_FR
    manufacturer = "Hub'Eau (Eaufrance)"
    # Levels are on each station's own zero, which can be large
    threshold_limits = (-50.0, 1000.0)
    provider: FranceProvider

    async def async_prepare(self) -> None:
        self.provider.codes.add(self.station)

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
        if self.last_reading_time is None:
            raise self.no_reading()
        if current := self._readings.get(WATER_LEVEL):
            if not levels or current.time > levels[-1].time:
                levels = [*levels, current]
            data[TREND_RATE] = trend_rate(levels)
        return data


class FranceProvider(CountryProvider):
    """France, from Hub'Eau. One request serves every station."""

    source = SOURCE_FR
    country_name = "France"
    country_code = "FR"
    publisher = "Hub'Eau (Eaufrance)"
    attribution = (
        "Source: Hub'Eau, Eaufrance and the Service central d'hydrométéorologie Vigicrues."
    )
    licence = "Licence Ouverte 2.0"
    coordinator_class = FranceCoordinator
    # Mainland France and Corsica, then the overseas departments
    home_areas = (
        (41.3, -5.3, 51.1, 9.7),
        (14.3, -61.9, 16.6, -60.7),
        (2.0, -54.7, 5.9, -51.5),
        (-21.5, 55.1, -20.8, 55.9),
        (-13.1, 44.9, -12.5, 45.4),
    )

    def __init__(self, hass: HomeAssistant) -> None:
        super().__init__(hass)
        self.api = HubeauApi(async_get_clientsession(hass))
        # Every station of the entry, so one request reads them all
        self.codes: set[str] = set()
        self.recent: SharedFetch[Recent] = SharedFetch(self._fetch_recent, {})

    async def _fetch_recent(self) -> Recent:
        return await self.api.recent(sorted(self.codes), dt_util.utcnow() - _FETCH_WINDOW)

    async def async_search(self, latitude: float, longitude: float, radius: float) -> list[Found]:
        stations = await self.api.stations_near(latitude, longitude, radius / 1000)
        return [
            Found(
                SOURCE_FR,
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
        details = {k: v for k in ("river", "town") if (v := found.data.get(k))}
        return {
            CONF_STATION: found.ref,
            CONF_STATION_NAME: found.name,
            CONF_AVAILABLE_SENSORS: available,
            CONF_LATITUDE: found.latitude,
            CONF_LONGITUDE: found.longitude,
            CONF_STATION_INFO: {"details": details},
        }
