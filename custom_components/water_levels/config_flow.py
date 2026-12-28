"""Config flow: find stations on a map or by country, and add them under their country."""

from __future__ import annotations

from collections.abc import Mapping
import logging
import re
from typing import Any

from homeassistant import config_entries
from homeassistant.config_entries import ConfigFlowResult
from homeassistant.const import CONF_API_KEY, CONF_LOCATION
from homeassistant.core import callback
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

from .add_station import (
    StationRefused,
    async_add_to_entry,
    async_entry_for,
    async_read_stations,
    failure_reason,
)
from .api import WaterlevelAuthError, WaterlevelError
from .const import (
    CONF_ALERT_STAGE,
    CONF_ENTRY_KIND,
    CONF_KEPT_OPTIONS,
    CONF_REDETECT,
    CONF_SCAN_INTERVAL,
    CONF_SOURCE,
    CONF_STALE_HOURS,
    CONF_STATION,
    DEFAULT_ALERT_STAGE,
    DOMAIN,
    ENTRY_KIND_COUNTRY,
    ENTRY_KIND_SHARED,
    FLOOD_STAGES,
    GROUP_LIST_URL,
    MAX_SCAN_INTERVAL,
    SHARED_ENTRY_TITLE,
    SHARED_ENTRY_UNIQUE_ID,
    SOURCE_OPW,
    SUBENTRY_STATION,
)
from .coordinator import StationCoordinator
from .country import (
    COUNTRY_PROVIDERS,
    CountryProvider,
    Found,
    country_device_key,
    holds_stations,
    is_shared_entry,
    make_provider,
    merge_sensors,
    station_subentries,
)
from .country_flow import (
    StationSubentryFlow,
    async_configured_ids,
    searchable_providers,
    station_schema,
)
from .country_map import async_serve_country_map
from .migration import async_migrate_entries
from .providers import provider_for
from .search import (
    around,
    location_schema,
    nearest_placeholders,
    search_countries,
    search_country_or_nearest,
    station_label,
    station_unique_id,
)
from .service_api import ServiceFull
from .service_country import ServiceCountryProvider

_LOGGER = logging.getLogger(__name__)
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
        """An entry that holds stations takes more; a station entry takes none."""
        if holds_stations(config_entry):
            return {SUBENTRY_STATION: StationSubentryFlow}
        return {}

    @staticmethod
    @callback
    def async_get_options_flow(
        config_entry: config_entries.ConfigEntry,
    ) -> WaterlevelOptionsFlow:
        return WaterlevelOptionsFlow()

    def __init__(self) -> None:
        self._found: dict[str, Found] = {}
        # The country being searched, by source, and the API key typed for it if it needs one
        self._country: str = ""
        self._api_key: str = ""

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Start at the map, which needs no country, or pick a country first."""
        # Setting up the integration moves older entries into the shared one. A flow can start
        # before that, and must add to the same entry.
        await async_migrate_entries(self.hass)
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
        """Pick a country, to open the map inside it."""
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
        """Ask how to find an Irish station: on the map or by its number.

        waterlevel.ie shows the number on each station's page, so many people know theirs.
        """
        return self.async_show_menu(
            step_id="ireland", menu_options=["country_location", "station_number"]
        )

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
                errors["base"] = failure_reason(err)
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
        placeholders = self._country_placeholders()
        if user_input is not None:
            picked = [self._found[ref] for ref in user_input[CONF_STATIONS]]
            try:
                if not picked:
                    raise StationRefused("no_stations_selected")
                return await self._async_add_stations(self._country, picked)
            except StationRefused as refused:
                errors["base"] = refused.reason
                placeholders |= refused.placeholders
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
            description_placeholders=placeholders,
        )

    def _async_configured_ids(self) -> set[str | None]:
        """The unique ids of every station already added, as entries or as subentries."""
        return async_configured_ids(self.hass)

    async def _async_add_stations(self, source: str, found: list[Found]) -> ConfigFlowResult:
        """Add stations to the entry they belong in, creating it with the first ones.

        Raises StationRefused when one can't be added, and then none is.
        """
        provider = self._provider(source)
        stations = await async_read_stations(self.hass, provider, found)
        existing = async_entry_for(self.hass, provider)
        if existing is not None:
            async_add_to_entry(self.hass, existing, stations)
            return self.async_abort(reason="stations_added")
        if not provider.needs_api_key:
            await self.async_set_unique_id(SHARED_ENTRY_UNIQUE_ID)
            return self.async_create_entry(
                title=SHARED_ENTRY_TITLE,
                data={CONF_ENTRY_KIND: ENTRY_KIND_SHARED},
                subentries=stations,
            )
        await self.async_set_unique_id(country_device_key(source))
        return self.async_create_entry(
            title=provider.country_name,
            data={
                CONF_ENTRY_KIND: ENTRY_KIND_COUNTRY,
                CONF_SOURCE: source,
                CONF_API_KEY: provider.api_key,
            },
            subentries=stations,
        )

    async def async_step_anywhere(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Search every country the circle reaches, so a border isn't a problem."""
        errors: dict[str, str] = {}
        providers = searchable_providers(self.hass)
        if user_input is not None:
            try:
                found = await search_countries(
                    providers, user_input[CONF_LOCATION], self._async_configured_ids()
                )
            except WaterlevelError as err:
                full = isinstance(err, ServiceFull)
                errors["base"] = failure_reason(err) if full else "anywhere_unreachable"
            else:
                if found:
                    self._found = {f"{item.country}:{item.ref}": item for item in found}
                    return await self.async_step_anywhere_station()
                errors["base"] = "no_nearby_stations"
        # The map can't shade countries, so the step names the ones it can search
        placeholders = {
            "countries": ", ".join(sorted(provider.country_name for provider in providers)),
            "country_map": await async_serve_country_map(self.hass),
        }
        return self._location_form("anywhere", user_input, errors, placeholders)

    async def async_step_anywhere_station(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Pick a station from any country, closest first."""
        errors: dict[str, str] = {}
        placeholders: dict[str, str] = {}
        if user_input is not None:
            found = self._found[user_input[CONF_STATION]]
            try:
                return await self._async_add_stations(found.country, [found])
            except StationRefused as refused:
                errors["base"] = refused.reason
                placeholders = refused.placeholders
        return self.async_show_form(
            step_id="anywhere_station",
            data_schema=station_schema(self._found, with_country=True),
            errors=errors,
            description_placeholders=placeholders,
        )

    async def async_step_station_number(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Enter a station number (or paste a station URL) directly."""
        errors: dict[str, str] = {}
        placeholders = {"stations_url": GROUP_LIST_URL, "example": "14029"}
        if user_input is not None:
            station = normalize_station(user_input[CONF_STATION])
            if station_unique_id(SOURCE_OPW, station or "") in self._async_configured_ids():
                return self.async_abort(reason="already_configured")
            try:
                if station is None:
                    raise StationRefused("invalid_station")
                return await self._async_add_stations(
                    SOURCE_OPW, [Found(SOURCE_OPW, station, "", None, None)]
                )
            except StationRefused as refused:
                # A number the service doesn't list, or whose gauge is silent
                missing = refused.reason == "station_no_data"
                errors["base"] = "station_not_found" if missing else refused.reason
                placeholders |= refused.placeholders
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
            description_placeholders=placeholders,
        )


