"""Config flow for Waterlevel.ie — browse by river or enter a station number."""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from datetime import timedelta
import logging
import math
import re
from types import MappingProxyType
from typing import Any

from homeassistant import config_entries
from homeassistant.config_entries import ConfigFlowResult, ConfigSubentry, ConfigSubentryData
from homeassistant.const import CONF_LOCATION, CONF_RADIUS
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.selector import (
    BooleanSelector,
    NumberSelector,
    NumberSelectorConfig,
    NumberSelectorMode,
    SelectOptionDict,
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
    TextSelector,
    TextSelectorConfig,
    TextSelectorType,
)
from homeassistant.util import dt as dt_util

# Home Assistant 2026.10 replaced voluptuous with probatio, which has the same API.
try:
    import probatio as vol
except ImportError:  # pragma: no cover - Home Assistant before 2026.10
    import voluptuous as vol  # type: ignore[no-redef]

from .api import StationNotFound, WaterlevelApi, WaterlevelError
from .const import (
    CONF_ALERT_STAGE,
    CONF_AVAILABLE_SENSORS,
    CONF_ENTRY_KIND,
    CONF_EXTRA_MEASURES,
    CONF_FLOW_MEASURE,
    CONF_FLOW_TS,
    CONF_LATITUDE,
    CONF_LEVEL_MEASURE,
    CONF_LEVEL_TS,
    CONF_LONGITUDE,
    CONF_RAIN_TS,
    CONF_REDETECT,
    CONF_RLOI_ID,
    CONF_SCAN_INTERVAL,
    CONF_SOURCE,
    CONF_STALE_HOURS,
    CONF_STATION,
    CONF_STATION_INFO,
    CONF_STATION_NAME,
    DEFAULT_ALERT_STAGE,
    DEFAULT_STALE_HOURS,
    DOMAIN,
    ENTRY_KIND_COUNTRY,
    FLOOD_STAGES,
    GROUP_LIST_URL,
    SOURCE_EA,
    SOURCE_ECCC,
    SOURCE_IMGW,
    SOURCE_OPW,
    SOURCE_PEGELONLINE,
    SOURCE_SEPA,
    SUBENTRY_STATION,
    WATER_LEVEL,
)
from .coordinator import StationCoordinator
from .country import COUNTRY_PROVIDERS, Found, is_country_entry
from .country_flow import StationSubentryFlow, async_configured_ids
from .ea_api import EnvironmentAgencyApi
from .eccc_api import EcccApi
from .imgw_api import ImgwApi
from .pegelonline_api import PegelonlineApi
from .providers import provider_for
from .search import (
    found_nearby,
    location_schema,
    search_country,
    station_label,
    station_unique_id,
)
from .sepa_api import SepaApi

_LOGGER = logging.getLogger(__name__)
CONF_GROUP = "group"
CONF_COUNTRY = "country"
CONF_STATIONS = "stations"
# The Environment Agency search is limited to this distance, in km
MAX_EA_DISTANCE_KM = 100
# So is the PEGELONLINE search
MAX_PEGELONLINE_DISTANCE_KM = 100


def normalize_station(raw: str) -> str | None:
    """Turn user input into a 5-digit station number, or None if it isn't one.

    Accepts a plain number ("14029", "0000014029") or a pasted station URL
    ("https://waterlevel.ie/0000014029/").
    """
    raw = raw.strip()
    if m := re.search(r"\d{10}", raw):
        digits = m.group(0)
    elif raw.isdigit():
        digits = raw
    else:
        return None
    if int(digits) == 0:
        return None
    return str(int(digits)).zfill(5)


# A Canadian station must have reported a level this recently to be added
ECCC_PROBE_PERIOD = timedelta(hours=6)

# English names of the countries with a station entry, for the list that mixes them
COUNTRY_NAMES = {
    SOURCE_OPW: "Ireland",
    SOURCE_EA: "England",
    SOURCE_SEPA: "Scotland",
    SOURCE_PEGELONLINE: "Germany",
    SOURCE_IMGW: "Poland",
}


def country_name(source: str) -> str:
    """The English name of a country, from its source."""
    if source in COUNTRY_PROVIDERS:
        return COUNTRY_PROVIDERS[source].country_name
    return COUNTRY_NAMES[source]


async def _search_ireland(
    hass: HomeAssistant, location: dict[str, Any], configured: set[str | None]
) -> list[Found]:
    """Irish stations near a location. Raises WaterlevelError if waterlevel.ie is down."""
    stations = await WaterlevelApi(async_get_clientsession(hass)).stations()
    return found_nearby(
        location,
        configured,
        (Found(SOURCE_OPW, sid, name, lat, lon) for sid, (name, lat, lon) in stations.items()),
    )


async def _search_england(
    hass: HomeAssistant, location: dict[str, Any], configured: set[str | None]
) -> list[Found]:
    """English stations near a location. Raises WaterlevelError if the API is down."""
    stations = await EnvironmentAgencyApi(async_get_clientsession(hass)).stations_near(
        location[CONF_LATITUDE],
        location[CONF_LONGITUDE],
        min(location[CONF_RADIUS] / 1000, MAX_EA_DISTANCE_KM),
    )
    return found_nearby(location, configured, (_found(SOURCE_EA, item) for item in stations))


