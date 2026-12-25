"""Client for Luxembourg's measured water levels (Administration de la gestion de l'eau).

Everything that talks to the AGE's open data or parses it lives here, so it can be tested
without Home Assistant. The parse_* functions are pure. The data is published under CC0.
The levels file has the last week of every station at 15 minutes, in Luxembourg's local
time, and the station positions come from the geoportail's station layer. The two name
some stations differently, so STATION_LAYER_NAMES maps the ones that differ.
"""

from __future__ import annotations

import csv
from datetime import UTC, datetime
import io
import re
from typing import Any
import unicodedata
from zoneinfo import ZoneInfo

import aiohttp

from ...api import Reading, StationNotFound, WaterlevelError
from ...const import AGE_LEVELS_URL, AGE_STATIONS_URL
from ...country import TIMEOUT, get_json

LOCAL_TIME = ZoneInfo("Europe/Luxembourg")
TIME_FORMAT = "%d.%m.%Y %H:%M"
# To metres, by the unit the file gives
UNIT_FACTORS = {"cm": 0.01, "m": 1.0}
# The levels file's name for a station, where the station layer's differs
STATION_LAYER_NAMES = {
    "SN_Remich": "Remich",
    "SN_Stadtbredimus": "Stadtbrediums",
    "SN_Grevenmacher": "Grevenmacher",
    "SN_Wasserbillig": "Wasserbillig",
    "Gemünd_Our": "Gemünd",
    "Esch-Sure": "Esch/Sûre",
    "Ubersyren": "Uebersyren",
    "Roodt sur Syre": "Roodt-Syre",
    "Hunnebuer": "Hunnebour",
    "Mersch": "Mersch ( Beringen )",
}
# A station whose newest reading is older than this is treated as not reporting
SILENT_AFTER_DAYS = 7


def station_slug(name: str) -> str:
    """A station's key: its name in lowercase letters and digits, with underscores."""
    ascii_name = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "_", ascii_name.lower()).strip("_")


def _local_to_utc(text: str, previous: datetime | None) -> datetime | None:
    """A time in the file's local format as UTC.

    When the clocks go back an hour, the file repeats an hour. The second pass is the one
    after the first, so a time that isn't later than the one before it is read as the
    second.
    """
    try:
        local = datetime.strptime(text, TIME_FORMAT).replace(tzinfo=LOCAL_TIME)
    except ValueError:
        return None
    utc = local.astimezone(UTC)
    if previous is not None and utc <= previous:
        utc = local.replace(fold=1).astimezone(UTC)
    return utc


def _parse_times(labels: list[str]) -> list[datetime | None]:
    """The file's column headings as UTC times, in order."""
    times: list[datetime | None] = []
    previous: datetime | None = None
    for label in labels:
        parsed = _local_to_utc(label, previous)
        times.append(parsed)
        previous = parsed or previous
    return times


def _parse_row(row: list[str], times: list[datetime | None]) -> list[Reading]:
    """One station's readings in m from a row of the file, oldest first."""
    factor = UNIT_FACTORS.get(row[2]) if len(row) > 3 else None
    if not row[0] or factor is None:
        return []
    readings = []
    for time, raw in zip(times, row[3:], strict=False):
        try:
            value = float(raw)
        except ValueError:
            continue
        if time is not None:
            readings.append(Reading(time, round(value * factor, 4)))
    return sorted(readings, key=lambda r: r.time)


def parse_levels(text: str) -> dict[str, list[Reading]]:
    """Parse the levels file into {station name: readings in m, oldest first}.

    A station with no reading is left out.
    """
    rows = list(csv.reader(io.StringIO(text)))
    if not rows or len(rows[0]) < 4:
        return {}
    times = _parse_times(rows[0][3:])
    parsed = {row[0]: _parse_row(row, times) for row in rows[1:] if row}
    return {name: readings for name, readings in parsed.items() if readings}


def parse_locations(payload: object) -> dict[str, tuple[float, float]]:
    """Parse the station layer into {name: (latitude, longitude)} for stations in service."""
    features = payload.get("features") if isinstance(payload, dict) else None
    found: dict[str, tuple[float, float]] = {}
    for feature in features if isinstance(features, list) else []:
        props = feature.get("properties") if isinstance(feature, dict) else None
        geometry = feature.get("geometry") if isinstance(feature, dict) else None
        coords = geometry.get("coordinates") if isinstance(geometry, dict) else None
        if not isinstance(props, dict) or props.get("Etat_de_se") != "En service":
            continue
        if props.get("Nom") and isinstance(coords, list) and len(coords) >= 2:
            lon, lat = coords[0], coords[1]
            if isinstance(lat, int | float) and isinstance(lon, int | float):
                found[str(props["Nom"]).strip()] = (float(lat), float(lon))
    return found


class AgeApi:
    """Async access to Luxembourg's measured water levels."""

    def __init__(self, session: aiohttp.ClientSession) -> None:
        self._session = session

    async def levels(self) -> dict[str, list[Reading]]:
        """Every station's readings of the last week."""
        try:
            async with self._session.get(AGE_LEVELS_URL, timeout=TIMEOUT) as response:
                response.raise_for_status()
                text = await response.text(encoding="utf-8")
        except (aiohttp.ClientError, TimeoutError, UnicodeDecodeError) as err:
            raise WaterlevelError(f"Error fetching {AGE_LEVELS_URL}: {err}") from err
        return parse_levels(text)

    async def stations(self) -> list[dict[str, Any]]:
        """Stations in service that have readings and a position."""
        params: dict[str, str | int] = {"f": "json", "limit": 200}
        locations = parse_locations(await get_json(self._session, AGE_STATIONS_URL, params))
        found = []
        for name in await self.levels():
            if position := locations.get(STATION_LAYER_NAMES.get(name, name)):
                found.append(
                    {
                        "station": station_slug(name),
                        "age_name": name,
                        "name": name.removeprefix("SN_").replace("_", " "),
                        "latitude": position[0],
                        "longitude": position[1],
                    }
                )
        return found

    async def check(self, name: str, now: datetime) -> None:
        """Raise StationNotFound unless the station has a reading in the last few days."""
        readings = (await self.levels()).get(name)
        if (
            not readings
            or now.timestamp() - readings[-1].time.timestamp() > SILENT_AFTER_DAYS * 86400
        ):
            raise StationNotFound(f"No recent readings for station {name}")
