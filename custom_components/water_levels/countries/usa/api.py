"""Clients for USGS real-time water data and NOAA's flood stages (USA).

The USGS OGC API supplies the readings and NOAA's National Water Prediction Service (NWPS)
supplies each gauge's flood stages. Everything that talks to either or parses its JSON
lives here, so it can be tested without Home Assistant. The parse_* functions are pure.
USGS data and NWS information are in the public domain.
"""

from __future__ import annotations

from collections import defaultdict
from datetime import datetime
import math
import re
from typing import Any

import aiohttp

from ...api import Reading, StationNotFound, parse_time
from ...const import NWPS_URL, USGS_URL
from ...country import get_json

LEVEL = "00065"  # gage height
FLOW = "00060"  # discharge
AGENCY = "USGS-"
# Other measurements a site may have, by USGS parameter code: the sensor key and the units
# USGS reports it in, with the factor to the sensor's unit. A reading in any other unit is
# left out rather than shown wrongly.
EXTRA_PARAMETERS: dict[str, tuple[str, dict[str, float]]] = {
    "00010": ("water_temperature", {"degC": 1.0}),
    "00020": ("air_temperature", {"degC": 1.0}),
    "00095": ("conductivity", {"uS/cm": 1.0}),
    "00300": ("oxygen", {"mg/l": 1.0}),
    "00400": ("ph", {"pH Units": 1.0}),
    "63680": ("turbidity", {"_FNU": 1.0}),
}
EXTRA_KEYS = {key: code for code, (key, _) in EXTRA_PARAMETERS.items()}
# To metres and cubic metres per second, by the unit USGS reports
UNIT_FACTORS = {"ft": 0.3048, "m": 1.0, "ft^3/s": 0.028316846592, "m^3/s": 1.0}
# Sites per request, and pages followed for one request
IDS_PER_REQUEST = 100
MAX_PAGES = 5
PAGE_LIMIT = 5000
KM_PER_DEGREE = 111.0
# A station whose newest reading is older than this is treated as not reporting
SILENT_AFTER_DAYS = 7
# NOAA marks a flood stage it doesn't define with a number like -9999
UNDEFINED = -990.0
# The order NOAA's stages rise in. The first three that a gauge defines become Watch, Alert
# and Serious, so a gauge with no action stage starts at minor.
FLOOD_STAGES = ("action", "minor", "moderate", "major")
# How near a NOAA gauge must be to a USGS site to be looked at, in degrees (about 2 km)
NWPS_SEARCH_DEGREES = 0.02
_SMALL_WORDS = {"at", "near", "of", "in", "on", "to", "and", "below", "above", "the", "nr"}


def tidy_name(name: str) -> str:
    """A USGS site name (ALL CAPITALS) in ordinary capitals, keeping the state code."""
    words = name.strip().title().split(" ")
    words = [w.lower() if i and w.lower() in _SMALL_WORDS else w for i, w in enumerate(words)]
    result = " ".join(words)
    return re.sub(r",\s*([A-Z][a-z])$", lambda m: f", {m.group(1).upper()}", result)


def _number(raw: object) -> float | None:
    """A number, or a string that holds one, as a float. None for anything else."""
    if isinstance(raw, bool):
        return None
    try:
        value = float(str(raw))
    except (TypeError, ValueError):
        return None
    return value if math.isfinite(value) else None


def _features(payload: object) -> list[dict[str, Any]]:
    items = payload.get("features") if isinstance(payload, dict) else None
    return [f for f in items if isinstance(f, dict)] if isinstance(items, list) else []


def site_number(location_id: object) -> str | None:
    """The number of a USGS site from its location id ("USGS-01646500"), else None."""
    text = str(location_id or "")
    return text.removeprefix(AGENCY) if text.startswith(AGENCY) else None


def parse_continuous(payload: object) -> dict[str, dict[str, list[Reading]]]:
    """Parse continuous readings into {site: {parameter code: readings, oldest first}}.

    Gage height and discharge are converted to metres and cubic metres per second, and the
    other parameters of EXTRA_PARAMETERS to their sensors' units.
    """
    found: dict[str, dict[str, list[Reading]]] = defaultdict(lambda: defaultdict(list))
    for feature in _features(payload):
        props = feature.get("properties")
        if not isinstance(props, dict):
            continue
        site = site_number(props.get("monitoring_location_id"))
        parameter = str(props.get("parameter_code"))
        unit = str(props.get("unit_of_measure"))
        if parameter in EXTRA_PARAMETERS:
            factor = EXTRA_PARAMETERS[parameter][1].get(unit)
        elif parameter in (LEVEL, FLOW):
            factor = UNIT_FACTORS.get(unit)
        else:
            factor = None
        value = _number(props.get("value"))
        time = parse_time(str(props.get("time", "")))
        if site is None or factor is None:
            continue
        if value is not None and time is not None:
            found[site][parameter].append(Reading(time, round(value * factor, 3)))
    return {
        site: {p: sorted(readings, key=lambda r: r.time) for p, readings in by_param.items()}
        for site, by_param in found.items()
    }


