"""Config flow for Water Levels: add a country's first station, or a station to a country.

A config entry is a country and each station is a subentry of it. The steps that find a
station are shared by the config flow (the integration's Add button) and the subentry
flow (a country's Add station button).
"""

from __future__ import annotations

from abc import abstractmethod
from collections.abc import Callable, Iterable
import logging
import re
from types import MappingProxyType
from typing import Any

from homeassistant.config_entries import (
    ConfigEntry,
    ConfigFlow,
    ConfigFlowContext,
    ConfigFlowResult,
    ConfigSubentry,
    ConfigSubentryFlow,
    OptionsFlow,
    SubentryFlowContext,
    SubentryFlowResult,
)
from homeassistant.const import CONF_LOCATION, CONF_RADIUS
from homeassistant.core import callback
from homeassistant.data_entry_flow import FlowContext, FlowHandler, FlowResult
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.selector import (
    BooleanSelector,
    LocationSelector,
    LocationSelectorConfig,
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

from .api import StationNotFound, WaterlevelApi, WaterlevelError
from .const import (
    CONF_ALERT_STAGE,
    CONF_AVAILABLE_SENSORS,
    CONF_LATITUDE,
    CONF_LONGITUDE,
    CONF_REDETECT,
    CONF_SCAN_INTERVAL,
    CONF_SOURCE,
    CONF_STALE_HOURS,
    CONF_STATION,
    CONF_STATION_NAME,
    DEFAULT_ALERT_STAGE,
    DEFAULT_STALE_HOURS,
    DOMAIN,
    ENTRY_VERSION,
    FLOOD_STAGES,
    GROUP_LIST_URL,
    SOURCE_EA,
    SOURCE_OPW,
    SOURCE_SEPA,
    SUBENTRY_STATION,
)
from .coordinator import StationCoordinator
from .migration import async_migrate_station_entries
from .providers import (
    COUNTRY_NAMES,
    configured_stations,
    country_entry,
    country_unique_id,
    device_key,
    provider_for,
)
from .search import (
    COUNTRIES,
    Found,
    StationSilent,
    label_with_country,
    search,
    station_label,
)

_LOGGER = logging.getLogger(__name__)
CONF_GROUP = "group"
DEFAULT_NEARBY_RADIUS = 15000  # metres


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


class StationSteps[ContextT: FlowContext, ResultT: FlowResult[Any, Any]](
    FlowHandler[ContextT, ResultT]
):
    """The steps that find a station and read it, shared by both flows.

    A flow says what happens to the station that was found in `_async_finish`.
    """

    def __init__(self) -> None:
        self._groups: dict[str, str] = {}
        self._selected_group: str | None = None
        self._stations: dict[str, str] = {}
        self._found: dict[str, Found] = {}
        # Whether the stations found are from more than one country
        self._mixed = False

    @abstractmethod
    async def _async_finish(self, source: str, data: dict[str, Any]) -> ResultT:
        """Add the station that was found and read, and end the flow."""

    async def async_step_ireland(self, user_input: dict[str, Any] | None = None) -> ResultT:
        """Ask how to find an Irish station: nearby, by river or by station number.

        England and Scotland can only search near a location, so they go straight to it.
        """
        return self.async_show_menu(
            step_id="ireland", menu_options=["nearby", "river", "station_number"]
        )

    def _location_form(
        self, step_id: str, user_input: dict[str, Any] | None, errors: dict[str, str]
    ) -> ResultT:
        """The location and radius form every search step shows (the home location by default)."""
        default = (user_input or {}).get(CONF_LOCATION) or {
            CONF_LATITUDE: self.hass.config.latitude,
            CONF_LONGITUDE: self.hass.config.longitude,
            CONF_RADIUS: DEFAULT_NEARBY_RADIUS,
        }
        return self.async_show_form(
            step_id=step_id,
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_LOCATION, default=default): LocationSelector(
                        LocationSelectorConfig(radius=True)
                    ),
                }
            ),
            errors=errors,
        )

    async def _async_search_step(
        self, step_id: str, sources: Iterable[str], user_input: dict[str, Any] | None
    ) -> ResultT:
        """Ask for a location, search these countries around it, then go on to pick a station.

        Each country's search step has its own id, so its description can say who publishes
        the data and what limits apply.
        """
        errors: dict[str, str] = {}
        sources = list(sources)
        if user_input is not None:
            found, all_down = await search(
                self.hass, sources, user_input[CONF_LOCATION], configured_stations(self.hass)
            )
            if all_down:
                errors["base"] = (
                    COUNTRIES[sources[0]].unreachable
                    if len(sources) == 1
                    else "anywhere_unreachable"
                )
            elif found:
                self._found = {f"{item.source}:{item.ref}": item for item in found}
                self._mixed = len({item.source for item in found}) > 1
                return await self.async_step_pick()
            else:
                errors["base"] = "no_nearby_stations"
        return self._location_form(step_id, user_input, errors)

    async def async_step_nearby(self, user_input: dict[str, Any] | None = None) -> ResultT:
        """Pick a location and radius to look for stations in Ireland."""
        return await self._async_search_step("nearby", [SOURCE_OPW], user_input)

    async def async_step_england(self, user_input: dict[str, Any] | None = None) -> ResultT:
        """Pick a location and radius to look for Environment Agency stations in England."""
        return await self._async_search_step("england", [SOURCE_EA], user_input)

    async def async_step_scotland(self, user_input: dict[str, Any] | None = None) -> ResultT:
        """Pick a location and radius to look for SEPA stations in Scotland."""
        return await self._async_search_step("scotland", [SOURCE_SEPA], user_input)

    async def async_step_pick(self, user_input: dict[str, Any] | None = None) -> ResultT:
        """Pick one of the stations a search found, closest first."""
        errors: dict[str, str] = {}
        if user_input is not None:
            result = await self._async_add(self._found[user_input[CONF_STATION]], errors)
            if result is not None:
                return result
        label: Callable[[Found], str] = label_with_country if self._mixed else station_label
        return self.async_show_form(
            step_id="pick",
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

    async def async_step_river(self, user_input: dict[str, Any] | None = None) -> ResultT:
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
                configured = configured_stations(self.hass)
                stations = {sid: name for sid, name in stations.items() if sid not in configured}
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

    async def async_step_select_station(self, user_input: dict[str, Any] | None = None) -> ResultT:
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

    async def async_step_station_number(self, user_input: dict[str, Any] | None = None) -> ResultT:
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
    ) -> ResultT | None:
        """Read an Irish station by its number and add it; on failure fill errors."""
        return await self._async_add(
            Found(SOURCE_OPW, station, name_hint or "", None, None), errors
        )

    async def _async_add(self, found: Found, errors: dict[str, str]) -> ResultT | None:
        """Read the station and add it; on failure fill errors and return None."""
        if device_key(found.source, found.ref) in configured_stations(self.hass):
            return self.async_abort(reason="already_configured")
        country = COUNTRIES[found.source]
        try:
            data = await country.probe(self.hass, found)
        except StationNotFound:
            errors[CONF_STATION] = country.not_found
        except StationSilent:
            errors[CONF_STATION] = "england_station_silent"
        except WaterlevelError:
            errors["base"] = country.unreachable
        except Exception:
            _LOGGER.exception("Unexpected error adding station %s", found.ref)
            errors["base"] = "unknown"
        else:
            return await self._async_finish(found.source, data)
        return None