async def _search_scotland(
    hass: HomeAssistant, location: dict[str, Any], configured: set[str | None]
) -> list[Found]:
    """Scottish stations near a location. Raises WaterlevelError if SEPA is down."""
    stations = await SepaApi(async_get_clientsession(hass)).stations()
    return found_nearby(location, configured, (_found(SOURCE_SEPA, item) for item in stations))


async def _search_germany(
    hass: HomeAssistant, location: dict[str, Any], configured: set[str | None]
) -> list[Found]:
    """German stations near a location. Raises WaterlevelError if PEGELONLINE is down."""
    stations = await PegelonlineApi(async_get_clientsession(hass)).stations_near(
        location[CONF_LATITUDE],
        location[CONF_LONGITUDE],
        min(location[CONF_RADIUS] / 1000, MAX_PEGELONLINE_DISTANCE_KM),
    )
    return found_nearby(
        location, configured, (_found(SOURCE_PEGELONLINE, item) for item in stations)
    )


async def _search_poland(
    hass: HomeAssistant, location: dict[str, Any], configured: set[str | None]
) -> list[Found]:
    """Polish stations near a location. Raises WaterlevelError if IMGW is down."""
    stations = await ImgwApi(async_get_clientsession(hass)).stations()
    return found_nearby(location, configured, (_found(SOURCE_IMGW, item) for item in stations))


async def _search_canada(
    hass: HomeAssistant, location: dict[str, Any], configured: set[str | None]
) -> list[Found]:
    """Canadian stations near a location. Raises WaterlevelError if ECCC is down."""
    lat, lon = location[CONF_LATITUDE], location[CONF_LONGITUDE]
    radius_km = location[CONF_RADIUS] / 1000
    # A degree of latitude is about 111 km; a degree of longitude shrinks with latitude
    d_lat = radius_km / 111
    d_lon = radius_km / (111 * max(math.cos(math.radians(lat)), 0.01))
    stations = await EcccApi(async_get_clientsession(hass)).stations_in(
        lon - d_lon, lat - d_lat, lon + d_lon, lat + d_lat
    )
    return found_nearby(location, configured, (_found(SOURCE_ECCC, item) for item in stations))


def _found(country: str, station: dict[str, Any]) -> Found:
    """A station from any country but Ireland, as its API gave it, as a Found."""
    return Found(
        country,
        station["station"],
        station["name"],
        station["latitude"],
        station["longitude"],
        station["river"],
        station,
    )


def _label_with_country(found: Found) -> str:
    """A station's list label with its country, for lists that mix countries."""
    return station_label(found, with_country=country_name(found.country))


def _station_label(found: Found) -> str:
    return station_label(found)


async def _detect_station(
    api: WaterlevelApi, station: str, name_hint: str | None = None
) -> dict[str, Any]:
    """Probe a station and build its config entry data.

    name_hint: preferred display name (e.g. from the river group picker).
    Falls back to the station page title, then to 'Station {station}'.
    """
    page_name, available = await api.detect_station(station)
    result: dict[str, Any] = {
        CONF_STATION: station,
        CONF_STATION_NAME: name_hint or page_name or f"Station {station}",
        CONF_AVAILABLE_SENSORS: available,
    }
    if coords := await api.station_coords(station):
        result[CONF_LATITUDE], result[CONF_LONGITUDE] = coords
    return result


def _england_entry_data(station: dict[str, Any]) -> dict[str, Any]:
    """The config entry data for an Environment Agency station from EnvironmentAgencyApi."""
    available = (
        [WATER_LEVEL]
        + (["discharge"] if station["flow_measure"] else [])
        + list(station["extra_measures"])
    )
    details = {"status": "active"}
    if station["catchment"]:
        details["catchment"] = station["catchment"]
    return {
        CONF_SOURCE: SOURCE_EA,
        CONF_STATION: station["station"],
        CONF_STATION_NAME: station["name"],
        CONF_AVAILABLE_SENSORS: available,
        CONF_LATITUDE: station["latitude"],
        CONF_LONGITUDE: station["longitude"],
        CONF_LEVEL_MEASURE: station["level_measure"],
        CONF_FLOW_MEASURE: station["flow_measure"],
        CONF_EXTRA_MEASURES: station["extra_measures"],
        CONF_RLOI_ID: station["rloi_id"],
        # The stage scale becomes the default flood thresholds (see thresholds.py)
        CONF_STATION_INFO: {"details": details, "levels": station["stage_scale"]},
    }


