"""Flanders: stations read from Waterinfo's KiWIS download service."""

from __future__ import annotations

from datetime import datetime
import logging
from typing import Any, Protocol

from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.util import dt as dt_util

from ..api import Reading, WaterlevelError
from ..const import (
    CONF_AVAILABLE_SENSORS,
    CONF_LATITUDE,
    CONF_LONGITUDE,
    CONF_SERIES,
    CONF_STATION,
    CONF_STATION_INFO,
    CONF_STATION_NAME,
    SOURCE_FL,
    TREND_RATE,
    WATER_LEVEL,
    WATERINFO_WEB_URL,
)
from ..coordinator import StationCoordinator, trend_rate
from ..country import CountryProvider, Found
from .flanders_api import WaterinfoApi

_LOGGER = logging.getLogger(__name__)
WATERINFO_ATTRIBUTION = "Source: Waterinfo.be, Vlaamse overheid."


def alarm_thresholds(levels: dict[str, float]) -> dict[str, float | None] | None:
    """Watch, alert and serious from a station's published levels, None without any.

    Watch is the pre-vigilance level (the vigilance level where it has no pre-vigilance
    one), Alert the pre-alarm level and Serious the alarm level. Most stations publish only
    some of them, and the flood stage works with the ones there are.
    """
    thresholds: dict[str, float | None] = {
        "watch": levels.get("prewaak", levels.get("waak")),
        "alert": levels.get("prealarm"),
        "serious": levels.get("alarm"),
    }
    return thresholds if any(value is not None for value in thresholds.values()) else None


class KiwisApi(Protocol):
    """What a KiWIS-based country's client gives its stations (Flanders and Wallonia)."""

    async def stations(self, now: datetime) -> list[dict[str, Any]]: ...

    async def readings(self, series: dict[str, int]) -> dict[str, list[Reading]]: ...

    async def sensors(self, series: dict[str, int]) -> dict[str, int]: ...

    async def thresholds(self, station: str, now: datetime) -> dict[str, float]: ...


class KiwisCoordinator(StationCoordinator):
    """A station read from a KiWIS service: one request for its recent series."""

    provider: KiwisProvider

    @staticmethod
    def thresholds_from(levels: dict[str, float]) -> dict[str, float | None] | None:
        """Watch, alert and serious from the station's published levels, None without any."""
        raise NotImplementedError

    def default_thresholds(self) -> tuple[dict[str, float | None], str]:
        """The levels the station's operator publishes; unset where it publishes none."""
        levels = (self.station_info or {}).get("levels", {})
        if (thresholds := self.thresholds_from(levels)) is not None:
            return thresholds, "alarm_levels"
        return super().default_thresholds()

    async def _async_update_data(self) -> dict[str, Any]:
        series = {
            key: ts_id
            for key, ts_id in self.entry_data.get(CONF_SERIES, {}).items()
            if key in self.available_sensors
        }
        try:
            recent = await self.provider.api.readings(series)
        except WaterlevelError as err:
            _LOGGER.debug("Failed to fetch station %s: %s", self.station, err)
            recent = {}
        # Not before the fetch, as the entities may write their states while it waits
        self.sensor_attrs = {}
        data: dict[str, Any] = {}
        for key in series:
            readings: list[Reading] = recent.get(key, [])
            data[key] = self._keep_reading(key, readings[-1] if readings else None)
        if self.last_reading_time is None:
            raise self.no_reading()
        data[TREND_RATE] = trend_rate(recent.get(WATER_LEVEL, []))
        return data


class KiwisProvider(CountryProvider):
    """A country whose stations are time series in a KiWIS service."""

    api: KiwisApi

    async def async_search(self, latitude: float, longitude: float, radius: float) -> list[Found]:
        return [
            Found(
                self.source,
                s["station"],
                s["name"],
                s["latitude"],
                s["longitude"],
                s["river"],
                data=s,
            )
            for s in await self.api.stations(dt_util.utcnow())
        ]

    async def async_station_data(self, found: Found) -> dict[str, Any]:
        series = await self.api.sensors(found.data["series"])
        info: dict[str, Any] = {"details": {"water_body": found.river} if found.river else {}}
        try:
            if levels := await self.api.thresholds(found.ref, dt_util.utcnow()):
                info["levels"] = levels
        except WaterlevelError as err:
            # The thresholds are a bonus, so a station is still added without them
            _LOGGER.debug("No thresholds for station %s: %s", found.ref, err)
        return {
            CONF_STATION: found.ref,
            CONF_STATION_NAME: found.name,
            CONF_AVAILABLE_SENSORS: list(series),
            CONF_SERIES: series,
            CONF_LATITUDE: found.latitude,
            CONF_LONGITUDE: found.longitude,
            CONF_STATION_INFO: info,
        }


class FlandersCoordinator(KiwisCoordinator):
    """Coordinator for one Flemish station's water level, discharge and other readings."""

    source = SOURCE_FL
    manufacturer = "Waterinfo.be"
    attribution = WATERINFO_ATTRIBUTION
    # Levels are metres above the Belgian TAW datum, from the coast to the Ardennes foothills
    threshold_limits = (-10.0, 200.0)

    @property
    def configuration_url(self) -> str | None:
        return WATERINFO_WEB_URL

    @staticmethod
    def thresholds_from(levels: dict[str, float]) -> dict[str, float | None] | None:
        return alarm_thresholds(levels)


class FlandersProvider(KiwisProvider):
    """Flanders, from Waterinfo. A station is one request."""

    source = SOURCE_FL
    country_name = "Flanders"
    country_code = "BE"
    publisher = "Waterinfo.be"
    attribution = WATERINFO_ATTRIBUTION
    licence = "Model licence for free reuse (Flanders) v1.0"
    bounds = ((50.67, 2.54, 51.51, 5.92),)
    coordinator_class = FlandersCoordinator

    def __init__(self, hass: HomeAssistant) -> None:
        super().__init__(hass)
        self.api = WaterinfoApi(async_get_clientsession(hass))
