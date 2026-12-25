"""Client for Hub'Eau's hydrometry API (France).

Everything that talks to Hub'Eau or parses its JSON lives here, so it can be tested
without Home Assistant. The parse_* functions are pure. Hub'Eau publishes the Vigicrues
network's data under the Licence Ouverte 2.0.
"""

from __future__ import annotations

from collections import defaultdict
from datetime import datetime
from typing import Any

import aiohttp

from ...api import Reading, StationNotFound, parse_time
from ...const import HUBEAU_URL
from ...country import get_json

# Hub'Eau reports the water height in millimetres and the flow in litres per second
UNIT_DIVISOR = 1000
LEVEL = "H"
FLOW = "Q"
# Station codes per request, to keep the address short
CODES_PER_REQUEST = 100
# Rows per request (the API's most), and how many pages are followed for one request
PAGE_SIZE = 20000
MAX_PAGES = 5
# The search distance Hub'Eau answers in full, in km
MAX_DISTANCE_KM = 100
STATION_FIELDS = (
    "code_station,libelle_station,libelle_cours_eau,libelle_commune,"
    "latitude_station,longitude_station,en_service"
)
# A station whose newest reading is older than this is treated as not reporting
SILENT_AFTER_DAYS = 7


def _number(raw: object) -> float | None:
    """A JSON number as a float, or None for anything else (a bool is not a reading)."""
    if isinstance(raw, bool) or not isinstance(raw, int | float):
        return None
    return float(raw)


def parse_stations(payload: object) -> list[dict[str, Any]]:
    """Parse a station list, leaving out stations that are out of service or have no position."""
    items = payload.get("data") if isinstance(payload, dict) else None
    stations: list[dict[str, Any]] = []
    for item in items if isinstance(items, list) else []:
        if not isinstance(item, dict) or not item.get("code_station"):
            continue
        lat = _number(item.get("latitude_station"))
        lon = _number(item.get("longitude_station"))
        if lat is None or lon is None or item.get("en_service") is False:
            continue
        code = str(item["code_station"])
        stations.append(
            {
                "station": code,
                "name": str(item.get("libelle_station") or f"Station {code}").strip(),
                "latitude": lat,
                "longitude": lon,
                "river": str(item.get("libelle_cours_eau") or ""),
                "town": str(item.get("libelle_commune") or "").title(),
            }
        )
    return stations


def parse_observations(payload: object) -> dict[str, dict[str, list[Reading]]]:
    """Parse real-time observations into {station: {"H" or "Q": readings, oldest first}}.

    Values are converted to metres and cubic metres per second.
    """
    items = payload.get("data") if isinstance(payload, dict) else None
    found: dict[str, dict[str, list[Reading]]] = defaultdict(lambda: defaultdict(list))
    for item in items if isinstance(items, list) else []:
        if not isinstance(item, dict):
            continue
        value = _number(item.get("resultat_obs"))
        time = parse_time(str(item.get("date_obs", "")))
        quantity = item.get("grandeur_hydro")
        if (
            value is None
            or time is None
            or quantity not in (LEVEL, FLOW)
            or not item.get("code_station")
        ):
            continue
        found[str(item["code_station"])][quantity].append(Reading(time, value / UNIT_DIVISOR))
    return {
        code: {q: sorted(readings, key=lambda r: r.time) for q, readings in by_quantity.items()}
        for code, by_quantity in found.items()
    }


class HubeauApi:
    """Async access to Hub'Eau's hydrometry API."""

    def __init__(self, session: aiohttp.ClientSession) -> None:
        self._session = session

    async def stations_near(
        self, latitude: float, longitude: float, distance_km: float
    ) -> list[dict[str, Any]]:
        """Stations in service within a distance, in the API's order."""
        params: dict[str, str | int] = {
            "latitude": f"{latitude:.5f}",
            "longitude": f"{longitude:.5f}",
            "distance": f"{min(distance_km, MAX_DISTANCE_KM):.1f}",
            "en_service": 1,
            "size": 5000,
            "fields": STATION_FIELDS,
        }
        return parse_stations(
            await get_json(self._session, f"{HUBEAU_URL}/referentiel/stations", params)
        )

    async def _observations(
        self, params: dict[str, str | int]
    ) -> dict[str, dict[str, list[Reading]]]:
        """Real-time observations for some request, following the pages the API splits it into."""
        merged: dict[str, dict[str, list[Reading]]] = {}
        url = f"{HUBEAU_URL}/observations_tr"
        for _ in range(MAX_PAGES):
            payload = await get_json(self._session, url, params)
            for code, by_quantity in parse_observations(payload).items():
                for quantity, readings in by_quantity.items():
                    merged.setdefault(code, {}).setdefault(quantity, []).extend(readings)
            next_url = payload.get("next") if isinstance(payload, dict) else None
            if not next_url:
                break
            url, params = str(next_url), {}  # the next address carries its own parameters
        return merged

    async def recent(
        self, codes: list[str], since: datetime
    ) -> dict[str, dict[str, list[Reading]]]:
        """Each station's level and flow readings since a time, for every station in one go."""
        merged: dict[str, dict[str, list[Reading]]] = {}
        for start in range(0, len(codes), CODES_PER_REQUEST):
            params: dict[str, str | int] = {
                "code_entite": ",".join(codes[start : start + CODES_PER_REQUEST]),
                "grandeur_hydro": f"{LEVEL},{FLOW}",
                "date_debut_obs": since.strftime("%Y-%m-%dT%H:%M:%SZ"),
                "size": PAGE_SIZE,
                "fields": "code_station,grandeur_hydro,date_obs,resultat_obs",
            }
            merged.update(await self._observations(params))
        return merged

    async def sensors(self, code: str, now: datetime) -> list[str]:
        """Which sensors a station has: "0001" (level) and "discharge" (flow).

        Raises StationNotFound when it has no recent reading of either.
        """
        params: dict[str, str | int] = {
            "code_entite": code,
            "grandeur_hydro": f"{LEVEL},{FLOW}",
            "sort": "desc",
            "size": 20,
            "fields": "code_station,grandeur_hydro,date_obs,resultat_obs",
        }
        latest = (await self._observations(params)).get(code, {})
        recent_after = now.timestamp() - SILENT_AFTER_DAYS * 86400
        live = {
            q for q, readings in latest.items() if readings[-1].time.timestamp() >= recent_after
        }
        if not live:
            raise StationNotFound(f"No recent readings for station {code}")
        return (["0001"] if LEVEL in live else []) + (["discharge"] if FLOW in live else [])
