"""Czechia: stations read from the Czech Hydrometeorological Institute's open data."""

from __future__ import annotations

import logging
from typing import Any

from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.util import dt as dt_util

from ...api import WaterlevelError
from ...const import (
    CONF_AVAILABLE_SENSORS,
    CONF_LATITUDE,
    CONF_LONGITUDE,
    CONF_OBJECT_ID,
    CONF_STATION,
    CONF_STATION_INFO,
    CONF_STATION_NAME,
    SOURCE_CZ,
    TREND_RATE,
    WATER_LEVEL,
)
from ...coordinator import trend_rate
from ...country import CountryProvider, CountryStationCoordinator, Found
from .api import FLOW, LEVEL, OBJECT_PREFIX, WATER_TEMPERATURE, ChmiApi

_LOGGER = logging.getLogger(__name__)
# The files change every 10 minutes at most and CHMI asks for no excessive downloading,
# so a station is read every 30 minutes
CHMI_SCAN_INTERVAL = 30


class CzechiaCoordinator(CountryStationCoordinator):
    """Coordinator for one Czech station's Water Level, Discharge and Water Temperature."""

    source = SOURCE_CZ
    manufacturer = "ČHMÚ"
    # ČHMÚ's terms bar using its data to issue warnings: the integration raises no flood
    # alert, stage or threshold for Czechia. The flood degrees stay on Station Information
    # for the user's own automations
    supports_alerts = False
    default_scan_interval = CHMI_SCAN_INTERVAL
    min_scan_interval = CHMI_SCAN_INTERVAL
    provider: CzechiaProvider

    def default_thresholds(self) -> tuple[dict[str, float | None], str]:
        """No thresholds: the flood degrees are published as they are, not turned into stages."""
        return super().default_thresholds()[0], "flood_degrees"

    async def _async_update_data(self) -> dict[str, Any]:
        self.sensor_attrs = {}
        try:
            mine = await self.provider.api.readings(self.entry_data[CONF_OBJECT_ID])
        except WaterlevelError as err:
            _LOGGER.debug("Failed to fetch station %s: %s", self.station, err)
            mine = {}
        levels = mine.get(LEVEL, [])
        data: dict[str, Any] = {}
        if WATER_LEVEL in self.available_sensors:
            data[WATER_LEVEL] = self._keep_reading(WATER_LEVEL, levels[-1] if levels else None)
        if "discharge" in self.available_sensors:
            flows = mine.get(FLOW, [])
            data["discharge"] = self._keep_reading("discharge", flows[-1] if flows else None)
        if "water_temperature" in self.available_sensors:
            temps = mine.get(WATER_TEMPERATURE, [])
            data["water_temperature"] = self._keep_reading(
                "water_temperature", temps[-1] if temps else None
            )
        if self.last_reading_time is None:
            raise self.no_reading()
        if levels:
            data[TREND_RATE] = trend_rate(levels)
        return data


class CzechiaProvider(CountryProvider):
    bounds = (48.4, 12.0, 51.2, 19.0)
    """Czechia, from CHMI's open data. A station is one file."""

    source = SOURCE_CZ
    country_name = "Czechia"
    country_code = "CZ"
    publisher = "ČHMÚ"
    attribution = (
        "Source: Czech Hydrometeorological Institute (ČHMÚ). "
        "The data may not be used to issue flood warnings."
    )
    licence = "CC BY 4.0 and ČHMÚ's terms of use"
    coordinator_class = CzechiaCoordinator

    def __init__(self, hass: HomeAssistant) -> None:
        super().__init__(hass)
        self.api = ChmiApi(async_get_clientsession(hass))

    async def async_search(self, latitude: float, longitude: float, radius: float) -> list[Found]:
        return [
            Found(
                SOURCE_CZ,
                s["station"],
                s["name"],
                s["latitude"],
                s["longitude"],
                s["river"],
                data=s,
            )
            for s in await self.api.stations()
        ]

    async def async_subentry_data(self, found: Found) -> dict[str, Any]:
        object_id = found.data.get("object_id") or f"{OBJECT_PREFIX}{found.ref}"
        available = await self.api.sensors(object_id, dt_util.utcnow())
        return {
            CONF_STATION: found.ref,
            CONF_STATION_NAME: found.name,
            CONF_OBJECT_ID: object_id,
            CONF_AVAILABLE_SENSORS: available,
            CONF_LATITUDE: found.latitude,
            CONF_LONGITUDE: found.longitude,
            CONF_STATION_INFO: {
                "details": {"river": found.river} if found.river else {},
                "levels": found.data.get("levels", {}),
            },
        }
