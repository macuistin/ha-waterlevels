"""Config flow: find stations on the map, whatever country they are in, and add them."""

from __future__ import annotations

from collections.abc import Mapping
import logging
from typing import Any

from homeassistant import config_entries
from homeassistant.config_entries import ConfigFlowResult, ConfigSubentryData
from homeassistant.const import CONF_API_KEY, CONF_LOCATION
from homeassistant.core import callback
from homeassistant.helpers.selector import (
    BooleanSelector,
    NumberSelector,
    NumberSelectorConfig,
    NumberSelectorMode,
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
    DEFAULT_ALERT_STAGE,
    DOMAIN,
    ENTRY_KIND_COUNTRY,
    ENTRY_KIND_SHARED,
    FLOOD_STAGES,
    MAX_SCAN_INTERVAL,
    SHARED_ENTRY_TITLE,
    SHARED_ENTRY_UNIQUE_ID,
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
from .country_flow import StationSubentryFlow, locked_country, searchable_providers
from .country_map import async_serve_country_map
from .migration import async_migrate_entries
from .providers import provider_for
from .search import MapSearch, async_search_map, failure_reason, location_schema, station_options
from .service_catalogue import async_get_catalogue
from .service_country import ServiceCountryProvider

_LOGGER = logging.getLogger(__name__)
CONF_STATIONS = "stations"
CONF_WITH_KEY = "with_key"


class WaterlevelConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Config flow: find stations on the map and add them."""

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
        # Where the user last searched, to search there again once a key is given
        self._location: dict[str, Any] = {}
        # The country in the circle that needs the user's own key, and the key typed for it
        self._locked: str = ""
        self._api_key: str = ""

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Search the map. The circle says which countries to ask, so nobody chooses one."""
        # Setting up the integration moves older entries into the shared one. A flow can start
        # before that, and must add to the same entry.
        await async_migrate_entries(self.hass)
        await async_get_catalogue(self.hass).async_refresh()
        if user_input is None:
            return await self._async_map()
        self._location = user_input[CONF_LOCATION]
        self._locked = locked_country(self.hass, self._location)
        return await self._async_search(searchable_providers(self.hass))

    async def _async_map(self, search: MapSearch | None = None) -> ConfigFlowResult:
        """The map, where the last search was, with why it gave nothing."""
        return self.async_show_form(
            step_id="user",
            data_schema=location_schema(
                self.hass, self._location, suggested=search.suggested if search else None
            ),
            errors=search.errors if search else {},
            description_placeholders={
                "country_map": await async_serve_country_map(self.hass),
                **(search.placeholders if search else {}),
            },
        )

    async def _async_search(self, providers: list[CountryProvider]) -> ConfigFlowResult:
        """Search where the user pointed, and go on to what was found there."""
        search = await async_search_map(self.hass, providers, self._location)
        if search.found:
            self._found = search.found
            return await self.async_step_stations()
        if self._locked and not self._api_key:
            return await self.async_step_country_credentials()
        return await self._async_map(search)

    async def async_step_stations(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Pick one or more of the stations found, closest first, each with its country."""
        errors: dict[str, str] = {}
        locked = COUNTRY_PROVIDERS[self._locked] if self._locked and not self._api_key else None
        placeholders = {"locked": locked.country_name if locked else ""}
        if user_input is not None:
            if user_input.get(CONF_WITH_KEY):
                return await self.async_step_country_credentials()
            try:
                return await self._async_add_stations(user_input.get(CONF_STATIONS, []))
            except StationRefused as refused:
                errors["base"] = refused.reason
                placeholders |= refused.placeholders
        fields: dict[vol.Marker, Any] = {
            vol.Optional(CONF_STATIONS, default=[]): SelectSelector(
                SelectSelectorConfig(
                    options=station_options(self._found),
                    multiple=True,
                    mode=SelectSelectorMode.DROPDOWN,
                )
            )
        }
        if locked:
            fields[vol.Optional(CONF_WITH_KEY, default=False)] = BooleanSelector()
        return self.async_show_form(
            step_id="stations",
            data_schema=vol.Schema(fields),
            errors=errors,
            description_placeholders=placeholders,
        )

    def _provider(self, source: str) -> CountryProvider:
        """A country's provider, with the key its entry holds or the one just typed."""
        existing = self.hass.config_entries.async_entry_for_domain_unique_id(
            DOMAIN, country_device_key(source)
        )
        data = existing.data if existing else {CONF_API_KEY: self._api_key}
        return make_provider(self.hass, source, data)

    async def async_step_country_credentials(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Ask for the API key of the country in the circle, test it, and search that country."""
        errors: dict[str, str] = {}
        provider = make_provider(self.hass, self._locked)
        if user_input is not None:
            provider.api_key = user_input[CONF_API_KEY].strip()
            error = await self._async_key_error(provider)
            if error is None:
                self._api_key = provider.api_key
                return await self._async_search([provider])
            errors["base"] = error
        return self.async_show_form(
            step_id="country_credentials",
            data_schema=self._key_schema(),
            errors=errors,
            description_placeholders={
                "country": provider.country_name,
                "publisher": provider.publisher,
                "key_url": provider.api_key_url,
            },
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

    async def _async_add_stations(self, picked: list[str]) -> ConfigFlowResult:
        """Add stations to the entries they belong in, creating one with its first stations.

        Raises StationRefused when one can't be added, and then none is.
        """
        found = [self._found[key] for key in picked]
        if not found:
            raise StationRefused("no_stations_selected")
        providers = {item.country: self._provider(item.country) for item in found}
        stations = await async_read_stations(self.hass, providers, found)
        new: list[ConfigSubentryData] = []
        for station in stations:
            entry = async_entry_for(self.hass, providers[station["data"][CONF_SOURCE]])
            if entry is None:
                new.append(station)
            else:
                async_add_to_entry(self.hass, entry, station)
        if not new:
            return self.async_abort(reason="stations_added")
        # They all go in one entry: a country with the user's key is searched by itself until it
        # has one
        return await self._async_create_entry(providers[new[0]["data"][CONF_SOURCE]], new)

    async def _async_create_entry(
        self, provider: CountryProvider, stations: list[ConfigSubentryData]
    ) -> ConfigFlowResult:
        if not provider.needs_api_key:
            await self.async_set_unique_id(SHARED_ENTRY_UNIQUE_ID)
            return self.async_create_entry(
                title=SHARED_ENTRY_TITLE,
                data={CONF_ENTRY_KIND: ENTRY_KIND_SHARED},
                subentries=stations,
            )
        await self.async_set_unique_id(country_device_key(provider.source))
        return self.async_create_entry(
            title=provider.country_name,
            data={
                CONF_ENTRY_KIND: ENTRY_KIND_COUNTRY,
                CONF_SOURCE: provider.source,
                CONF_API_KEY: provider.api_key,
            },
            subentries=stations,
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
