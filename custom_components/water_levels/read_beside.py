"""What the integration reads itself of a country whose stations the service reads.

Only for measurements that the service may not pass on. It adds sensors to the service's stations,
and stations the service doesn't have.
"""

from __future__ import annotations

from typing import Any, Protocol

from homeassistant.core import HomeAssistant

from .api import Reading


class ReadBeside(Protocol):
    """A second source of a country, shared by its stations. Each method raises WaterlevelError."""

    def __init__(self, hass: HomeAssistant) -> None: ...

    async def stations(self) -> list[dict[str, Any]]:
        """Every station it has, in the form the service gives them, by the same numbers."""

    async def newest(self, station: str) -> dict[str, Reading]:
        """The newest reading of each measurement of a station, by our sensor key."""