class WaterlevelOptionsFlow(config_entries.OptionsFlow):
    """Change how often a station updates and when it counts as stale."""

    @property
    def _is_shared(self) -> bool:
        return is_shared_entry(self.config_entry)

    @property
    def _reader(self) -> type[StationCoordinator]:
        """The entry's source, which says its own update intervals and options."""
        if self._is_shared:
            return StationCoordinator
        return provider_for(self.config_entry.data.get(CONF_SOURCE))

    async def _async_redetect(self) -> str | None:
        """Look for sensors again on every station the service reads. Returns any error."""
        for subentry in station_subentries(self.config_entry):
            provider = make_provider(self.hass, subentry.data[CONF_SOURCE])
            if not isinstance(provider, ServiceCountryProvider):
                continue
            try:
                fresh = await provider.async_redetect(subentry)
            except WaterlevelError as err:
                _LOGGER.warning("Failed to look again at %s: %s", subentry.title, err)
                return failure_reason(err)
            # Saving the options reloads the entry, which picks up any new sensors
            self.hass.config_entries.async_update_subentry(
                self.config_entry, subentry, data=merge_sensors(subentry.data, fresh or {})
            )
        return None

    def _forget_kept_options(self) -> None:
        """What was just saved is for every station, also those that kept their country's own."""
        for subentry in station_subentries(self.config_entry):
            if CONF_KEPT_OPTIONS in subentry.data:
                data = {k: v for k, v in subentry.data.items() if k != CONF_KEPT_OPTIONS}
                self.hass.config_entries.async_update_subentry(
                    self.config_entry, subentry, data=data
                )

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
            options: dict[str, Any] = {
                CONF_SCAN_INTERVAL: int(user_input[CONF_SCAN_INTERVAL]),
                CONF_STALE_HOURS: int(user_input[CONF_STALE_HOURS]),
            }
            if self._reader.supports_alerts:
                options[CONF_ALERT_STAGE] = user_input.get(CONF_ALERT_STAGE, DEFAULT_ALERT_STAGE)
            if user_input.get(CONF_REDETECT) and (error := await self._async_redetect()):
                errors["base"] = error
            else:
                self._forget_kept_options()
                # Saving reloads the station, which picks up the settings and any new sensors
                return self.async_create_entry(data=options)
        saved = self.config_entry.options
        return self.async_show_form(
            step_id="init",
            data_schema=vol.Schema(
                {
                    vol.Required(
                        CONF_SCAN_INTERVAL,
                        default=saved.get(CONF_SCAN_INTERVAL, self._reader.default_scan_interval),
                    ): NumberSelector(
                        NumberSelectorConfig(
                            min=self._reader.min_scan_interval,
                            max=MAX_SCAN_INTERVAL,
                            step=5,
                            unit_of_measurement="min",
                            mode=NumberSelectorMode.BOX,
                        )
                    ),
                    vol.Required(
                        CONF_STALE_HOURS,
                        default=saved.get(CONF_STALE_HOURS, self._reader.default_stale_hours),
                    ): NumberSelector(
                        NumberSelectorConfig(
                            min=1,
                            max=72,
                            step=1,
                            unit_of_measurement="h",
                            mode=NumberSelectorMode.BOX,
                        )
                    ),
                    **(self._alert_stage_field(saved) if self._reader.supports_alerts else {}),
                    **(
                        {vol.Optional(CONF_REDETECT, default=False): BooleanSelector()}
                        if self._is_shared
                        else {}
                    ),
                }
            ),
            errors=errors,
        )
