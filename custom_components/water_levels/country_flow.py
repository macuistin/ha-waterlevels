"""The "Add station" flow of a country entry."""

from __future__ import annotations

import logging
from typing import Any

from homeassistant.config_entries import ConfigSubentryFlow, SubentryFlowResult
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

from .api import StationNotFound, WaterlevelError
from .const import (
    CONF_SENSORS_VERSION,
    CONF_SOURCE,
    CONF_STATION,
    CONF_STATION_NAME,
    DOMAIN,
    SOURCE_OPW,
)
from .country import (
    CountryProvider,
    Found,
    is_country_entry,
    make_provider,
    station_subentries,
)
from .search import (
    around,
    location_schema,
    nearest_placeholders,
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
        if not is_country_entry(entry):
            # A station that could not be moved under its country is still its own entry
            ids.add(
                station_unique_id(entry.data.get(CONF_SOURCE, SOURCE_OPW), entry.data[CONF_STATION])
            )
    return ids


def station_title(found: Found, data: dict[str, Any]) -> str:
    """A station's title in its country's list: its name, with its river when known."""
    # A station typed in by its number has no name until the source is asked
    name = found.name or data[CONF_STATION_NAME]
    return f"{name}, {found.river}" if found.river else name


class StationSubentryFlow(ConfigSubentryFlow):
    """Add a station to a country entry: search near a location, then pick one.

    The country's credentials (when it has any) are already stored in its entry, so this
    starts at the search.
    """

    def __init__(self) -> None:
        self._found: dict[str, Found] = {}

    def _provider(self) -> CountryProvider:
        # `handler` is (entry id, subentry type); `_get_entry()` only exists from 2025.4
        entry = self.hass.config_entries.async_get_known_entry(self.handler[0])
        return make_provider(self.hass, entry.data[CONF_SOURCE], entry.data)

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> SubentryFlowResult:
        """Pick a location and radius (the home location by default)."""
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
                errors["base"] = "country_unreachable"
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
        errors: dict[str, str] = {}
        provider = self._provider()
        if user_input is not None:
            found = self._found[user_input[CONF_STATION]]
            try:
                data = await provider.async_subentry_data(found)
            except StationNotFound:
                errors["base"] = "station_no_data"
            except WaterlevelError as err:
                _LOGGER.warning("Failed to read %s station %s: %s", provider.source, found.ref, err)
                errors["base"] = "country_unreachable"
            else:
                return self.async_create_entry(
                    title=station_title(found, data),
                    data={**data, CONF_SENSORS_VERSION: provider.sensors_version},
                    unique_id=station_unique_id(provider.source, found.ref),
                )
        return self.async_show_form(
            step_id="station",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_STATION): SelectSelector(
                        SelectSelectorConfig(
                            options=[
                                SelectOptionDict(value=key, label=station_label(found))
                                for key, found in self._found.items()
                            ],
                            mode=SelectSelectorMode.DROPDOWN,
                        )
                    ),
                }
            ),
            errors=errors,
            description_placeholders={"country": provider.country_name},
        )
