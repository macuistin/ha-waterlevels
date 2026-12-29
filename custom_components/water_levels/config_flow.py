"""Config flow: find the first stations, whatever country they are in."""

from __future__ import annotations

from typing import Any

from homeassistant import config_entries
from homeassistant.config_entries import ConfigFlowResult
from homeassistant.core import callback

from .const import (
    CONF_ENTRY_KIND,
    CONF_HELD_STATIONS,
    CONF_KEPT_STATIONS,
    DOMAIN,
    ENTRY_KIND_SHARED,
    SHARED_ENTRY_TITLE,
    SHARED_ENTRY_UNIQUE_ID,
)
from .country_map import async_serve_country_map
from .find_station import WAYS_TO_FIND
from .find_station_steps import FindStationSteps
from .options_flow import WaterlevelOptionsFlow
from .stations import Station, held


class WaterlevelConfigFlow(FindStationSteps, config_entries.ConfigFlow, domain=DOMAIN):
    """Config flow: find the first stations and create the one entry with them."""

    VERSION = 1

    @staticmethod
    @callback
    def async_get_options_flow(
        config_entry: config_entries.ConfigEntry,
    ) -> WaterlevelOptionsFlow:
        return WaterlevelOptionsFlow()

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Choose how to find the first stations. Nobody chooses a country."""
        await self._stations.async_know_countries()
        return self.async_show_menu(
            step_id="user",
            menu_options=WAYS_TO_FIND,
            description_placeholders={"country_map": await async_serve_country_map(self.hass)},
        )

    async def _async_finish(self, stations: list[Station]) -> ConfigFlowResult:
        """Create the entry with the stations."""
        await self.async_set_unique_id(SHARED_ENTRY_UNIQUE_ID)
        return self.async_create_entry(
            title=SHARED_ENTRY_TITLE,
            data={
                CONF_ENTRY_KIND: ENTRY_KIND_SHARED,
                CONF_HELD_STATIONS: held(stations),
                # A new home has none from before the limit
                CONF_KEPT_STATIONS: 0,
            },
        )