def parse_sites(payload: object) -> dict[str, tuple[float, float]]:
    """Parse the latest readings into {site: (latitude, longitude)} for sites with a reading."""
    sites: dict[str, tuple[float, float]] = {}
    for feature in _features(payload):
        props = feature.get("properties")
        geometry = feature.get("geometry")
        coords = geometry.get("coordinates") if isinstance(geometry, dict) else None
        site = site_number(props.get("monitoring_location_id")) if isinstance(props, dict) else None
        if site and isinstance(coords, list) and len(coords) >= 2:
            lon, lat = _number(coords[0]), _number(coords[1])
            if lat is not None and lon is not None:
                sites[site] = (lat, lon)
    return sites


def parse_names(payload: object) -> dict[str, dict[str, str]]:
    """Parse monitoring locations into {site: {"name": ..., "state": ...}}."""
    names: dict[str, dict[str, str]] = {}
    for feature in _features(payload):
        props = feature.get("properties")
        site = site_number(props.get("id")) if isinstance(props, dict) else None
        if site and isinstance(props, dict) and props.get("monitoring_location_name"):
            names[site] = {
                "name": tidy_name(str(props["monitoring_location_name"])),
                "state": str(props.get("state_name") or ""),
            }
    return names


def parse_gauges(payload: object) -> list[str]:
    """Parse NOAA's gauge list into the gauges' ids (their "lid")."""
    gauges = payload.get("gauges") if isinstance(payload, dict) else None
    return (
        [str(g["lid"]) for g in gauges if isinstance(g, dict) and g.get("lid")]
        if isinstance(gauges, list)
        else []
    )


def parse_flood_stages(payload: object) -> tuple[str, dict[str, float]]:
    """Parse one NOAA gauge into its USGS site number and flood stages in metres.

    A stage NOAA doesn't define is left out.
    """
    if not isinstance(payload, dict):
        return "", {}
    flood = payload.get("flood")
    categories = flood.get("categories") if isinstance(flood, dict) else None
    factor = UNIT_FACTORS.get(str((flood or {}).get("stageUnits", "ft")).lower(), 0.3048)
    levels: dict[str, float] = {}
    for stage in FLOOD_STAGES:
        category = categories.get(stage) if isinstance(categories, dict) else None
        value = _number(category.get("stage")) if isinstance(category, dict) else None
        if value is not None and value > UNDEFINED:
            levels[stage] = round(value * factor, 3)
    return str(payload.get("usgsId") or ""), levels


