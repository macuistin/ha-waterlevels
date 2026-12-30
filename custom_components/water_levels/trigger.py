"""The triggers Home Assistant's automation editor offers for a station.

None before Home Assistant 2026.10, whose automations watch the entities' states instead.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from homeassistant.core import HomeAssistant

if TYPE_CHECKING:
    from homeassistant.helpers.trigger import Trigger

TRIGGERS: dict[str, type[Trigger]] = {}
try:
    from .station_triggers import TRIGGERS as STATION_TRIGGERS
except ImportError:
    pass
else:
    TRIGGERS |= STATION_TRIGGERS


async def async_get_triggers(hass: HomeAssistant) -> dict[str, type[Trigger]]:
    return TRIGGERS