def _germany_entry_data(station: dict[str, Any]) -> dict[str, Any]:
    """The config entry data for a PEGELONLINE station from PegelonlineApi."""
    details: dict[str, Any] = {"river": station["river"], "agency": station["agency"]}
    if station["river_km"] is not None:
        details["river_km"] = station["river_km"]
    return {
        CONF_SOURCE: SOURCE_PEGELONLINE,
        CONF_STATION: station["station"],
        CONF_STATION_NAME: station["name"],
        CONF_AVAILABLE_SENSORS: [WATER_LEVEL]
        + (["discharge"] if station["has_flow"] else [])
        + station["extras"],
        CONF_LATITUDE: station["latitude"],
        CONF_LONGITUDE: station["longitude"],
        # The gauge marks become the default flood thresholds (see thresholds.py)
        CONF_STATION_INFO: {
            "details": {key: value for key, value in details.items() if value},
            "levels": station["gauge_marks"],
        },
    }


def _poland_entry_data(station: dict[str, Any]) -> dict[str, Any]:
    """The config entry data for an IMGW station from ImgwApi."""
    details = {"river": station["river"], "voivodeship": station["voivodeship"]}
    return {
        CONF_SOURCE: SOURCE_IMGW,
        CONF_STATION: station["station"],
        CONF_STATION_NAME: station["name"],
        CONF_AVAILABLE_SENSORS: [WATER_LEVEL]
        + (["discharge"] if station["flow"] else [])
        + list(station["extras"]),
        CONF_LATITUDE: station["latitude"],
        CONF_LONGITUDE: station["longitude"],
        # IMGW's warning and alarm levels become the default flood thresholds
        CONF_STATION_INFO: {
            "details": {key: value for key, value in details.items() if value},
            "levels": station["levels"],
        },
    }


def _scotland_entry_data(
    station: dict[str, Any], level_ts: str, flow_ts: str | None, rain_ts: str | None = None
) -> dict[str, Any]:
    """The config entry data for a SEPA station and its time series."""
    return {
        CONF_SOURCE: SOURCE_SEPA,
        CONF_STATION: station["station"],
        CONF_STATION_NAME: station["name"],
        CONF_AVAILABLE_SENSORS: [WATER_LEVEL]
        + (["discharge"] if flow_ts else [])
        + (["rainfall"] if rain_ts else []),
        CONF_LATITUDE: station["latitude"],
        CONF_LONGITUDE: station["longitude"],
        CONF_LEVEL_TS: level_ts,
        CONF_FLOW_TS: flow_ts,
        CONF_RAIN_TS: rain_ts,
        CONF_STATION_INFO: {"details": {"river": station["river"]} if station["river"] else {}},
    }


def _canada_entry_data(station: dict[str, Any], *, has_flow: bool) -> dict[str, Any]:
    """The config entry data for an ECCC station, and whether it reports a discharge."""
    return {
        CONF_SOURCE: SOURCE_ECCC,
        CONF_STATION: station["station"],
        CONF_STATION_NAME: station["name"],
        CONF_AVAILABLE_SENSORS: [WATER_LEVEL] + (["discharge"] if has_flow else []),
        CONF_LATITUDE: station["latitude"],
        CONF_LONGITUDE: station["longitude"],
        CONF_STATION_INFO: {"details": {"province": station["river"]} if station["river"] else {}},
    }


class WaterlevelConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Config flow: choose how to find a station, then add it."""

    VERSION = 1

    @classmethod
    @callback
    def async_get_supported_subentry_types(
        cls, config_entry: config_entries.ConfigEntry
    ) -> dict[str, type[config_entries.ConfigSubentryFlow]]:
        """A country entry takes stations as subentries; a station entry takes none."""
        if is_country_entry(config_entry):
            return {SUBENTRY_STATION: StationSubentryFlow}
        return {}

    @staticmethod
    @callback
    def async_get_options_flow(
        config_entry: config_entries.ConfigEntry,
    ) -> WaterlevelOptionsFlow:
        return WaterlevelOptionsFlow()

    def __init__(self) -> None:
        self._groups: dict[str, str] = {}
        self._selected_group: str | None = None
        self._stations: dict[str, str] = {}
        self._found: dict[str, Found] = {}
        # The country a country entry is being set up for, by source
        self._country: str = ""

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Ask which country the station is in."""
        options = ["ireland", "england", "scotland", "germany", "poland", "canada"]
        if COUNTRY_PROVIDERS:
            options.append("country")
        return self.async_show_menu(step_id="user", menu_options=[*options, "anywhere"])

    async def async_step_ireland(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Ask how to find an Irish station: nearby, by river or by station number.

        England and Scotland can only search near a location, so they go straight to it.
        """
        return self.async_show_menu(
            step_id="ireland", menu_options=["nearby", "river", "station_number"]
        )

    def _location_form(
        self,
        step_id: str,
        user_input: dict[str, Any] | None,
        errors: dict[str, str],
        placeholders: dict[str, str] | None = None,
    ) -> ConfigFlowResult:
        """The location and radius form every search step shows (the home location by default)."""
        return self.async_show_form(
            step_id=step_id,
            data_schema=location_schema(self.hass, user_input),
            errors=errors,
            description_placeholders=placeholders,
        )

    def _station_form(
        self,
        step_id: str,
        errors: dict[str, str],
        label: Callable[[Found], str] = _station_label,
    ) -> ConfigFlowResult:
        """The list of stations found by a search, closest first, with how far each is."""
        return self.async_show_form(
            step_id=step_id,
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_STATION): SelectSelector(
                        SelectSelectorConfig(
                            options=[
                                SelectOptionDict(value=key, label=label(found))
                                for key, found in self._found.items()
                            ],
                            mode=SelectSelectorMode.DROPDOWN,
                        )
                    ),
                }
            ),
            errors=errors,
        )

    async def async_step_nearby(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Pick a location and radius (the home location by default)."""
        errors: dict[str, str] = {}
        if user_input is not None:
            try:
                found = await _search_ireland(
                    self.hass, user_input[CONF_LOCATION], self._async_configured_ids()
                )
            except WaterlevelError as err:
                _LOGGER.warning("Failed to fetch the station list: %s", err)
                errors["base"] = "cannot_connect"
            else:
                if found:
                    self._found = {item.ref: item for item in found}
                    return await self.async_step_nearby_station()
                errors["base"] = "no_nearby_stations"
        return self._location_form("nearby", user_input, errors)

    async def async_step_nearby_station(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Pick one of the stations found nearby, closest first."""
        errors: dict[str, str] = {}
        if user_input is not None:
            station = user_input[CONF_STATION]
            result = await self._async_add_station(
                station, errors, name_hint=self._found[station].name
            )
            if result is not None:
                return result
        return self._station_form("nearby_station", errors)

    async def async_step_england(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Pick a location and radius to look for Environment Agency stations in England."""
        errors: dict[str, str] = {}
        if user_input is not None:
            try:
                found = await _search_england(
                    self.hass, user_input[CONF_LOCATION], self._async_configured_ids()
                )
            except WaterlevelError as err:
                _LOGGER.warning("Failed to fetch the Environment Agency station list: %s", err)
                errors["base"] = "england_unreachable"
            else:
                if found:
                    self._found = {item.ref: item for item in found}
                    return await self.async_step_england_station()
                errors["base"] = "no_nearby_stations"
        return self._location_form("england", user_input, errors)

    async def async_step_england_station(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Pick one of the Environment Agency stations found nearby, closest first."""
        errors: dict[str, str] = {}
        if user_input is not None:
            result = await self._async_add_england(user_input[CONF_STATION], errors)
            if result is not None:
                return result
        return self._station_form("england_station", errors)

    async def async_step_scotland(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Pick a location and radius to look for SEPA stations in Scotland."""
        errors: dict[str, str] = {}
        if user_input is not None:
            try:
                found = await _search_scotland(
                    self.hass, user_input[CONF_LOCATION], self._async_configured_ids()
                )
            except WaterlevelError as err:
                _LOGGER.warning("Failed to fetch the SEPA station list: %s", err)
                errors["base"] = "scotland_unreachable"
            else:
                if found:
                    self._found = {item.ref: item for item in found}
                    return await self.async_step_scotland_station()
                errors["base"] = "no_nearby_stations"
        return self._location_form("scotland", user_input, errors)

    async def async_step_scotland_station(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Pick one of the SEPA stations found nearby, closest first."""
        errors: dict[str, str] = {}
        if user_input is not None:
            ref = user_input[CONF_STATION]
            result = await self._async_add_scotland(self._found[ref], errors)
            if result is not None:
                return result
        return self._station_form("scotland_station", errors)

    async def async_step_country(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Pick one of the countries that share one connection across their stations."""
        if user_input is not None:
            self._country = user_input[CONF_COUNTRY]
            return await self.async_step_country_intro()
        return self.async_show_form(
            step_id="country",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_COUNTRY): SelectSelector(
                        SelectSelectorConfig(
                            options=[
                                SelectOptionDict(value=source, label=provider.country_name)
                                for source, provider in sorted(
                                    COUNTRY_PROVIDERS.items(), key=lambda item: item[1].country_name
                                )
                            ],
                            mode=SelectSelectorMode.DROPDOWN,
                        )
                    ),
                }
            ),
        )

    def _country_placeholders(self) -> dict[str, str]:
        provider = COUNTRY_PROVIDERS[self._country]
        return {
            "country": provider.country_name,
            "publisher": provider.publisher,
            "attribution": provider.attribution,
            "licence": provider.licence,
        }

    async def async_step_country_intro(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Say who publishes the country's data, under what licence, and that it is unofficial.

        Every country shows this, with no fields to fill in.
        """
        if user_input is not None:
            return await self.async_step_country_location()
        return self.async_show_form(
            step_id="country_intro",
            data_schema=vol.Schema({}),
            description_placeholders=self._country_placeholders(),
        )

    async def async_step_country_location(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Pick a location and radius to search the country's stations."""
        errors: dict[str, str] = {}
        provider = COUNTRY_PROVIDERS[self._country](self.hass)
        if user_input is not None:
            try:
                found = await search_country(
                    provider, user_input[CONF_LOCATION], self._async_configured_ids()
                )
            except WaterlevelError as err:
                _LOGGER.warning("Failed to search %s: %s", provider.country_name, err)
                errors["base"] = "country_unreachable"
            else:
                if found:
                    self._found = {item.ref: item for item in found}
                    return await self.async_step_country_stations()
                errors["base"] = "no_nearby_stations"
        return self._location_form(
            "country_location", user_input, errors, self._country_placeholders()
        )

    async def async_step_country_stations(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Pick one or more of the stations found, closest first."""
        errors: dict[str, str] = {}
        if user_input is not None:
            if user_input[CONF_STATIONS]:
                result = await self._async_add_country_stations(
                    self._country, [self._found[ref] for ref in user_input[CONF_STATIONS]], errors
                )
                if result is not None:
                    return result
            else:
                errors["base"] = "no_stations_selected"
        return self.async_show_form(
            step_id="country_stations",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_STATIONS): SelectSelector(
                        SelectSelectorConfig(
                            options=[
                                SelectOptionDict(value=key, label=station_label(found))
                                for key, found in self._found.items()
                            ],
                            multiple=True,
                            mode=SelectSelectorMode.DROPDOWN,
                        )
                    ),
                }
            ),
            errors=errors,
            description_placeholders=self._country_placeholders(),
        )

    def _async_configured_ids(self) -> set[str | None]:
        """The unique ids of every station already added, as entries or as subentries."""
        return async_configured_ids(self.hass)

    async def _async_add_country_stations(
        self, source: str, found: list[Found], errors: dict[str, str]
    ) -> ConfigFlowResult | None:
        """Add stations to the country's entry, creating it if this is its first station.

        When a station can't be read, fills errors and returns None.
        """
        provider = COUNTRY_PROVIDERS[source](self.hass)
        subentries = []
        for item in found:
            try:
                data = await provider.async_subentry_data(item)
            except StationNotFound:
                errors["base"] = "station_no_data"
                return None
            except WaterlevelError as err:
                _LOGGER.warning("Failed to read %s station %s: %s", source, item.ref, err)
                errors["base"] = "country_unreachable"
                return None
            subentries.append(
                ConfigSubentryData(
                    data=data,
                    subentry_type=SUBENTRY_STATION,
                    title=f"{item.name}, {item.river}" if item.river else item.name,
                    unique_id=station_unique_id(source, item.ref),
                )
            )
        unique_id = f"country_{source}"
        existing = self.hass.config_entries.async_entry_for_domain_unique_id(DOMAIN, unique_id)
        if existing is not None:
            for subentry in subentries:
                self.hass.config_entries.async_add_subentry(
                    existing,
                    ConfigSubentry(
                        data=MappingProxyType(dict(subentry["data"])),
                        subentry_type=subentry["subentry_type"],
                        title=subentry["title"],
                        unique_id=subentry.get("unique_id"),
                    ),
                )
            return self.async_abort(reason="stations_added")
        await self.async_set_unique_id(unique_id)
        return self.async_create_entry(
            title=provider.country_name,
            data={CONF_ENTRY_KIND: ENTRY_KIND_COUNTRY, CONF_SOURCE: source},
            subentries=subentries,
        )

    async def async_step_germany(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Pick a location and radius to look for PEGELONLINE stations in Germany."""
        errors: dict[str, str] = {}
        if user_input is not None:
            try:
                found = await _search_germany(
                    self.hass, user_input[CONF_LOCATION], self._async_current_ids()
                )
            except WaterlevelError as err:
                _LOGGER.warning("Failed to fetch the PEGELONLINE station list: %s", err)
                errors["base"] = "germany_unreachable"
            else:
                if found:
                    self._found = {item.ref: item for item in found}
                    return await self.async_step_germany_station()
                errors["base"] = "no_nearby_stations"
        return self._location_form("germany", user_input, errors)

    async def async_step_germany_station(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Pick one of the PEGELONLINE stations found nearby, closest first."""
        errors: dict[str, str] = {}
        if user_input is not None:
            result = await self._async_add_germany(user_input[CONF_STATION], errors)
            if result is not None:
                return result
        return self._station_form("germany_station", errors)

    async def async_step_poland(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Pick a location and radius to look for IMGW-PIB stations in Poland."""
        errors: dict[str, str] = {}
        if user_input is not None:
            try:
                found = await _search_poland(
                    self.hass, user_input[CONF_LOCATION], self._async_current_ids()
                )
            except WaterlevelError as err:
                _LOGGER.warning("Failed to fetch the IMGW-PIB station list: %s", err)
                errors["base"] = "poland_unreachable"
            else:
                if found:
                    self._found = {item.ref: item for item in found}
                    return await self.async_step_poland_station()
                errors["base"] = "no_nearby_stations"
        return self._location_form("poland", user_input, errors)

    async def async_step_poland_station(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Pick one of the IMGW-PIB stations found nearby, closest first."""
        errors: dict[str, str] = {}
        if user_input is not None:
            result = await self._async_add_poland(user_input[CONF_STATION], errors)
            if result is not None:
                return result
        return self._station_form("poland_station", errors)

    async def async_step_canada(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Pick a location and radius to look for ECCC stations in Canada."""
        errors: dict[str, str] = {}
        if user_input is not None:
            try:
                found = await _search_canada(
                    self.hass, user_input[CONF_LOCATION], self._async_current_ids()
                )
            except WaterlevelError as err:
                _LOGGER.warning("Failed to fetch the ECCC station list: %s", err)
                errors["base"] = "canada_unreachable"
            else:
                if found:
                    self._found = {item.ref: item for item in found}
                    return await self.async_step_canada_station()
                errors["base"] = "no_nearby_stations"
        return self._location_form("canada", user_input, errors)

    async def async_step_canada_station(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Pick one of the ECCC stations found nearby, closest first."""
        errors: dict[str, str] = {}
        if user_input is not None:
            result = await self._async_add_canada(self._found[user_input[CONF_STATION]], errors)
            if result is not None:
                return result
        return self._station_form("canada_station", errors)

    async def async_step_anywhere(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Search every country around a location, so a border isn't a problem."""
        errors: dict[str, str] = {}
        if user_input is not None:
            found = await self._async_search_everywhere(user_input[CONF_LOCATION])
            if found is None:
                errors["base"] = "anywhere_unreachable"
            elif found:
                self._found = {f"{item.country}:{item.ref}": item for item in found}
                return await self.async_step_anywhere_station()
            else:
                errors["base"] = "no_nearby_stations"
        return self._location_form("anywhere", user_input, errors)

    async def _async_search_everywhere(self, location: dict[str, Any]) -> list[Found] | None:
        """Every country's stations near a location, closest first.

        A country that is down is skipped and logged. None means every country failed.
        For now every country is searched whatever the radius. Searching only the countries
        the radius reaches would save requests, and is a later optimisation.
        """
        configured = self._async_configured_ids()
        results = await asyncio.gather(
            _search_ireland(self.hass, location, configured),
            _search_england(self.hass, location, configured),
            _search_scotland(self.hass, location, configured),
            _search_germany(self.hass, location, configured),
            _search_poland(self.hass, location, configured),
            *(
                search_country(provider(self.hass), location, configured)
                for provider in COUNTRY_PROVIDERS.values()
            ),
            return_exceptions=True,
        )
        found: list[Found] = []
        failed = 0
        for country, result in zip([*COUNTRY_NAMES, *COUNTRY_PROVIDERS], results, strict=True):
            if isinstance(result, WaterlevelError):
                _LOGGER.warning("Failed to search %s: %s", country_name(country), result)
                failed += 1
            elif isinstance(result, BaseException):
                raise result
            else:
                found.extend(result)
        if failed == len(results):
            return None
        return sorted(found, key=lambda item: item.distance)

    async def async_step_anywhere_station(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Pick a station from any country, closest first."""
        errors: dict[str, str] = {}
        if user_input is not None:
            found = self._found[user_input[CONF_STATION]]
            if found.country in COUNTRY_PROVIDERS:
                result = await self._async_add_country_stations(found.country, [found], errors)
            elif found.country == SOURCE_EA:
                result = await self._async_add_england(found.ref, errors)
            elif found.country == SOURCE_SEPA:
                result = await self._async_add_scotland(found, errors)
            elif found.country == SOURCE_PEGELONLINE:
                result = await self._async_add_germany(found.ref, errors)
            elif found.country == SOURCE_IMGW:
                result = await self._async_add_poland(found.ref, errors)
            else:
                result = await self._async_add_station(found.ref, errors, name_hint=found.name)
            if result is not None:
                return result
        return self._station_form("anywhere_station", errors, _label_with_country)

    async def _async_add_england(self, ref: str, errors: dict[str, str]) -> ConfigFlowResult | None:
        """Read the English station and create its entry; on failure fill errors."""
        await self.async_set_unique_id(station_unique_id(SOURCE_EA, ref))
        self._abort_if_unique_id_configured()
        try:
            # The station list leaves out some measures, so read the station itself
            api = EnvironmentAgencyApi(async_get_clientsession(self.hass))
            station = await api.station(ref)
            # A station can stay listed as active long after its gauge stops reporting
            reporting = station["level_measure"] in await api.latest()
        except StationNotFound:
            errors[CONF_STATION] = "england_station_not_found"
        except WaterlevelError:
            errors["base"] = "england_unreachable"
        else:
            if not reporting:
                errors[CONF_STATION] = "england_station_silent"
                return None
            return self.async_create_entry(title=station["name"], data=_england_entry_data(station))
        return None

    async def _async_add_germany(self, ref: str, errors: dict[str, str]) -> ConfigFlowResult | None:
        """Read the German station and create its entry; on failure fill errors."""
        await self.async_set_unique_id(station_unique_id(SOURCE_PEGELONLINE, ref))
        self._abort_if_unique_id_configured()
        try:
            station = await PegelonlineApi(async_get_clientsession(self.hass)).station(ref)
        except StationNotFound:
            errors[CONF_STATION] = "germany_station_not_found"
        except WaterlevelError:
            errors["base"] = "germany_unreachable"
        else:
            # A station can stay listed long after its gauge stops reporting
            if not station["reporting"]:
                errors[CONF_STATION] = "germany_station_silent"
                return None
            return self.async_create_entry(title=station["name"], data=_germany_entry_data(station))
        return None

    async def _async_add_poland(self, ref: str, errors: dict[str, str]) -> ConfigFlowResult | None:
        """Read the Polish station and create its entry; on failure fill errors."""
        await self.async_set_unique_id(station_unique_id(SOURCE_IMGW, ref))
        self._abort_if_unique_id_configured()
        try:
            station = await ImgwApi(async_get_clientsession(self.hass)).station(ref)
        except StationNotFound:
            errors[CONF_STATION] = "poland_station_not_found"
        except WaterlevelError:
            errors["base"] = "poland_unreachable"
        else:
            # A station can stay listed long after its gauge stops reporting
            if station["level"] is None:
                errors[CONF_STATION] = "poland_station_silent"
                return None
            return self.async_create_entry(title=station["name"], data=_poland_entry_data(station))
        return None

    async def _async_add_scotland(
        self, found: Found, errors: dict[str, str]
    ) -> ConfigFlowResult | None:
        """Find the Scottish station's time series and create its entry; on failure fill errors."""
        await self.async_set_unique_id(station_unique_id(SOURCE_SEPA, found.ref))
        self._abort_if_unique_id_configured()
        try:
            api = SepaApi(async_get_clientsession(self.hass))
            level_ts, flow_ts = await api.station_series(found.ref)
            try:
                rain_ts = await api.rain_series(found.ref)
            except WaterlevelError:
                # The rain gauge is a bonus: a station is still added without it
                rain_ts = None
        except StationNotFound:
            errors[CONF_STATION] = "scotland_station_not_found"
        except WaterlevelError:
            errors["base"] = "scotland_unreachable"
        else:
            return self.async_create_entry(
                title=found.name, data=_scotland_entry_data(found.data, level_ts, flow_ts, rain_ts)
            )
        return None

    async def _async_add_canada(
        self, found: Found, errors: dict[str, str]
    ) -> ConfigFlowResult | None:
        """Read the Canadian station's recent level and create its entry; on failure fill errors."""
        await self.async_set_unique_id(station_unique_id(SOURCE_ECCC, found.ref))
        self._abort_if_unique_id_configured()
        try:
            readings = await EcccApi(async_get_clientsession(self.hass)).probe(
                found.ref, dt_util.utcnow() - ECCC_PROBE_PERIOD
            )
        except StationNotFound:
            errors[CONF_STATION] = "canada_station_not_found"
        except WaterlevelError:
            errors["base"] = "canada_unreachable"
        else:
            return self.async_create_entry(
                title=found.name,
                data=_canada_entry_data(found.data, has_flow=bool(readings["discharge"])),
            )
        return None

    async def async_step_river(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Pick a river, then load its stations."""
        errors: dict[str, str] = {}
        api = WaterlevelApi(async_get_clientsession(self.hass))
        if user_input is not None:
            group_id = user_input[CONF_GROUP]
            try:
                stations = await api.group_stations(group_id)
            except WaterlevelError as err:
                _LOGGER.warning("Failed to fetch stations for river %s: %s", group_id, err)
                errors["base"] = "cannot_connect"
            else:
                configured = self._async_configured_ids()
                stations = {
                    sid: name
                    for sid, name in stations.items()
                    if f"{DOMAIN}_{sid}" not in configured
                }
                if stations:
                    self._selected_group = group_id
                    self._stations = stations
                    return await self.async_step_select_station()
                errors[CONF_GROUP] = "no_stations"
        if not self._groups:
            try:
                self._groups = await api.groups()
            except WaterlevelError as err:
                _LOGGER.warning("Failed to fetch river list: %s", err)
            if not self._groups:
                # Nothing to pick from; the user can still type a station number.
                return self.async_abort(reason="cannot_load_rivers")
        return self.async_show_form(
            step_id="river",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_GROUP): SelectSelector(
                        SelectSelectorConfig(
                            options=[
                                SelectOptionDict(value=gid, label=name)
                                for gid, name in self._groups.items()
                            ],
                            mode=SelectSelectorMode.DROPDOWN,
                        )
                    ),
                }
            ),
            errors=errors,
        )

    async def async_step_select_station(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Pick a station on the chosen river."""
        errors: dict[str, str] = {}
        if user_input is not None:
            station = user_input[CONF_STATION]
            result = await self._async_add_station(
                station, errors, name_hint=self._stations.get(station)
            )
            if result is not None:
                return result
        return self.async_show_form(
            step_id="select_station",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_STATION): SelectSelector(
                        SelectSelectorConfig(
                            options=[
                                SelectOptionDict(value=sid, label=f"{name} ({sid})")
                                for sid, name in self._stations.items()
                            ],
                            mode=SelectSelectorMode.DROPDOWN,
                        )
                    ),
                }
            ),
            errors=errors,
            description_placeholders={
                "river_name": self._groups.get(self._selected_group or "", "selected river"),
            },
        )

    async def async_step_station_number(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Enter a station number (or paste a station URL) directly."""
        errors: dict[str, str] = {}
        if user_input is not None:
            station = normalize_station(user_input[CONF_STATION])
            if station is None:
                errors[CONF_STATION] = "invalid_station"
            else:
                result = await self._async_add_station(station, errors)
                if result is not None:
                    return result
        return self.async_show_form(
            step_id="station_number",
            data_schema=self.add_suggested_values_to_schema(
                vol.Schema(
                    {
                        vol.Required(CONF_STATION): TextSelector(
                            TextSelectorConfig(
                                type=TextSelectorType.TEXT,
                            )
                        ),
                    }
                ),
                user_input,
            ),
            errors=errors,
            description_placeholders={"stations_url": GROUP_LIST_URL, "example": "14029"},
        )

    async def _async_add_station(
        self, station: str, errors: dict[str, str], name_hint: str | None = None
    ) -> ConfigFlowResult | None:
        """Probe the station and create the entry; on failure fill errors and return None."""
        await self.async_set_unique_id(f"{DOMAIN}_{station}")
        self._abort_if_unique_id_configured()
        try:
            info = await _detect_station(
                WaterlevelApi(async_get_clientsession(self.hass)), station, name_hint=name_hint
            )
        except StationNotFound:
            errors[CONF_STATION] = "station_not_found"
        except WaterlevelError:
            errors["base"] = "cannot_connect"
        except Exception:
            _LOGGER.exception("Unexpected error adding station %s", station)
            errors["base"] = "unknown"
        else:
            return self.async_create_entry(title=info[CONF_STATION_NAME], data=info)
        return None


class WaterlevelOptionsFlow(config_entries.OptionsFlow):
    """Change how often a station updates and when it counts as stale."""

    @property
    def _provider(self) -> type[StationCoordinator]:
        """The entry's source, which says its own update intervals and options."""
        return provider_for(self.config_entry.data.get(CONF_SOURCE))

    @property
    def _default_interval(self) -> int:
        return self._provider.default_scan_interval

    @property
    def _min_interval(self) -> int:
        return self._provider.min_scan_interval

    @property
    def _is_opw(self) -> bool:
        """Only sources that can look for sensors again offer it; the others' are fixed."""
        return self._provider.supports_redetect

    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            options = {
                CONF_SCAN_INTERVAL: int(user_input[CONF_SCAN_INTERVAL]),
                CONF_STALE_HOURS: int(user_input[CONF_STALE_HOURS]),
                CONF_ALERT_STAGE: user_input.get(CONF_ALERT_STAGE, DEFAULT_ALERT_STAGE),
            }
            if user_input.get(CONF_REDETECT) and self._is_opw:
                api = WaterlevelApi(async_get_clientsession(self.hass))
                try:
                    _, available = await api.detect_station(self.config_entry.data[CONF_STATION])
                except StationNotFound:
                    errors["base"] = "station_not_found"
                except WaterlevelError:
                    errors["base"] = "cannot_connect"
                else:
                    # Sensors and options in one update, so the station reloads once
                    self.hass.config_entries.async_update_entry(
                        self.config_entry,
                        data={**self.config_entry.data, CONF_AVAILABLE_SENSORS: available},
                        options=options,
                    )
            if not errors:
                # Saving reloads the station, which picks up the settings and any new sensors
                return self.async_create_entry(data=options)
        saved = self.config_entry.options
        return self.async_show_form(
            step_id="init",
            data_schema=vol.Schema(
                {
                    vol.Required(
                        CONF_SCAN_INTERVAL,
                        default=saved.get(CONF_SCAN_INTERVAL, self._default_interval),
                    ): NumberSelector(
                        NumberSelectorConfig(
                            min=self._min_interval,
                            max=180,
                            step=5,
                            unit_of_measurement="min",
                            mode=NumberSelectorMode.BOX,
                        )
                    ),
                    vol.Required(
                        CONF_STALE_HOURS,
                        default=saved.get(CONF_STALE_HOURS, DEFAULT_STALE_HOURS),
                    ): NumberSelector(
                        NumberSelectorConfig(
                            min=1,
                            max=72,
                            step=1,
                            unit_of_measurement="h",
                            mode=NumberSelectorMode.BOX,
                        )
                    ),
                    vol.Required(
                        CONF_ALERT_STAGE,
                        default=saved.get(CONF_ALERT_STAGE, DEFAULT_ALERT_STAGE),
                    ): SelectSelector(
                        SelectSelectorConfig(
                            options=[stage for stage in FLOOD_STAGES if stage != "normal"],
                            translation_key=CONF_ALERT_STAGE,
                            mode=SelectSelectorMode.LIST,
                        )
                    ),
                    **(
                        {vol.Optional(CONF_REDETECT, default=False): BooleanSelector()}
                        if self._is_opw
                        else {}
                    ),
                }
            ),
            errors=errors,
        )