class UsgsApi:
    """Async access to the USGS OGC API and NOAA's NWPS API."""

    def __init__(self, session: aiohttp.ClientSession) -> None:
        self._session = session

    async def _pages(self, url: str, params: dict[str, str | int]) -> list[Any]:
        """The pages of a request, following the links to the next ones."""
        pages = []
        next_url: str | None = url
        for _ in range(MAX_PAGES):
            if next_url is None:
                break
            payload = await get_json(self._session, next_url, params)
            pages.append(payload)
            params = {}  # the next link carries its own parameters
            links = payload.get("links") if isinstance(payload, dict) else None
            next_url = next(
                (
                    str(link["href"])
                    for link in links or []
                    if isinstance(link, dict) and link.get("rel") == "next" and link.get("href")
                ),
                None,
            )
        return pages

    async def stations_near(
        self, latitude: float, longitude: float, distance_km: float
    ) -> list[dict[str, Any]]:
        """Sites with a live gage height or discharge within a distance, nearest not sorted."""
        dlat = distance_km / KM_PER_DEGREE
        dlon = dlat / max(math.cos(math.radians(latitude)), 0.01)
        params: dict[str, str | int] = {
            "f": "json",
            "bbox": f"{longitude - dlon:.4f},{latitude - dlat:.4f},"
            f"{longitude + dlon:.4f},{latitude + dlat:.4f}",
            "parameter_code": f"{LEVEL},{FLOW}",
            "limit": PAGE_LIMIT,
            "properties": "monitoring_location_id,parameter_code",
        }
        sites: dict[str, tuple[float, float]] = {}
        for page in await self._pages(f"{USGS_URL}/collections/latest-continuous/items", params):
            sites.update(parse_sites(page))
        names: dict[str, dict[str, str]] = {}
        ids = [f"{AGENCY}{site}" for site in sites]
        for start in range(0, len(ids), IDS_PER_REQUEST):
            name_params: dict[str, str | int] = {
                "f": "json",
                "id": ",".join(ids[start : start + IDS_PER_REQUEST]),
                "limit": IDS_PER_REQUEST,
                "properties": "id,monitoring_location_name,state_name",
            }
            payload = await get_json(
                self._session, f"{USGS_URL}/collections/monitoring-locations/items", name_params
            )
            names.update(parse_names(payload))
        return [
            {
                "station": site,
                "name": names[site]["name"],
                "state": names[site]["state"],
                "latitude": lat,
                "longitude": lon,
            }
            for site, (lat, lon) in sites.items()
            if site in names
        ]

    async def _continuous(
        self, collection: str, params: dict[str, str | int]
    ) -> dict[str, dict[str, list[Reading]]]:
        merged: dict[str, dict[str, list[Reading]]] = {}
        for page in await self._pages(f"{USGS_URL}/collections/{collection}/items", params):
            for site, by_param in parse_continuous(page).items():
                for parameter, readings in by_param.items():
                    merged.setdefault(site, {}).setdefault(parameter, []).extend(readings)
        return merged

    async def recent(
        self, sites: list[str], since: datetime, extras: frozenset[str] = frozenset()
    ) -> dict[str, dict[str, list[Reading]]]:
        """Each site's gage height and discharge since a time, for every site in one go.

        `extras` are the codes of other parameters to read too (see EXTRA_PARAMETERS).
        """
        codes = ",".join([LEVEL, FLOW, *sorted(extras & EXTRA_PARAMETERS.keys())])
        merged: dict[str, dict[str, list[Reading]]] = {}
        for start in range(0, len(sites), IDS_PER_REQUEST):
            params: dict[str, str | int] = {
                "f": "json",
                "monitoring_location_id": ",".join(
                    f"{AGENCY}{site}" for site in sites[start : start + IDS_PER_REQUEST]
                ),
                "parameter_code": codes,
                "time": f"{since.strftime('%Y-%m-%dT%H:%M:%SZ')}/..",
                "limit": PAGE_LIMIT,
                "properties": "monitoring_location_id,parameter_code,unit_of_measure,time,value",
            }
            merged.update(await self._continuous("continuous", params))
        return merged

    async def sensors(self, site: str, now: datetime) -> list[str]:
        """Which sensors a site has: "0001" (level), "discharge" (flow) and any extras.

        Raises StationNotFound when it has no recent reading of a level or flow.
        """
        params: dict[str, str | int] = {
            "f": "json",
            "monitoring_location_id": f"{AGENCY}{site}",
            "parameter_code": ",".join([LEVEL, FLOW, *EXTRA_PARAMETERS]),
            "properties": "monitoring_location_id,parameter_code,unit_of_measure,time,value",
        }
        latest = (await self._continuous("latest-continuous", params)).get(site, {})
        recent_after = now.timestamp() - SILENT_AFTER_DAYS * 86400
        live = {
            p for p, readings in latest.items() if readings[-1].time.timestamp() >= recent_after
        }
        if not live & {LEVEL, FLOW}:
            raise StationNotFound(f"No recent readings for site {site}")
        return (
            (["0001"] if LEVEL in live else [])
            + (["discharge"] if FLOW in live else [])
            + [key for code, (key, _) in EXTRA_PARAMETERS.items() if code in live]
        )

    async def flood_stages(self, site: str, latitude: float, longitude: float) -> dict[str, Any]:
        """The flood stages and id of the NOAA gauge on a USGS site, or {} when it has none.

        NOAA's gauge list doesn't name the USGS site, so each gauge close to the site is
        read until one does. Raises WaterlevelError if NOAA can't be read.
        """
        d = NWPS_SEARCH_DEGREES
        params: dict[str, str | int] = {
            "bbox.xmin": f"{longitude - d:.4f}",
            "bbox.ymin": f"{latitude - d:.4f}",
            "bbox.xmax": f"{longitude + d:.4f}",
            "bbox.ymax": f"{latitude + d:.4f}",
            "srid": "EPSG_4326",
        }
        for lid in parse_gauges(await get_json(self._session, f"{NWPS_URL}/gauges", params)):
            try:
                payload = await get_json(self._session, f"{NWPS_URL}/gauges/{lid}")
            except StationNotFound:
                continue
            usgs_id, levels = parse_flood_stages(payload)
            if usgs_id == site and levels:
                return {"lid": lid, "levels": levels}
        return {}
