"""Client for Rijkswaterstaat's WaterWebservices (the Netherlands).

Everything that talks to Rijkswaterstaat or parses its JSON lives here, so it can be tested
without Home Assistant. The parse_* functions are pure. The data is public domain.
The service holds many series per location, most of them long retired, so a location's
reading is the newest valid one of each quantity.
"""

from __future__ import annotations

from datetime import datetime
import math
from typing import Any

import aiohttp

from ...api import Reading, StationNotFound, WaterlevelError, parse_time
from ...const import RWS_URL
from ...country import TIMEOUT

# Rijkswaterstaat's codes for a water height, a discharge and a temperature, in surface water
SURFACE_WATER = "OW"
HEIGHT = "WATHTE"
DISCHARGE = "Q"
TEMPERATURE = "T"
QUANTITIES = (HEIGHT, DISCHARGE, TEMPERATURE)
# What turns each quantity's unit into metres, m³/s or °C; any other unit is left out
UNITS = {HEIGHT: {"cm": 0.01}, DISCHARGE: {"m3/s": 1.0}, TEMPERATURE: {"oC": 1.0}}
# Heights on the Amsterdam Ordnance Datum come first, as most gauges use it
PREFERRED_DATUM = "NAP"
# A missing value is sent as a huge number
MISSING_ABOVE = 1e8
# A station whose newest reading is older than this is treated as not reporting
SILENT_AFTER_DAYS = 14


def _measures(payload: dict[str, Any]) -> dict[Any, set[str]]:
    """The quantities each location measures in surface water, by the location's message id."""
    metadata = {
        item.get("AquoMetadata_MessageID"): item
        for item in payload.get("AquoMetadataLijst") or []
        if isinstance(item, dict)
    }
    measures: dict[Any, set[str]] = {}
    for link in payload.get("AquoMetadataLocatieLijst") or []:
        item = metadata.get(link.get("AquoMetaData_MessageID")) if isinstance(link, dict) else None
        if not item or (item.get("Compartiment") or {}).get("Code") != SURFACE_WATER:
            continue
        if (quantity := (item.get("Grootheid") or {}).get("Code")) in QUANTITIES:
            measures.setdefault(link.get("Locatie_MessageID"), set()).add(quantity)
    return measures


def parse_catalogue(payload: object) -> list[dict[str, Any]]:
    """Parse the catalogue into the locations that measure a water height or a discharge."""
    if not isinstance(payload, dict):
        return []
    locations = {
        item.get("Locatie_MessageID"): item
        for item in payload.get("LocatieLijst") or []
        if isinstance(item, dict)
    }
    found = []
    for message_id, quantities in _measures(payload).items():
        location = locations.get(message_id)
        if not location or not quantities & {HEIGHT, DISCHARGE}:
            continue
        lat, lon = location.get("Lat"), location.get("Lon")
        code = str(location.get("Code") or "")
        if code and isinstance(lat, int | float) and isinstance(lon, int | float):
            name = str(location.get("Naam") or code).strip()
            found.append(
                {"station": code, "name": name, "latitude": float(lat), "longitude": float(lon)}
            )
    return sorted(found, key=lambda s: s["station"])


def parse_latest(payload: object) -> dict[str, dict[str, Any]]:
    """Parse a location's latest observations into {"level": ..., "discharge": ..., ...}.

    Each has a `reading` (m, m³/s or °C) and the quantity's `datum` where it has one. Of
    the many series, it keeps the newest valid reading, preferring NAP for a height.
    """
    series = payload.get("WaarnemingenLijst") if isinstance(payload, dict) else None
    best: dict[str, tuple[tuple[datetime, bool], dict[str, Any]]] = {}
    for item in series if isinstance(series, list) else []:
        meta = item.get("AquoMetadata") if isinstance(item, dict) else None
        if not isinstance(meta, dict):
            continue
        quantity = str((meta.get("Grootheid") or {}).get("Code") or "")
        factor = UNITS.get(quantity, {}).get(str((meta.get("Eenheid") or {}).get("Code") or ""))
        measurements = item.get("MetingenLijst")
        if factor is None or not isinstance(measurements, list) or not measurements:
            continue
        last = measurements[-1]
        value = (last.get("Meetwaarde") or {}).get("Waarde_Numeriek")
        time = parse_time(str(last.get("Tijdstip", "")))
        if (
            isinstance(value, bool)
            or not isinstance(value, int | float)
            or not math.isfinite(value)
            or abs(value) >= MISSING_ABOVE
            or time is None
        ):
            continue
        datum = str((meta.get("Hoedanigheid") or {}).get("Code") or "")
        rank = (time, datum == PREFERRED_DATUM)
        if quantity not in best or rank > best[quantity][0]:
            best[quantity] = (
                rank,
                {"reading": Reading(time, round(value * factor, 4)), "datum": datum},
            )
    names = {HEIGHT: "level", DISCHARGE: "discharge", TEMPERATURE: "temperature"}
    return {names[quantity]: found for quantity, (_, found) in best.items()}


class RwsApi:
    """Async access to Rijkswaterstaat's WaterWebservices."""

    def __init__(self, session: aiohttp.ClientSession) -> None:
        self._session = session

    async def _post(self, path: str, body: dict[str, Any]) -> Any:
        url = f"{RWS_URL}/{path}"
        try:
            async with self._session.post(url, json=body, timeout=TIMEOUT) as response:
                response.raise_for_status()
                payload = await response.json(content_type=None)
        except (aiohttp.ClientError, TimeoutError, ValueError) as err:
            raise WaterlevelError(f"Error fetching {url}: {err}") from err
        if isinstance(payload, dict) and payload.get("Succesvol") is False:
            raise WaterlevelError(f"{url}: {payload.get('Foutmelding') or 'refused'}")
        return payload

    async def stations(self) -> list[dict[str, Any]]:
        """Every location that measures a water height or a discharge."""
        body = {"CatalogusFilter": {"Compartimenten": True, "Grootheden": True}}
        return parse_catalogue(await self._post("METADATASERVICES/OphalenCatalogus", body))

    async def latest(self, station: str) -> dict[str, dict[str, Any]]:
        """A location's newest height, discharge and temperature."""
        body = {
            "LocatieLijst": [{"Code": station}],
            "AquoPlusWaarnemingMetadataLijst": [
                {
                    "AquoMetadata": {
                        "Compartiment": {"Code": SURFACE_WATER},
                        "Grootheid": {"Code": quantity},
                    }
                }
                for quantity in QUANTITIES
            ],
        }
        path = "ONLINEWAARNEMINGENSERVICES/OphalenLaatsteWaarnemingen"
        return parse_latest(await self._post(path, body))

    async def sensors(self, station: str, now: datetime) -> tuple[list[str], dict[str, str]]:
        """Which sensors a location has, and its details.

        The sensors are "0001" (height), "discharge" and "water_temperature". Raises
        StationNotFound when it has no recent height or discharge.
        """
        latest = await self.latest(station)
        recent = {
            key: found
            for key, found in latest.items()
            if now.timestamp() - found["reading"].time.timestamp() <= SILENT_AFTER_DAYS * 86400
        }
        if not recent.keys() & {"level", "discharge"}:
            raise StationNotFound(f"No recent readings for station {station}")
        sensors = (
            (["0001"] if "level" in recent else [])
            + (["discharge"] if "discharge" in recent else [])
            + (["water_temperature"] if "temperature" in recent else [])
        )
        datum = recent.get("level", {}).get("datum", "")
        return sensors, {"datum": datum} if datum else {}
