"""The **Add station** flow of the entry: find stations, tick some, and add them."""

from __future__ import annotations

from typing import Any

from homeassistant.config_entries import ConfigSubentryFlow, SubentryFlowResult

from .add_station import StationRefused, async_add_to_entry
from .find_station import WAYS_TO_FIND, Form, StationFinder


class StationSubentryFlow(ConfigSubentryFlow):
    """Add stations to the entry, found near home, by name or on the map."""

    def __init__(self) -> None:
        self._finder: StationFinder | None = None

    @property
    def _stations(self) -> StationFinder:
        # `hass` is only set once the flow has started
        if self._finder is None:
            self._finder = StationFinder(self.hass)
        return self._finder

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> SubentryFlowResult:
        """Choose how to find a station."""
        await self._stations.async_know_countries()
        return self.async_show_menu(step_id="user", menu_options=WAYS_TO_FIND)

    async def async_step_nearby(
        self, user_input: dict[str, Any] | None = None
    ) -> SubentryFlowResult:
        return await self._async_show(await self._stations.async_nearby())

    async def async_step_name(self, user_input: dict[str, Any] | None = None) -> SubentryFlowResult:
        return await self._async_show(await self._stations.async_named(user_input))

    async def async_step_map(self, user_input: dict[str, Any] | None = None) -> SubentryFlowResult:
        return await self._async_show(await self._stations.async_on_map(user_input))

    async def _async_show(self, form: Form | None) -> SubentryFlowResult:
        """Show a search step again, or the stations once it found some."""
        if form is None:
            return await self.async_step_stations()
        return self.async_show_form(**form.shown())

    async def async_step_stations(
        self, user_input: dict[str, Any] | None = None
    ) -> SubentryFlowResult:
        """Tick one or more of the stations found, and add them."""
        if user_input is None:
            return self.async_show_form(**self._stations.stations_form().shown())
        try:
            *others, last = await self._stations.async_read(user_input)
        except StationRefused as refused:
            return self.async_show_form(**self._stations.stations_form(refused).shown())
        # A flow like this one finishes with one station, so the others are added first
        entry = self.hass.config_entries.async_get_known_entry(self.handler[0])
        for station in others:
            async_add_to_entry(self.hass, entry, station)
        return self.async_create_entry(
            title=last["title"], data=last["data"], unique_id=last.get("unique_id")
        )
