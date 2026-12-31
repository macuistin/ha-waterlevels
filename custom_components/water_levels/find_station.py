"""The steps that find stations, which first setup and **Add station** share.

Three ways lead to the same list: the gauges nearest to the home, a river's or a place's name,
and a circle on the map. `StationFinder` does the looking and says what each step shows; the two
flows only show it, because each kind of flow has its own way to finish.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from homeassistant.const import CONF_COUNTRY, CONF_LOCATION, CONF_NAME, CONF_RADIUS
from homeassistant.core import HomeAssistant
from homeassistant.helpers.selector import (
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
    TextSelector,
)

# Home Assistant 2026.10 replaced voluptuous with probatio, which has the same API.
try:
    import probatio as vol
except ImportError:  # pragma: no cover - Home Assistant before 2026.10
    import voluptuous as vol  # type: ignore[no-redef]

from .add_station import StationRefused, async_read_stations
from .const import CONF_STATIONS
from .country import COUNTRY_PROVIDERS, CountryProvider, Found, make_provider
from .name_search import async_search_names, country_options, home_countries
from .search import (
    MapSearch,
    async_search_map,
    async_sensor_names,
    found_by_key,
    location_schema,
    start_location,
    station_options,
)
from .service_catalogue import async_get_catalogue
from .stations import Station

STEP_NEARBY = "nearby"
STEP_NAME = "name"
STEP_MAP = "map"
STEP_STATIONS = "stations"
# The stations the linked account follows (`account_steps.py`)
STEP_COPY_STATIONS = "copy_stations"
# The ways to find a station, in the order the first step offers them
WAYS_TO_FIND = [STEP_NEARBY, STEP_NAME, STEP_MAP]
# How many of the nearest gauges are offered, and how far from home they are looked for
NEAREST_OFFERED = 10
NEARBY_REACHES = (25_000, 100_000, 300_000)  # metres
# A longer list is ticked from a dropdown that can be searched
MAX_TICK_LIST = 10


@dataclass(frozen=True)
class Form:
    """A step to show: its form, and what its texts say."""

    step_id: str
    data_schema: vol.Schema
    errors: dict[str, str] = field(default_factory=dict)
    description_placeholders: dict[str, str] = field(default_factory=dict)

    def shown(self) -> dict[str, Any]:
        """The arguments of a flow's `async_show_form`."""
        return {
            "step_id": self.step_id,
            "data_schema": self.data_schema,
            "errors": self.errors,
            "description_placeholders": self.description_placeholders,
        }


class StationFinder:
    """Finds stations for a flow. A search step gives a form to show, or None once it found some."""

    def __init__(self, hass: HomeAssistant) -> None:
        self.hass = hass
        self._found: dict[str, Found] = {}
        # What the form of followed stations opened with, to show it again when one is refused
        self._ticked: list[str] = []
        self._counts: dict[str, str] = {}

    async def async_know_countries(self) -> None:
        """Learn which countries there are, before any step names or searches them."""
        await async_get_catalogue(self.hass).async_refresh()

    async def async_nearby(self) -> Form | None:
        """The gauges nearest to the home, looking further until there are some."""
        search = MapSearch()
        for reach in NEARBY_REACHES:
            home = {**start_location(self.hass), CONF_RADIUS: reach}
            search = await async_search_map(self.hass, self._every_provider(), home)
            # A home may have many rain gauges closer than any river
            if in_water := [each for each in search.found.values() if not each.away_from_water]:
                nearest = in_water[:NEAREST_OFFERED]
                self._found = found_by_key(nearest, NEAREST_OFFERED)
                return None
        # With no river in reach, what else is measured there is still worth offering
        return self._found_or(search, self._map_form({}, search))

    async def async_named(self, user_input: dict[str, Any] | None) -> Form | None:
        """The stations with a name, in the countries chosen."""
        if user_input is None:
            return self._name_form("", home_countries(self.hass), MapSearch())
        name, countries = user_input[CONF_NAME], user_input.get(CONF_COUNTRY, [])
        if not name.strip() or not countries:
            return self._name_form(name, countries, MapSearch(errors={"base": "name_needed"}))
        search = await async_search_names(self.hass, countries, name)
        return self._found_or(search, self._name_form(name, countries, search))

    async def async_on_map(self, user_input: dict[str, Any] | None) -> Form | None:
        """The stations in a circle on the map, of every country it reaches."""
        if user_input is None:
            return self._map_form({}, MapSearch())
        location = user_input[CONF_LOCATION]
        search = await async_search_map(self.hass, self._every_provider(), location)
        return self._found_or(search, self._map_form(location, search))

    async def async_stations_form(self, refused: StationRefused | None = None) -> Form:
        """The stations found, to tick."""
        return await self._async_tick_form(STEP_STATIONS, [], {}, refused)

    async def async_followed_form(
        self,
        followed: list[Found] | None = None,
        room: int = 0,
        counts: dict[str, str] | None = None,
        refused: StationRefused | None = None,
    ) -> Form:
        """The followed stations, in the account's order, as many ticked as there is room for."""
        if followed is not None:
            self._found = {f"{item.country}:{item.ref}": item for item in followed}
            self._ticked = list(self._found)[:room]
            self._counts = counts or {}
        return await self._async_tick_form(STEP_COPY_STATIONS, self._ticked, self._counts, refused)

    async def _async_tick_form(
        self,
        step_id: str,
        ticked: list[str],
        placeholders: dict[str, str],
        refused: StationRefused | None,
    ) -> Form:
        mode = (
            SelectSelectorMode.LIST
            if len(self._found) <= MAX_TICK_LIST
            else SelectSelectorMode.DROPDOWN
        )
        options = station_options(self._found, await async_sensor_names(self.hass))
        stations = SelectSelector(SelectSelectorConfig(options=options, multiple=True, mode=mode))
        return Form(
            step_id,
            vol.Schema({vol.Optional(CONF_STATIONS, default=ticked): stations}),
            {"base": refused.reason} if refused else {},
            {**placeholders, **(refused.placeholders if refused else {})},
        )

    async def async_read(self, user_input: dict[str, Any]) -> list[Station]:
        """The stations ticked, each read once, ready to add. Raises StationRefused."""
        found = [self._found[key] for key in user_input.get(CONF_STATIONS, [])]
        if not found:
            raise StationRefused("no_stations_selected")
        providers = {item.country: make_provider(self.hass, item.country) for item in found}
        return await async_read_stations(self.hass, providers, found)

    def _every_provider(self) -> list[CountryProvider]:
        return [make_provider(self.hass, source) for source in COUNTRY_PROVIDERS]

    def _found_or(self, search: MapSearch, form: Form) -> Form | None:
        """Keep what a search found, or give the form that says why it found nothing."""
        if not search.found:
            return form
        self._found = search.found
        return None

    def _map_form(self, location: dict[str, Any], search: MapSearch) -> Form:
        return Form(
            STEP_MAP,
            location_schema(self.hass, location, suggested=search.suggested),
            search.errors,
            search.placeholders,
        )

    def _name_form(self, name: str, countries: list[str], search: MapSearch) -> Form:
        schema = vol.Schema(
            {
                vol.Required(CONF_NAME, default=name): TextSelector(),
                vol.Optional(CONF_COUNTRY, default=countries): SelectSelector(
                    SelectSelectorConfig(
                        options=country_options(),
                        multiple=True,
                        mode=SelectSelectorMode.DROPDOWN,
                    )
                ),
            }
        )
        return Form(STEP_NAME, schema, search.errors, search.placeholders)
