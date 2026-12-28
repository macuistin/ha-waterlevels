"""The "Add station" flow of an entry, and what it shares with the first setup."""

from __future__ import annotations

import logging
from typing import Any

from homeassistant.config_entries import ConfigEntry, ConfigSubentryFlow, SubentryFlowResult
from homeassistant.const import CONF_LOCATION
from homeassistant.core import HomeAssistant
from homeassistant.helpers.selector import (
    SelectOptionDict,
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
)

# Home Assistant 2026.10 replaced voluptuous with probatio, which has the same API.
try:
    import probatio as vol
except ImportError:  # pragma: no cover - Home Assistant before 2026.10
    import voluptuous as vol  # type: ignore[no-redef]

from .add_station import StationRefused, async_read_stations, failure_reason
from .api import WaterlevelError
from .const import (
    CONF_SOURCE,
    CONF_STATION,
    DOMAIN,
    SOURCE_OPW,
)
from .country import (
    COUNTRY_PROVIDERS,
    CountryProvider,
    Found,
    country_device_key,
    holds_stations,
    is_shared_entry,
    make_provider,
    station_subentries,
)
from .search import (
    around,
    location_schema,
    nearest_placeholders,
    search_countries,
    search_country_or_nearest,
    station_label,
    station_unique_id,
)

_LOGGER = logging.getLogger(__name__)


def async_configured_ids(hass: HomeAssistant) -> set[str | None]:
    """The unique ids of every station already added, as `station_unique_id` gives them."""
    ids: set[str | None] = set()
    for entry in hass.config_entries.async_entries(DOMAIN):
        ids.update(sub.unique_id for sub in station_subentries(entry))
        if not holds_stations(entry):
            # A station that could not be moved under its country is still its own entry
            ids.add(
                station_unique_id(entry.data.get(CONF_SOURCE, SOURCE_OPW), entry.data[CONF_STATION])
            )
    return ids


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


def station_schema(found: dict[str, Found], *, with_country: bool = False) -> vol.Schema:
    """The list of stations found, closest first, to pick one from."""
    options = [
        SelectOptionDict(
            value=key,
            label=station_label(
                item,
                with_country=COUNTRY_PROVIDERS[item.country].country_name if with_country else None,
            ),
        )
        for key, item in found.items()
    ]
    return vol.Schema(
        {
            vol.Required(CONF_STATION): SelectSelector(
                SelectSelectorConfig(options=options, mode=SelectSelectorMode.DROPDOWN)
            )
        }
    )


class StationSubentryFlow(ConfigSubentryFlow):
    """Add a station to an entry: search near a location, then pick one.

    The shared entry searches every country, and a country's own entry that country.
    """

    def __init__(self) -> None:
        self._found: dict[str, Found] = {}

    def _entry(self) -> ConfigEntry[Any]:
        # `handler` is (entry id, subentry type); `_get_entry()` only exists from 2025.4
        return self.hass.config_entries.async_get_known_entry(self.handler[0])

    def _provider(self) -> CountryProvider:
        entry = self._entry()
        return make_provider(self.hass, entry.data[CONF_SOURCE], entry.data)

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> SubentryFlowResult:
        """Pick a location and radius (the home location by default)."""
        if is_shared_entry(self._entry()):
            return await self.async_step_map()
        errors: dict[str, str] = {}
        provider = self._provider()
        placeholders = {"country": provider.country_name}
        suggested: dict[str, Any] | None = None
        if user_input is not None:
            try:
                found, nearest = await search_country_or_nearest(
                    provider, user_input[CONF_LOCATION], async_configured_ids(self.hass)
                )
            except WaterlevelError as err:
                _LOGGER.warning("Failed to search %s: %s", provider.country_name, err)
                errors["base"] = failure_reason(err)
            else:
                if found:
                    self._found = {item.ref: item for item in found}
                    return await self.async_step_station()
                errors["base"] = "no_nearby_stations"
                if nearest:
                    # Say how far off the search was, and move the map to the station
                    errors["base"] = "nearest_station"
                    placeholders |= nearest_placeholders(nearest)
                    suggested = around(nearest)
        return self.async_show_form(
            step_id="user",
            data_schema=location_schema(self.hass, user_input, type(provider), suggested),
            errors=errors,
            description_placeholders=placeholders,
        )

    async def async_step_station(
        self, user_input: dict[str, Any] | None = None
    ) -> SubentryFlowResult:
        """Pick one of the stations found, closest first."""
        return await self._async_pick("station", self._provider(), user_input)

    async def async_step_map(self, user_input: dict[str, Any] | None = None) -> SubentryFlowResult:
        """Search every country the circle reaches, so a border isn't a problem."""
        errors: dict[str, str] = {}
        if user_input is not None:
            try:
                found = await search_countries(
                    searchable_providers(self.hass),
                    user_input[CONF_LOCATION],
                    async_configured_ids(self.hass),
                )
            except WaterlevelError as err:
                errors["base"] = failure_reason(err)
            else:
                if found:
                    self._found = {f"{item.country}:{item.ref}": item for item in found}
                    return await self.async_step_map_station()
                errors["base"] = "no_nearby_stations"
        return self.async_show_form(
            step_id="map", data_schema=location_schema(self.hass, user_input), errors=errors
        )

    async def async_step_map_station(
        self, user_input: dict[str, Any] | None = None
    ) -> SubentryFlowResult:
        """Pick a station from any country, closest first."""
        provider = None
        if user_input is not None:
            provider = make_provider(self.hass, self._found[user_input[CONF_STATION]].country)
        return await self._async_pick("map_station", provider, user_input)

    async def _async_pick(
        self, step: str, provider: CountryProvider | None, user_input: dict[str, Any] | None
    ) -> SubentryFlowResult:
        """Show the stations found, and add the one picked."""
        errors: dict[str, str] = {}
        placeholders = {"country": provider.country_name} if provider else {}
        if provider is not None and user_input is not None:
            picked = self._found[user_input[CONF_STATION]]
            try:
                (station,) = await async_read_stations(self.hass, provider, [picked])
            except StationRefused as refused:
                errors["base"] = refused.reason
                placeholders |= refused.placeholders
            else:
                return self.async_create_entry(
                    title=station["title"],
                    data=station["data"],
                    unique_id=station.get("unique_id"),
                )
        return self.async_show_form(
            step_id=step,
            data_schema=station_schema(self._found, with_country=step == "map_station"),
            errors=errors,
            description_placeholders=placeholders,
        )
