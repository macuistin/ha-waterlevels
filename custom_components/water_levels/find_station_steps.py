"""The steps of a flow that find stations, the same in first setup and in **Configure**."""

from __future__ import annotations

from typing import Any

from homeassistant.config_entries import ConfigEntryBaseFlow, ConfigFlowResult

from .add_station import StationRefused
from .find_station import Form, StationFinder
from .stations import Station


class FindStationSteps(ConfigEntryBaseFlow):
    """Shows what a `StationFinder` finds. Each kind of flow says what becomes of the stations."""

    _finder: StationFinder | None = None

    @property
    def _stations(self) -> StationFinder:
        # `hass` is only set once the flow has started
        if self._finder is None:
            self._finder = StationFinder(self.hass)
        return self._finder

    async def _async_finish(self, stations: list[Station]) -> ConfigFlowResult:
        """End the flow with the stations the user ticked."""
        raise NotImplementedError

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
        """Tick one or more of the stations found."""
        if user_input is None:
            return self.async_show_form(**(await self._stations.async_stations_form()).shown())
        try:
            stations = await self._stations.async_read(user_input)
        except StationRefused as refused:
            return self.async_show_form(
                **(await self._stations.async_stations_form(refused)).shown()
            )
        return await self._async_finish(stations)

    async def _async_show_stations(self, refused: StationRefused | None = None) -> ConfigFlowResult:
        form = await self._stations.async_stations_form(refused)
        return self.async_show_form(**form.shown())