class WaterlevelConfigFlow(
    StationSteps[ConfigFlowContext, ConfigFlowResult], ConfigFlow, domain=DOMAIN
):
    """The integration's Add button: find a station anywhere, or choose a country first.

    The station joins its country's entry. The country's entry is created with the
    country's first station.
    """

    VERSION = ENTRY_VERSION

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> WaterlevelOptionsFlow:
        return WaterlevelOptionsFlow()

    @classmethod
    @callback
    def async_get_supported_subentry_types(
        cls, config_entry: ConfigEntry
    ) -> dict[str, type[ConfigSubentryFlow]]:
        return {SUBENTRY_STATION: StationSubentryFlow}

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Start at the map, or choose a country first."""
        # Stations from before version 2 are moved when the integration loads. It may not
        # have loaded yet (every entry disabled), and the flow must know what is added.
        await async_migrate_station_entries(self.hass)
        return self.async_show_menu(step_id="user", menu_options=["anywhere", "country"])

    async def async_step_country(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Ask which country the station is in."""
        return self.async_show_menu(
            step_id="country", menu_options=["ireland", "england", "scotland"]
        )

    async def async_step_anywhere(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Search every country the location reaches, so a border isn't a problem."""
        return await self._async_search_step("anywhere", COUNTRIES, user_input)

    async def _async_finish(self, source: str, data: dict[str, Any]) -> ConfigFlowResult:
        title = data[CONF_STATION_NAME]
        key = device_key(source, data[CONF_STATION])
        if (country := country_entry(self.hass, source)) is not None:
            # The country's update listener reloads it with the new station
            self.hass.config_entries.async_add_subentry(
                country,
                ConfigSubentry(
                    data=MappingProxyType(data),
                    subentry_type=SUBENTRY_STATION,
                    title=title,
                    unique_id=key,
                ),
            )
            return self.async_abort(
                reason="station_added",
                description_placeholders={"station": title, "country": country.title},
            )
        await self.async_set_unique_id(country_unique_id(source))
        self._abort_if_unique_id_configured()
        return self.async_create_entry(
            title=COUNTRY_NAMES[source],
            data={CONF_SOURCE: source},
            subentries=[
                {
                    "data": data,
                    "subentry_type": SUBENTRY_STATION,
                    "title": title,
                    "unique_id": key,
                }
            ],
        )


class StationSubentryFlow(
    StationSteps[SubentryFlowContext, SubentryFlowResult], ConfigSubentryFlow
):
    """A country's Add station button, and a station's settings."""

    @property
    def _source(self) -> str:
        source: str = self._get_entry().data.get(CONF_SOURCE) or SOURCE_OPW
        return source

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> SubentryFlowResult:
        """Go to the country's own way of finding a station."""
        if self._source == SOURCE_EA:
            return await self.async_step_england()
        if self._source == SOURCE_SEPA:
            return await self.async_step_scotland()
        return await self.async_step_ireland()

    async def _async_finish(self, source: str, data: dict[str, Any]) -> SubentryFlowResult:
        return self.async_create_entry(
            title=data[CONF_STATION_NAME],
            data=data,
            unique_id=device_key(source, data[CONF_STATION]),
        )

    async def async_step_reconfigure(
        self, user_input: dict[str, Any] | None = None
    ) -> SubentryFlowResult:
        """Change when the station counts as stale and what turns its Flood Alert on."""
        entry = self._get_entry()
        subentry = self._get_reconfigure_subentry()
        redetect = provider_for(self._source).supports_redetect
        errors: dict[str, str] = {}
        if user_input is not None:
            data = {
                **subentry.data,
                CONF_STALE_HOURS: int(user_input[CONF_STALE_HOURS]),
                CONF_ALERT_STAGE: user_input.get(CONF_ALERT_STAGE, DEFAULT_ALERT_STAGE),
            }
            if user_input.get(CONF_REDETECT) and redetect:
                api = WaterlevelApi(async_get_clientsession(self.hass))
                try:
                    _, data[CONF_AVAILABLE_SENSORS] = await api.detect_station(
                        subentry.data[CONF_STATION]
                    )
                except StationNotFound:
                    errors["base"] = "station_not_found"
                except WaterlevelError:
                    errors["base"] = "cannot_connect"
            if not errors:
                # Sensors and settings in one update, so the country reloads once
                return self.async_update_and_abort(entry, subentry, data=data)
        saved = subentry.data
        return self.async_show_form(
            step_id="reconfigure",
            data_schema=vol.Schema(
                {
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
                        if redetect
                        else {}
                    ),
                }
            ),
            errors=errors,
            description_placeholders={"station": subentry.title},
        )


class WaterlevelOptionsFlow(OptionsFlow):
    """Change how often a country's stations update."""

    @property
    def _provider(self) -> type[StationCoordinator]:
        """The entry's source, which says its own update intervals."""
        return provider_for(self.config_entry.data.get(CONF_SOURCE))

    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        if user_input is not None:
            # Saving reloads the country, which picks up the interval
            return self.async_create_entry(
                data={CONF_SCAN_INTERVAL: int(user_input[CONF_SCAN_INTERVAL])}
            )
        return self.async_show_form(
            step_id="init",
            data_schema=vol.Schema(
                {
                    vol.Required(
                        CONF_SCAN_INTERVAL,
                        default=self.config_entry.options.get(
                            CONF_SCAN_INTERVAL, self._provider.default_scan_interval
                        ),
                    ): NumberSelector(
                        NumberSelectorConfig(
                            min=self._provider.min_scan_interval,
                            max=180,
                            step=5,
                            unit_of_measurement="min",
                            mode=NumberSelectorMode.BOX,
                        )
                    ),
                }
            ),
        )
