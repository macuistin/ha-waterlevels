"""How high a river came before, and what the water reached at a level, as its publisher tells it.

It says what happened at a height and never what will: a bank may have been raised since.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any, Self

from homeassistant.util import dt as dt_util

# They change after a flood, and hardly ever otherwise
READ_EVERY = timedelta(days=7)
READ_AT = "read_at"


@dataclass(frozen=True)
class PastFlood:
    """A flood the gauge has recorded. What the publisher doesn't say is None."""

    level: float
    date: str | None = None
    flow: float | None = None
    is_preliminary: bool = False


@dataclass(frozen=True)
class FloodImpact:
    """What the water reached at a level, in its publisher's own words."""

    level: float
    text: str


@dataclass(frozen=True)
class PastFloods:
    """The floods with the highest first, and the impacts with the lowest first."""

    floods: tuple[PastFlood, ...] = ()
    impacts: tuple[FloodImpact, ...] = ()
    # Who noted each, where it isn't the publisher of the readings
    floods_by: str | None = None
    impacts_by: str | None = None

    @classmethod
    def from_document(cls, document: Mapping[str, Any]) -> Self:
        """What the service answers. Raises KeyError, TypeError or ValueError for another form."""
        return cls(
            floods=tuple(
                PastFlood(
                    level=float(flood["level"]),
                    date=flood.get("date"),
                    flow=flood.get("flow"),
                    is_preliminary=flood.get("isPreliminary") is True,
                )
                for flood in document["floods"]
            ),
            impacts=tuple(
                FloodImpact(float(impact["level"]), str(impact["text"]))
                for impact in document["impacts"]
            ),
            floods_by=document.get("floodsBy"),
            impacts_by=document.get("impactsBy"),
        )

    def next_above(self, level: float) -> FloodImpact | None:
        """The first impact that a river at this level has not reached."""
        return next((impact for impact in self.impacts if impact.level > level), None)

    def highest_reached(self, level: float) -> FloodImpact | None:
        """The last impact that a river at this level has reached."""
        reached = [impact for impact in self.impacts if impact.level <= level]
        return reached[-1] if reached else None


def is_due(stored: Mapping[str, Any] | None) -> bool:
    """Whether to ask for a station's floods again."""
    if stored is None:
        return True
    read_at = datetime.fromisoformat(stored[READ_AT])
    return dt_util.utcnow() - read_at >= READ_EVERY
