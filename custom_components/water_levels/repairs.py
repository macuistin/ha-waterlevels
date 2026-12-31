"""The repair that removes a station: one the service doesn't have, or one with a silent gauge."""

from __future__ import annotations

from typing import TYPE_CHECKING

from homeassistant.components.repairs import RepairsFlow
from homeassistant.core import HomeAssistant
from homeassistant.helpers import issue_registry as ir

from .const import DOMAIN
from .country import async_remove_station
from .stations import station_of

if TYPE_CHECKING:
    # Only newer Home Assistant versions have the type, and nothing needs it when running
    from homeassistant.components.repairs import RepairsFlowResult

CONF_ENTRY_ID = "entry_id"
CONF_STATION_ID = "station_id"


class RemoveStationFlow(RepairsFlow):
    """Ask once, then remove the station with its device and entities."""

    def __init__(self, entry_id: str, station_id: str) -> None:
        self._entry_id = entry_id
        self._station_id = station_id

    async def async_step_init(self, user_input: dict[str, str] | None = None) -> RepairsFlowResult:
        return await self.async_step_confirm()

    async def async_step_confirm(
        self, user_input: dict[str, str] | None = None
    ) -> RepairsFlowResult:
        if user_input is None:
            issue = ir.async_get(self.hass).async_get_issue(DOMAIN, self.issue_id)
            return self.async_show_form(
                step_id="confirm",
                description_placeholders=issue.translation_placeholders if issue else None,
            )
        entry = self.hass.config_entries.async_get_entry(self._entry_id)
        # The user may have removed it in another window while this one was open
        if entry and (station := station_of(entry, self._station_id)):
            async_remove_station(self.hass, entry, station)
        return self.async_create_entry(data={})


async def async_create_fix_flow(
    hass: HomeAssistant, issue_id: str, data: dict[str, str | int | float | None] | None
) -> RepairsFlow:
    """Home Assistant asks for this when the user opens a repair that can be fixed."""
    station = data or {}
    return RemoveStationFlow(str(station[CONF_ENTRY_ID]), str(station[CONF_STATION_ID]))
