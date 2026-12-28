"""The "Add station" flow of an entry, and what it shares with the first setup."""

from __future__ import annotations

from typing import Any

from homeassistant.config_entries import ConfigEntry, ConfigSubentryFlow, SubentryFlowResult
from homeassistant.const import CONF_LOCATION
from homeassistant.core import HomeAssistant
from homeassistant.helpers.selector import (
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
)

# Home Assistant 2026.10 replaced voluptuous with probatio, which has the same API.
try:
    import probatio as vol
except ImportError:  # pragma: no cover - Home Assistant before 2026.10
    import voluptuous as vol  # type: ignore[no-redef]

from .add_station import StationRefused, async_read_stations
from .const import CONF_SOURCE, CONF_STATION, DOMAIN
from .country import (
    COUNTRY_PROVIDERS,
    CountryProvider,
    Found,
    country_device_key,
    is_shared_entry,
    make_provider,
)
from .search import MapSearch, async_search_map, location_schema, station_options, touches
from .service_catalogue import async_get_catalogue


def searchable_providers(hass: HomeAssistant) -> list[CountryProvider]:
    """Every country the map can search: one that needs a key only once it is set up."""
    providers = []
    for source, provider in COUNTRY_PROVIDERS.items():
        entry = hass.config_entries.async_entry_for_domain_unique_id(
            DOMAIN, country_device_key(source)
        )
        if not provider.needs_api_key:
            providers.append(make_provider(hass, source))
        elif entry is not None:
            providers.append(make_provider(hass, source, entry.data))
    return providers


def locked_country(hass: HomeAssistant, location: dict[str, Any]) -> str:
    """The country in a search circle that needs a key the user hasn't given, or an empty text."""
    for source, provider in COUNTRY_PROVIDERS.items():
        if any(touches(area, location) for area in provider.key_areas):
            unique_id = country_device_key(source)
            if not hass.config_entries.async_entry_for_domain_unique_id(DOMAIN, unique_id):
                return source
    return ""


class StationSubentryFlow(ConfigSubentryFlow):
    """Add a station to an entry: search near a location, then pick one.

    The shared entry searches every country, and a country's own entry that country.
    """

    def __init__(self) -> None:
        self._found: dict[str, Found] = {}

    def _entry(self) -> ConfigEntry[Any]:
        # `handler` is (entry id, subentry type); `_get_entry()` only exists from 2025.4
        return self.hass.config_entries.async_get_known_entry(self.handler[0])

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> SubentryFlowResult:
        """Pick a location and radius (the home location by default)."""
        entry = self._entry()
        if is_shared_entry(entry):
            return await self.async_step_map()
        provider = make_provider(self.hass, entry.data[CONF_SOURCE], entry.data)
        return await self._async_search("user", [provider], user_input)

    async def async_step_map(self, user_input: dict[str, Any] | None = None) -> SubentryFlowResult:
        """Search every country the circle reaches, so a border isn't a problem."""
        await async_get_catalogue(self.hass).async_refresh()
        return await self._async_search("map", searchable_providers(self.hass), user_input)

    async def _async_search(
        self, step: str, providers: list[CountryProvider], user_input: dict[str, Any] | None
    ) -> SubentryFlowResult:
        location = (user_input or {}).get(CONF_LOCATION, {})
        search = MapSearch()
        if location:
            search = await async_search_map(self.hass, providers, location)
            if search.found:
                self._found = search.found
                return await self.async_step_station()
        only = providers[0] if step == "user" else None
        return self.async_show_form(
            step_id=step,
            data_schema=location_schema(
                self.hass, location, type(only) if only else None, search.suggested
            ),
            errors=search.errors,
            description_placeholders=search.placeholders
            | ({"country": only.country_name} if only else {}),
        )

    async def async_step_station(
        self, user_input: dict[str, Any] | None = None
    ) -> SubentryFlowResult:
        """Pick one of the stations found, closest first, and add it."""
        errors: dict[str, str] = {}
        placeholders: dict[str, str] = {}
        if user_input is not None:
            picked = self._found[user_input[CONF_STATION]]
            provider = make_provider(self.hass, picked.country, self._entry().data)
            try:
                (station,) = await async_read_stations(
                    self.hass, {picked.country: provider}, [picked]
                )
            except StationRefused as refused:
                errors["base"] = refused.reason
                placeholders = refused.placeholders
            else:
                return self.async_create_entry(
                    title=station["title"],
                    data=station["data"],
                    unique_id=station.get("unique_id"),
                )
        return self.async_show_form(
            step_id="station",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_STATION): SelectSelector(
                        SelectSelectorConfig(
                            options=station_options(self._found), mode=SelectSelectorMode.DROPDOWN
                        )
                    )
                }
            ),
            errors=errors,
            description_placeholders=placeholders,
        )
