"""Client for Slovenian river data from the Slovenian Environment Agency (ARSO).

ARSO publishes the newest reading of every gauge in one XML file, refreshed every 30 minutes.
Everything that talks to ARSO or parses its file lives here, so it can be tested without
Home Assistant. The parse_* functions are pure.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
import math
from typing import Any
from xml.etree import ElementTree as ET

import aiohttp

from ...api import Reading, StationNotFound, WaterlevelError
from ...const import ARSO_URL, WATER_LEVEL
from ...country import TIMEOUT

# A station whose newest reading is older than this is treated as not reporting
SILENT_AFTER_DAYS = 7
# ARSO's times are Central European Time all year in the datum_cet field
CET = timedelta(hours=1)
# The sensor each element fills, and what turns its unit into ours: levels are centimetres
MEASURES = {
    "vodostaj": (WATER_LEVEL, 0.01),
    "pretok": ("discharge", 1.0),
    "temp_vode": ("water_temperature", 1.0),
}
# The three flood levels (centimetres) and flows (m³/s) ARSO publishes for a gauge, lowest first
FLOOD_LEVELS = (
    ("prvi_vv_vodostaj", "vv1"),
    ("drugi_vv_vodostaj", "vv2"),
    ("tretji_vv_vodostaj", "vv3"),
)
FLOOD_FLOWS = (
    ("prvi_vv_pretok", "flood_flow_1_m3s"),
    ("drugi_vv_pretok", "flood_flow_2_m3s"),
    ("tretji_vv_pretok", "flood_flow_3_m3s"),
)


def _number(raw: str | None) -> float | None:
    try:
        value = float((raw or "").strip())
    except ValueError:
        return None
    return value if math.isfinite(value) else None


def _time(raw: str | None) -> datetime | None:
    try:
        return datetime.strptime((raw or "").strip(), "%Y-%m-%d %H:%M").replace(tzinfo=UTC) - CET
    except ValueError:
        return None


def parse_feed(text: str) -> list[dict[str, Any]]:
    """Parse the file into one dict per station.

    A station without a position is left out. Each has its newest readings by sensor key, its
    flood levels in metres (`levels`) and its flood flows (`details`).
    """
    try:
        root = ET.fromstring(text)
    except ET.ParseError:
        return []
    stations = (_parse_station(item) for item in root.iter("postaja"))
    return [station for station in stations if station is not None]


def _parse_station(item: ET.Element) -> dict[str, Any] | None:
    """One `postaja` element as a station dict, or None when it has no id or position."""
    lat, lon = _number(item.get("wgs84_sirina")), _number(item.get("wgs84_dolzina"))
    if not item.get("sifra") or lat is None or lon is None:
        return None
    river = (item.findtext("reka") or "").strip()
    place = (item.findtext("merilno_mesto") or "").strip()
    return {
        "station": item.get("sifra"),
        "name": (item.findtext("ime_kratko") or f"{river} {place}").strip(),
        "water_body": river,
        "latitude": lat,
        "longitude": lon,
        "readings": _parse_readings(item),
        "levels": {
            key: round(value / 100, 4)
            for tag, key in FLOOD_LEVELS
            if (value := _number(item.findtext(tag))) is not None
        },
        "details": _parse_details(item, river),
    }


def _parse_readings(item: ET.Element) -> dict[str, Reading]:
    """The newest reading of each measure, all stamped with the station's reading time."""
    when = _time(item.findtext("datum_cet"))
    readings: dict[str, Reading] = {}
    for tag, (key, factor) in MEASURES.items():
        value = _number(item.findtext(tag))
        if value is not None and when is not None:
            readings[key] = Reading(when, round(value * factor, 4))
    return readings


def _parse_details(item: ET.Element, river: str) -> dict[str, Any]:
    """The water body, the gauge zero elevation and the flood flows the station publishes."""
    details: dict[str, Any] = {"water_body": river} if river else {}
    if (zero := _number(item.get("kota_0"))) is not None:
        details["gauge_zero_elevation_m"] = zero
    details.update(
        {
            label: value
            for tag, label in FLOOD_FLOWS
            if (value := _number(item.findtext(tag))) is not None
        }
    )
    return details


class ArsoApi:
    """Async access to ARSO's latest river readings."""

    def __init__(self, session: aiohttp.ClientSession) -> None:
        self._session = session

    async def feed(self) -> list[dict[str, Any]]:
        """Every station with its newest readings, in one request."""
        try:
            async with self._session.get(ARSO_URL, timeout=TIMEOUT) as response:
                response.raise_for_status()
                text = await response.text(encoding="utf-8")
        except (aiohttp.ClientError, TimeoutError, UnicodeDecodeError) as err:
            raise WaterlevelError(f"Error fetching {ARSO_URL}: {err}") from err
        stations = parse_feed(text)
        if not stations:
            raise WaterlevelError(f"No stations in {ARSO_URL}")
        return stations

    async def latest(self) -> dict[str, dict[str, Reading]]:
        """The newest readings of every station by sensor key."""
        return {s["station"]: s["readings"] for s in await self.feed()}

    async def check(self, station: str, now: datetime) -> dict[str, Any]:
        """The station's entry. Raises StationNotFound when it has no recent reading."""
        for item in await self.feed():
            if item["station"] != station:
                continue
            readings = item["readings"]
            recent = [
                key
                for key, reading in readings.items()
                if now.timestamp() - reading.time.timestamp() <= SILENT_AFTER_DAYS * 86400
            ]
            if not {WATER_LEVEL, "discharge"} & set(recent):
                break
            return {**item, "sensors": recent}
        raise StationNotFound(f"No recent readings for station {station}")
