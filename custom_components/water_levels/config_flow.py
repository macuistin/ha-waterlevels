"""Config flow: find stations on a map or by country, and add them under their country."""

from __future__ import annotations

import asyncio
from collections.abc import Mapping
import logging
import re
from types import MappingProxyType
from typing import Any

from homeassistant import config_entries
from homeassistant.config_entries import (
    ConfigEntry,
    ConfigFlowResult,
    ConfigSubentry,
    ConfigSubentryData,
)
from homeassistant.const import CONF_API_KEY, CONF_LOCATION
from homeassistant.core import callback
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

# Home Assistant 2026.10 replaced voluptuous with probatio, which has the same API.
try:
    import probatio as vol
except ImportError:  # pragma: no cover - Home Assistant before 2026.10
    import voluptuous as vol  # type: ignore[no-redef]

from .api import StationNotFound, WaterlevelApi, WaterlevelAuthError, WaterlevelError
from .const import (
    CONF_ALERT_STAGE,
    CONF_AVAILABLE_SENSORS,
    CONF_ENTRY_KIND,
    CONF_REDETECT,
    CONF_SCAN_INTERVAL,
    CONF_SENSORS_VERSION,
    CONF_SOURCE,
    CONF_STALE_HOURS,
    CONF_STATION,
    DEFAULT_ALERT_STAGE,
    DOMAIN,
    ENTRY_KIND_COUNTRY,
    FLOOD_STAGES,
    GROUP_LIST_URL,
    SOURCE_OPW,
    SOURCE_SEPA,
    SUBENTRY_STATION,
)
from .coordinator import StationCoordinator
from .country import (
    COUNTRY_PROVIDERS,
    CountryProvider,
    Found,
    country_device_key,
    is_country_entry,
    make_provider,
    station_subentries,
)
from .country_flow import StationSubentryFlow, async_configured_ids, station_title
from .country_map import async_serve_country_map
from .migration import async_migrate_station_entries
from .providers import provider_for
from .search import (
    around,
    location_schema,
    nearest_placeholders,
    reaches,
    search_country,
    search_country_or_nearest,
    station_label,
    station_unique_id,
)

_LOGGER = logging.getLogger(__name__)
CONF_GROUP = "group"
CONF_COUNTRY = "country"
CONF_STATIONS = "stations"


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


class WaterlevelConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Config flow: find stations on the map or pick a country, then add them."""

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
        # The country being searched, by source, and the API key typed for it if it needs one
        self._country: str = ""
        self._api_key: str = ""

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Start at the map, which needs no country, or pick a country first."""
        # Setting up the integration moves old station entries under their country. A flow
        # can start before that, and must add to the same country entries.
        await async_migrate_station_entries(self.hass)
        return self.async_show_menu(step_id="user", menu_options=["anywhere", "country"])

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

    async def async_step_country(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Pick a country. Each keeps its stations under one entry."""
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
            description_placeholders={"country_map": await async_serve_country_map(self.hass)},
        )

    def _existing_country_entry(self, source: str) -> config_entries.ConfigEntry | None:
        return self.hass.config_entries.async_entry_for_domain_unique_id(
            DOMAIN, country_device_key(source)
        )

    def _provider(self, source: str) -> CountryProvider:
        """A country's provider, with the key its entry holds or the one just typed."""
        existing = self._existing_country_entry(source)
        data = existing.data if existing else {CONF_API_KEY: self._api_key}
        return make_provider(self.hass, source, data)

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
            if self._country == SOURCE_OPW:
                return await self.async_step_ireland()
            if self._country == SOURCE_SEPA:
                return await self.async_step_scotland()
            provider = COUNTRY_PROVIDERS[self._country]
            # A country that is already set up keeps its key, so it isn't asked for again
            if provider.needs_api_key and self._existing_country_entry(self._country) is None:
                return await self.async_step_country_credentials()
            return await self.async_step_country_location()
        return self.async_show_form(
            step_id="country_intro",
            data_schema=vol.Schema({}),
            description_placeholders=self._country_placeholders(),
        )

    async def async_step_country_credentials(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Ask for the country's API key and test it before going on."""
        errors: dict[str, str] = {}
        provider = COUNTRY_PROVIDERS[self._country]
        if user_input is not None:
            self._api_key = user_input[CONF_API_KEY].strip()
            error = await self._async_key_error(self._provider(self._country))
            if error is None:
                return await self.async_step_country_location()
            errors["base"] = error
        return self.async_show_form(
            step_id="country_credentials",
            data_schema=self._key_schema(),
            errors=errors,
            description_placeholders=self._country_placeholders()
            | {"key_url": provider.api_key_url},
        )

    @staticmethod
    def _key_schema() -> vol.Schema:
        return vol.Schema(
            {
                vol.Required(CONF_API_KEY): TextSelector(
                    TextSelectorConfig(type=TextSelectorType.PASSWORD)
                )
            }
        )

    @staticmethod
    async def _async_key_error(provider: CountryProvider) -> str | None:
        """The error key for a key the source refuses or can't check, None if it works."""
        try:
            await provider.async_check_key()
        except WaterlevelAuthError:
            return "invalid_auth"
        except WaterlevelError as err:
            _LOGGER.warning("Failed to check the %s key: %s", provider.country_name, err)
            return "country_unreachable"
        return None

    async def async_step_reauth(self, entry_data: Mapping[str, Any]) -> ConfigFlowResult:
        """The source refused the stored key, so ask for a new one."""
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Ask for a new API key and test it, then reload the country with it."""
        errors: dict[str, str] = {}
        entry = self._get_reauth_entry()
        provider = make_provider(self.hass, entry.data[CONF_SOURCE])
        if user_input is not None:
            provider.api_key = user_input[CONF_API_KEY].strip()
            error = await self._async_key_error(provider)
            if error is None:
                return self.async_update_reload_and_abort(
                    entry, data_updates={CONF_API_KEY: provider.api_key}
                )
            errors["base"] = error
        return self.async_show_form(
            step_id="reauth_confirm",
            data_schema=self._key_schema(),
            errors=errors,
            description_placeholders={
                "country": provider.country_name,
                "key_url": provider.api_key_url,
            },
        )

    async def async_step_reconfigure(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Change the API key of a country that needs one, with the new key tested first."""
        entry = self._get_reconfigure_entry()
        source = entry.data.get(CONF_SOURCE)
        if source not in COUNTRY_PROVIDERS or not COUNTRY_PROVIDERS[source].needs_api_key:
            return self.async_abort(reason="nothing_to_reconfigure")
        errors: dict[str, str] = {}
        provider = make_provider(self.hass, source)
        if user_input is not None:
            provider.api_key = user_input[CONF_API_KEY].strip()
            error = await self._async_key_error(provider)
            if error is None:
                return self.async_update_reload_and_abort(
                    entry, data_updates={CONF_API_KEY: provider.api_key}
                )
            errors["base"] = error
        return self.async_show_form(
            step_id="reconfigure",
            data_schema=self._key_schema(),
            errors=errors,
            description_placeholders={
                "country": provider.country_name,
                "key_url": provider.api_key_url,
            },
        )

    async def async_step_ireland(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Ask how to find an Irish station: on the map, by river or by station number.

        Only waterlevel.ie lists its stations by river, so only Ireland has this menu.
        """
        return self.async_show_menu(
            step_id="ireland", menu_options=["country_location", "river", "station_number"]
        )

    async def async_step_scotland(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Warn about SEPA's daily limit before the first Scottish station is added."""
        if user_input is not None:
            return await self.async_step_country_location()
        return self.async_show_form(step_id="scotland", data_schema=vol.Schema({}))

    async def async_step_country_location(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Pick a location and radius to search the country's stations."""
        errors: dict[str, str] = {}
        placeholders = self._country_placeholders()
        suggested: dict[str, Any] | None = None
        provider = self._provider(self._country)
        if user_input is not None:
            try:
                found, nearest = await search_country_or_nearest(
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
                if nearest:
                    # Say how far off the search was, and move the map to the station
                    errors["base"] = "nearest_station"
                    placeholders |= nearest_placeholders(nearest)
                    suggested = around(nearest)
        # A country's search opens inside the country when the home location is outside it
        return self.async_show_form(
            step_id="country_location",
            data_schema=location_schema(self.hass, user_input, type(provider), suggested),
            errors=errors,
            description_placeholders=placeholders,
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
        provider = self._provider(source)
        subentries = await self._async_read_station_subentries(provider, source, found, errors)
        if subentries is None:
            return None
        unique_id = country_device_key(source)
        existing = self.hass.config_entries.async_entry_for_domain_unique_id(DOMAIN, unique_id)
        if existing is not None:
            self._add_subentries(existing, subentries)
            return self.async_abort(reason="stations_added")
        await self.async_set_unique_id(unique_id)
        return self.async_create_entry(
            title=provider.country_name,
            data={CONF_ENTRY_KIND: ENTRY_KIND_COUNTRY, CONF_SOURCE: source}
            | ({CONF_API_KEY: provider.api_key} if provider.needs_api_key else {}),
            subentries=subentries,
        )

    async def _async_read_station_subentries(
        self,
        provider: CountryProvider,
        source: str,
        found: list[Found],
        errors: dict[str, str],
    ) -> list[ConfigSubentryData] | None:
        """Read each found station. When one can't be read, fills errors and returns None."""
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
                    data={**data, CONF_SENSORS_VERSION: provider.sensors_version},
                    subentry_type=SUBENTRY_STATION,
                    title=station_title(item, data),
                    unique_id=station_unique_id(source, item.ref),
                )
            )
        return subentries

    def _add_subentries(self, entry: ConfigEntry, subentries: list[ConfigSubentryData]) -> None:
        for subentry in subentries:
            self.hass.config_entries.async_add_subentry(
                entry,
                ConfigSubentry(
                    data=MappingProxyType(dict(subentry["data"])),
                    subentry_type=subentry["subentry_type"],
                    title=subentry["title"],
                    unique_id=subentry.get("unique_id"),
                ),
            )

    async def async_step_anywhere(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Search every country the circle reaches, so a border isn't a problem."""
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
        # The map can't shade countries, so the step names the ones it can search
        countries = sorted(provider.country_name for provider in self._searchable_providers())
        placeholders = {
            "countries": ", ".join(countries),
            "country_map": await async_serve_country_map(self.hass),
        }
        return self._location_form("anywhere", user_input, errors, placeholders)

    def _searchable_providers(self) -> list[CountryProvider]:
        """Every country the map can search: one that needs a key only once it is set up."""
        providers = []
        for source, cls in COUNTRY_PROVIDERS.items():
            existing = self._existing_country_entry(source)
            if cls.needs_api_key and existing is None:
                continue
            providers.append(make_provider(self.hass, source, existing.data if existing else None))
        return providers

    async def _async_search_everywhere(self, location: dict[str, Any]) -> list[Found] | None:
        """The stations near a location in every country it can reach, closest first.

        A country that is down is skipped and logged. None means every country asked failed.
        """
        configured = self._async_configured_ids()
        providers = [p for p in self._searchable_providers() if reaches(type(p), location)]
        results = await asyncio.gather(
            *(search_country(provider, location, configured) for provider in providers),
            return_exceptions=True,
        )
        found: list[Found] = []
        failed = 0
        for provider, result in zip(providers, results, strict=True):
            if isinstance(result, WaterlevelError):
                _LOGGER.warning("Failed to search %s: %s", provider.country_name, result)
                failed += 1
            elif isinstance(result, BaseException):
                raise result
            else:
                found.extend(result)
        if providers and failed == len(providers):
            return None
        return sorted(found, key=lambda item: item.distance)

    async def async_step_anywhere_station(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Pick a station from any country, closest first."""
        errors: dict[str, str] = {}
        if user_input is not None:
            found = self._found[user_input[CONF_STATION]]
            result = await self._async_add_country_stations(found.country, [found], errors)
            if result is not None:
                return result
        return self.async_show_form(
            step_id="anywhere_station",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_STATION): SelectSelector(
                        SelectSelectorConfig(
                            options=[
                                SelectOptionDict(
                                    value=key,
                                    label=station_label(
                                        found,
                                        with_country=COUNTRY_PROVIDERS[found.country].country_name,
                                    ),
                                )
                                for key, found in self._found.items()
                            ],
                            mode=SelectSelectorMode.DROPDOWN,
                        )
                    ),
                }
            ),
            errors=errors,
        )

    async def async_step_river(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Pick a river, then load its stations."""
        errors: dict[str, str] = {}
        api = WaterlevelApi(async_get_clientsession(self.hass))
        if user_input is not None:
            group_id = user_input[CONF_GROUP]
            stations = await self._async_addable_river_stations(api, group_id, errors)
            if stations:
                self._selected_group = group_id
                self._stations = stations
                return await self.async_step_select_station()
        if not self._groups:
            try:
                self._groups = await api.groups()
            except WaterlevelError as err:
                _LOGGER.warning("Failed to fetch river list: %s", err)
            if not self._groups:
                # Nothing to pick from; the user can still type a station number.
                return self.async_abort(reason="cannot_load_rivers")
        return self.async_show_form(
            step_id="river", data_schema=self._river_schema(), errors=errors
        )

    async def _async_addable_river_stations(
        self, api: WaterlevelApi, group_id: str, errors: dict[str, str]
    ) -> dict[str, str]:
        """The river's stations that are not added yet. Fills errors when there are none."""
        try:
            stations = await api.group_stations(group_id)
        except WaterlevelError as err:
            _LOGGER.warning("Failed to fetch stations for river %s: %s", group_id, err)
            errors["base"] = "cannot_connect"
            return {}
        configured = self._async_configured_ids()
        addable = {
            sid: name
            for sid, name in stations.items()
            if station_unique_id(SOURCE_OPW, sid) not in configured
        }
        if not addable:
            errors[CONF_GROUP] = "no_stations"
        return addable

    def _river_schema(self) -> vol.Schema:
        return vol.Schema(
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
        """Add an Irish station by its number; on failure fill errors and return None."""
        if station_unique_id(SOURCE_OPW, station) in self._async_configured_ids():
            return self.async_abort(reason="already_configured")
        found = Found(SOURCE_OPW, station, name_hint or "", None, None)
        result = await self._async_add_country_stations(SOURCE_OPW, [found], errors)
        if errors.pop("base", None) == "station_no_data":
            errors[CONF_STATION] = "station_not_found"
        elif result is None:
            errors["base"] = "cannot_connect"
        return result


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

    async def _async_redetect(self) -> dict[str, str]:
        """Look for sensors again on every station of the country. Returns any error."""
        api = WaterlevelApi(async_get_clientsession(self.hass))
        for subentry in station_subentries(self.config_entry):
            try:
                _, available = await api.detect_station(subentry.data[CONF_STATION])
            except StationNotFound:
                return {"base": "station_not_found"}
            except WaterlevelError:
                return {"base": "cannot_connect"}
            # Saving the options reloads the country, which picks up any new sensors
            self.hass.config_entries.async_update_subentry(
                self.config_entry,
                subentry,
                data={**subentry.data, CONF_AVAILABLE_SENSORS: available},
            )
        return {}

    @staticmethod
    def _alert_stage_field(saved: Mapping[str, Any]) -> dict[vol.Marker, Any]:
        """The Flood Alert stage option, for a country whose terms allow flood alerts."""
        return {
            vol.Required(
                CONF_ALERT_STAGE, default=saved.get(CONF_ALERT_STAGE, DEFAULT_ALERT_STAGE)
            ): SelectSelector(
                SelectSelectorConfig(
                    options=[stage for stage in FLOOD_STAGES if stage != "normal"],
                    translation_key=CONF_ALERT_STAGE,
                    mode=SelectSelectorMode.LIST,
                )
            )
        }

    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            if user_input.get(CONF_REDETECT) and self._is_opw:
                errors = await self._async_redetect()
            if not errors:
                # Saving reloads the station, which picks up the settings and any new sensors
                return self.async_create_entry(data=self._options_from(user_input))
        return self.async_show_form(
            step_id="init",
            data_schema=self._init_schema(self.config_entry.options),
            errors=errors,
        )

    def _options_from(self, user_input: dict[str, Any]) -> dict[str, Any]:
        options: dict[str, Any] = {
            CONF_SCAN_INTERVAL: int(user_input[CONF_SCAN_INTERVAL]),
            CONF_STALE_HOURS: int(user_input[CONF_STALE_HOURS]),
        }
        if self._provider.supports_alerts:
            options[CONF_ALERT_STAGE] = user_input.get(CONF_ALERT_STAGE, DEFAULT_ALERT_STAGE)
        return options

    def _init_schema(self, saved: Mapping[str, Any]) -> vol.Schema:
        return vol.Schema(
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
                    default=saved.get(CONF_STALE_HOURS, self._provider.default_stale_hours),
                ): NumberSelector(
                    NumberSelectorConfig(
                        min=1,
                        max=72,
                        step=1,
                        unit_of_measurement="h",
                        mode=NumberSelectorMode.BOX,
                    )
                ),
                **(self._alert_stage_field(saved) if self._provider.supports_alerts else {}),
                **(
                    {vol.Optional(CONF_REDETECT, default=False): BooleanSelector()}
                    if self._is_opw
                    else {}
                ),
            }
        )
