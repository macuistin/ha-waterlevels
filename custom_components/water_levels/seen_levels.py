"""The levels seen since Home Assistant started, for a publisher that gives only the newest."""

from __future__ import annotations

from .api import Reading
from .coordinator import TREND_WINDOW


class SeenLevels:
    """What a trend is worked out from where no history is published."""

    def __init__(self) -> None:
        self.readings: list[Reading] = []

    def add(self, level: Reading | None) -> None:
        if level is None or any(seen.time == level.time for seen in self.readings):
            return
        self.readings = sorted([*self.readings, level], key=lambda reading: reading.time)
        newest = self.readings[-1].time
        self.readings = [r for r in self.readings if r.time >= newest - TREND_WINDOW]
