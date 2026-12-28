"""Config flow: find the first stations, whatever country they are in."""

from __future__ import annotations

from typing import Any

from homeassistant import config_entries
from homeassistant.config_entries import ConfigFlowResult
from homeassistant.core import callback

from .add_station import StationRefused
from .const import (
    CONF_ENTRY_KIND,
    DOMAIN,
    ENTRY_KIND_SHARED,
    SHARED_ENTRY_TITLE,
    SHARED_ENTRY_UNIQUE_ID,
    SUBENTRY_STATION,
)
from .country import is_shared_entry
from .country_flow import StationSubentryFlow
from .country_map import async_serve_country_map
from .find_station import WAYS_TO_FIND, Form, StationFinder
from .options_flow import WaterlevelOptionsFlow


class WaterlevelConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Config flow: find the first stations and create the one entry with them."""

    VERSION = 1

    @classmethod
    @callback
    def async_get_supported_subentry_types(
        cls, config_entry: config_entries.ConfigEntry
    ) -> dict[str, type[config_entries.ConfigSubentryFlow]]:
        """The shared entry takes more stations; one left from an earlier version takes none."""
        if is_shared_entry(config_entry):
            return {SUBENTRY_STATION: StationSubentryFlow}
        return {}

    @staticmethod
    @callback
    def async_get_options_flow(
        config_entry: config_entries.ConfigEntry,
    ) -> WaterlevelOptionsFlow:
        return WaterlevelOptionsFlow()

    def __init__(self) -> None:
        self._finder: StationFinder | None = None

    @property
    def _stations(self) -> StationFinder:
        # `hass` is only set once the flow has started
        if self._finder is None:
            self._finder = StationFinder(self.hass)
        return self._finder

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Choose how to find the first stations. Nobody chooses a country."""
        await self._stations.async_know_countries()
        return self.async_show_menu(
            step_id="user",
            menu_options=WAYS_TO_FIND,
            description_placeholders={"country_map": await async_serve_country_map(self.hass)},
        )

    async def async_step_nearby(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        return await self._async_show(await self._stations.async_nearby())

    async def async_step_name(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        return await self._async_show(await self._stations.async_named(user_input))

    async def async_step_map(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        return await self._async_show(await self._stations.async_on_map(user_input))

    async def _async_show(self, form: Form | None) -> ConfigFlowResult:
        """Show a search step again, or the stations once it found some."""
        if form is None:
            return await self.async_step_stations()
        return self.async_show_form(**form.shown())

    async def async_step_stations(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Tick one or more of the stations found, and create the entry with them."""
        if user_input is None:
            return self.async_show_form(**self._stations.stations_form().shown())
        try:
            stations = await self._stations.async_read(user_input)
        except StationRefused as refused:
            return self.async_show_form(**self._stations.stations_form(refused).shown())
        await self.async_set_unique_id(SHARED_ENTRY_UNIQUE_ID)
        return self.async_create_entry(
            title=SHARED_ENTRY_TITLE, data={CONF_ENTRY_KIND: ENTRY_KIND_SHARED}, subentries=stations
        )
