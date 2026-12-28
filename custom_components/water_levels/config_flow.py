"""Config flow: find stations on the map, whatever country they are in, and add them."""

from __future__ import annotations

from collections.abc import Mapping
import logging
from typing import Any

from homeassistant import config_entries
from homeassistant.config_entries import ConfigFlowResult
from homeassistant.const import CONF_LOCATION
from homeassistant.core import callback
from homeassistant.helpers.selector import (
    BooleanSelector,
    NumberSelector,
    NumberSelectorConfig,
    NumberSelectorMode,
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
)

# Home Assistant 2026.10 replaced voluptuous with probatio, which has the same API.
try:
    import probatio as vol
except ImportError:  # pragma: no cover - Home Assistant before 2026.10
    import voluptuous as vol  # type: ignore[no-redef]

from .add_station import (
    StationRefused,
    async_add_to_entry,
    async_read_stations,
    async_shared_entry,
)
from .api import WaterlevelError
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
    ENTRY_KIND_SHARED,
    FLOOD_STAGES,
    MAX_SCAN_INTERVAL,
    SHARED_ENTRY_TITLE,
    SHARED_ENTRY_UNIQUE_ID,
    SOURCE_OPW,
    SUBENTRY_STATION,
)
from .coordinator import StationCoordinator
from .country import (
    COUNTRY_PROVIDERS,
    Found,
    holds_stations,
    is_shared_entry,
    make_provider,
    merge_sensors,
    station_subentries,
)
from .country_flow import StationSubentryFlow, searchable_providers
from .country_map import async_serve_country_map
from .migration import async_migrate_entries
from .search import MapSearch, async_search_map, failure_reason, location_schema, station_options
from .service_catalogue import async_get_catalogue
from .service_country import ServiceCountryProvider

_LOGGER = logging.getLogger(__name__)
CONF_STATIONS = "stations"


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
        # Where the user last searched
        self._location: dict[str, Any] = {}

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Search the map. The circle says which countries to ask, so nobody chooses one."""
        # Setting up the integration moves older entries into the shared one. A flow can start
        # before that, and must add to the same entry.
        await async_migrate_entries(self.hass)
        await async_get_catalogue(self.hass).async_refresh()
        if user_input is None:
            return await self._async_map()
        self._location = user_input[CONF_LOCATION]
        search = await async_search_map(self.hass, searchable_providers(self.hass), self._location)
        if search.found:
            self._found = search.found
            return await self.async_step_stations()
        return await self._async_map(search)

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

    async def async_step_stations(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Pick one or more of the stations found, closest first, each with its country."""
        errors: dict[str, str] = {}
        placeholders: dict[str, str] = {}
        if user_input is not None:
            try:
                return await self._async_add_stations(user_input.get(CONF_STATIONS, []))
            except StationRefused as refused:
                errors["base"] = refused.reason
                placeholders = refused.placeholders
        fields: dict[vol.Marker, Any] = {
            vol.Optional(CONF_STATIONS, default=[]): SelectSelector(
                SelectSelectorConfig(
                    options=station_options(self._found),
                    multiple=True,
                    mode=SelectSelectorMode.DROPDOWN,
                )
            )
        }
        return self.async_show_form(
            step_id="stations",
            data_schema=vol.Schema(fields),
            errors=errors,
            description_placeholders=placeholders,
        )

    async def _async_add_stations(self, picked: list[str]) -> ConfigFlowResult:
        """Add stations to the shared entry, creating it with its first stations.

        Raises StationRefused when one can't be added, and then none is.
        """
        found = [self._found[key] for key in picked]
        if not found:
            raise StationRefused("no_stations_selected")
        providers = {item.country: make_provider(self.hass, item.country) for item in found}
        stations = await async_read_stations(self.hass, providers, found)
        entry = async_shared_entry(self.hass)
        if entry is None:
            await self.async_set_unique_id(SHARED_ENTRY_UNIQUE_ID)
            return self.async_create_entry(
                title=SHARED_ENTRY_TITLE,
                data={CONF_ENTRY_KIND: ENTRY_KIND_SHARED},
                subentries=stations,
            )
        for station in stations:
            async_add_to_entry(self.hass, entry, station)
        return self.async_abort(reason="stations_added")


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
        country = self.config_entry.data.get(CONF_SOURCE, SOURCE_OPW)
        return COUNTRY_PROVIDERS[country].coordinator_class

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
