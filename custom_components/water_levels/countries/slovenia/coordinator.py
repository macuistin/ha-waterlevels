"""Slovenia: stations read from the Slovenian Environment Agency's latest river data."""

from __future__ import annotations

from typing import Any

from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.util import dt as dt_util

from ...api import Reading
from ...const import (
    ARSO_WEB_URL,
    CONF_AVAILABLE_SENSORS,
    CONF_LATITUDE,
    CONF_LONGITUDE,
    CONF_STATION,
    CONF_STATION_INFO,
    CONF_STATION_NAME,
    SOURCE_SI,
    TREND_RATE,
    WATER_LEVEL,
)
from ...country import CountryProvider, CountryStationCoordinator, Found, SharedFetch
from .api import MEASURES, ArsoApi

ARSO_ATTRIBUTION = "Source: Slovenian Environment Agency (ARSO), Agencija RS za okolje."
# ARSO refreshes its file every 30 minutes
ARSO_SCAN_INTERVAL = 30
SENSOR_KEYS = tuple(dict.fromkeys(key for key, _ in MEASURES.values()))


class SloveniaCoordinator(CountryStationCoordinator):
    """Coordinator for one Slovenian station's level, discharge and water temperature."""

    source = SOURCE_SI
    manufacturer = "Slovenian Environment Agency"
    attribution = ARSO_ATTRIBUTION
    # Levels are metres on the gauge's own zero
    threshold_limits = (-5.0, 20.0)
    default_scan_interval = ARSO_SCAN_INTERVAL
    # A station can have only a discharge
    reading_keys = (WATER_LEVEL, "discharge")
    provider: SloveniaProvider

    @property
    def configuration_url(self) -> str | None:
        return ARSO_WEB_URL

    def default_thresholds(self) -> tuple[dict[str, float | None], str]:
        """ARSO's three flood levels, where the gauge has them."""
        levels = (self.station_info or {}).get("levels", {})
        if any(key in levels for key in ("vv1", "vv2", "vv3")):
            return {
                "watch": levels.get("vv1"),
                "alert": levels.get("vv2"),
                "serious": levels.get("vv3"),
            }, "alarm_levels"
        return super().default_thresholds()

    async def _async_update_data(self) -> dict[str, Any]:
        self.sensor_attrs = {}
        mine: dict[str, Reading] = (await self.provider.latest.get()).get(self.station, {})
        data: dict[str, Any] = {
            key: self._keep_reading(key, mine.get(key))
            for key in SENSOR_KEYS
            if key in self.available_sensors
        }
        if self.last_reading_time is None:
            raise self.no_reading()
        # ARSO gives only the newest value, so the trend comes from those seen
        data[TREND_RATE] = self.trend_from_seen(self._readings.get(WATER_LEVEL))
        return data


class SloveniaProvider(CountryProvider):
    """Slovenia, from ARSO's latest data. One request serves every station."""

    source = SOURCE_SI
    country_name = "Slovenia"
    country_code = "SI"
    publisher = "Slovenian Environment Agency (ARSO)"
    attribution = ARSO_ATTRIBUTION
    licence = "Slovenian public sector information re-use rules"
    bounds = (45.4, 13.3, 46.9, 16.6)
    coordinator_class = SloveniaCoordinator

    def __init__(self, hass: HomeAssistant) -> None:
        super().__init__(hass)
        self.api = ArsoApi(async_get_clientsession(hass))
        self.latest: SharedFetch[dict[str, dict[str, Reading]]] = SharedFetch(self.api.latest, {})

    async def async_search(self, latitude: float, longitude: float, radius: float) -> list[Found]:
        return [
            Found(
                SOURCE_SI,
                s["station"],
                s["name"],
                s["latitude"],
                s["longitude"],
                s["water_body"],
                data=s,
            )
            for s in await self.api.feed()
            # A station with only a temperature, or no time, has nothing to show
            if {WATER_LEVEL, "discharge"} & set(s["readings"])
        ]

    async def async_subentry_data(self, found: Found) -> dict[str, Any]:
        station = await self.api.check(found.ref, dt_util.utcnow())
        info: dict[str, Any] = {"details": station["details"]}
        if station["levels"]:
            info["levels"] = station["levels"]
        return {
            CONF_STATION: found.ref,
            CONF_STATION_NAME: found.name,
            CONF_AVAILABLE_SENSORS: station["sensors"],
            CONF_LATITUDE: found.latitude,
            CONF_LONGITUDE: found.longitude,
            CONF_STATION_INFO: info,
        }
