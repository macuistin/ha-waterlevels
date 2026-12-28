"""A reading, the errors of reading one, and what every client of a publisher shares."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime


class WaterlevelError(Exception):
    """A publisher or the service could not be reached, or gave something unusable."""


class StationNotFound(WaterlevelError):
    """No sensor data exists for the requested station."""


class TooManyChanges(WaterlevelError):
    """The service reads no more different stations for this home for now."""


@dataclass(frozen=True)
class Reading:
    """One timestamped value from a gauge sensor."""

    time: datetime
    value: float


def parse_time(raw: str) -> datetime | None:
    """Parse a timestamp ("2026-10-19T18:15:00Z" or "2026-10-19 18:15"), None when it is not one."""
    raw = raw.strip()
    if not raw:
        return None
    try:
        parsed = datetime.fromisoformat(raw.replace("Z", "+00:00"))
    except ValueError:
        return None
    # A time without a zone is in UTC
    return parsed if parsed.tzinfo else parsed.replace(tzinfo=UTC)
