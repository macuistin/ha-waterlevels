"""The countries the Water Levels service reads, as the service itself describes them.

A country added to the service is found on the map with no new version of this integration, so
none of them is named here. Those the integration read before the service keep the provider they
had (`SERVICE_COUNTRIES`), and any other gets one made from its description. What the service said
is kept, so Home Assistant knows its stations' countries when it starts without a connection.
"""

from __future__ import annotations

import asyncio
from dataclasses import asdict
from datetime import datetime, timedelta
import logging
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util
from homeassistant.util.hass_dict import HassKey

from .api import WaterlevelError
from .const import (
    DEFAULT_SCAN_INTERVAL,
    DEFAULT_STALE_HOURS,
    DOMAIN,
    MAX_SCAN_INTERVAL,
    WATER_LEVEL,
)
from .coordinator import StationCoordinator
from .country import COUNTRY_PROVIDERS, CountryProvider
from .issuers import Issuer, parse_issuer
from .outlines import boxes_of, outline_of
from .providers import CODES_KNOWN, NAMED_PROVIDERS
from .service_api import async_get_service
from .service_country import ServiceCountry, through_service

_LOGGER = logging.getLogger(__name__)
STORAGE_VERSION = 1
STORAGE_KEY = f"{DOMAIN}.service_countries"
# The service's description changes when a country is added, which is seldom
CATALOGUE_TTL = timedelta(days=1)
# A gauge often stands on a border, or on an island too small to be outlined
BEYOND_THE_OUTLINE = 0.4  # degrees
# The Water Levels app calls a reading old when its publisher has missed this many in a row
MISSED_READINGS = 4
# Who warns there, in what is kept of a country. A copy of an earlier version hasn't got it
ISSUER = "issuer"
# Levels count from the gauge's own zero or from the sea, so a mountain river's may be large
ANY_LEVEL = (-50.0, 5000.0)
# The service writes a credit for its app, whose name this integration shares
APP_NAMES = {
    "The app ": "Water Levels ",
    "by the app ": "by Water Levels ",
    "このアプリ": "Water Levels ",
}


class DescribedCoordinator(StationCoordinator):
    """A station of a country that only the service's description says anything about."""

    threshold_limits = ANY_LEVEL
    # A station can have only a discharge
    reading_keys = (WATER_LEVEL, "discharge")
    website: str

    @property
    def configuration_url(self) -> str | None:
        return self.website


def parse_catalogue(described: dict[str, Any], coverage: dict[str, Any]) -> list[dict[str, Any]]:
    """What is used here of the service's countries, each with its outline.

    One without something needed is passed over, so that a later service never breaks this.
    """
    areas = {area.get("code"): area.get("area") for area in coverage.get("areas", [])}
    countries = []
    for source in described.get("sources", []):
        try:
            countries.append(_parse_country(source, areas.get(source["code"])))
        except (AttributeError, KeyError, TypeError, ValueError) as err:
            _LOGGER.debug("A country of the service can't be read: %r", err)
    return countries


def _parse_country(source: dict[str, Any], area: Any) -> dict[str, Any]:
    issuer = parse_issuer(source.get("warnings") or {})
    return {
        "code": str(source["code"]),
        "country": str(source["country"]),
        "name": str(source["name"]["en"]),
        "publisher": str(source["publisher"]),
        "credit": _credit(str(source["credit"])),
        "licence": str(source["licence"]["title"]),
        "website": str(source["website"]),
        "cadence": int(source["cadenceSeconds"]),
        "offers": list(source.get("offers", [])),
        "boxes": boxes_of(area, BEYOND_THE_OUTLINE) if area else None,
        "outline": outline_of(area) if area else "",
        ISSUER: {**asdict(issuer), "credit": _credit(issuer.credit)} if issuer else None,
    }


def _credit(credit: str) -> str:
    for theirs, ours in APP_NAMES.items():
        credit = credit.replace(theirs, ours)
    return credit


def described_provider(country: dict[str, Any]) -> type[CountryProvider]:
    """A provider for a country, made from its description."""
    cadence = timedelta(seconds=country["cadence"])
    minutes = int(cadence / timedelta(minutes=1))
    coordinator = type(
        "DescribedCoordinator",
        (DescribedCoordinator,),
        {
            "source": country["code"],
            "manufacturer": country["publisher"],
            "attribution": country["credit"],
            "website": country["website"],
            "default_scan_interval": min(max(minutes, DEFAULT_SCAN_INTERVAL), MAX_SCAN_INTERVAL),
            "default_stale_hours": max(
                MISSED_READINGS * minutes // 60,
                DEFAULT_STALE_HOURS,
            ),
        },
    )
    provider = type(
        "DescribedProvider",
        (CountryProvider,),
        {
            "source": country["code"],
            "country_name": country["name"],
            "country_code": country["country"],
            "publisher": country["publisher"],
            "attribution": country["credit"],
            "licence": country["licence"],
            # A copy kept by an earlier version has none, and says so until it is a day old
            "bounds": country.get("boxes"),
            "coordinator_class": coordinator,
        },
    )
    offers = country["offers"]
    return through_service(
        provider,
        ServiceCountry(
            country["code"],
            has_levels="levels" in offers,
            has_days="days" in offers,
            has_details="details" in offers,
            has_floods="floods" in offers,
        ),
    )


class Catalogue:
    """The service's countries: the copy kept on disk, and a newer one once a day."""

    def __init__(self, hass: HomeAssistant) -> None:
        self.countries: list[dict[str, Any]] = []
        self._hass = hass
        self._store: Store[dict[str, Any]] = Store(hass, STORAGE_VERSION, STORAGE_KEY)
        self._read: datetime | None = None
        self._is_loaded = False
        self._lock = asyncio.Lock()

    @property
    def is_current(self) -> bool:
        """Whether the service has said lately which countries it has."""
        return self._read is not None and dt_util.utcnow() - self._read < CATALOGUE_TTL

    def issuer(self, code: str) -> Issuer | None:
        """Who warns at the stations of a country, None where the service reads nobody."""
        known = next((each for each in self.countries if each["code"] == code), {})
        return Issuer(**issuer) if (issuer := known.get(ISSUER)) else None

    def offers(self, code: str) -> list[str]:
        """What the service can tell of a country's stations, beyond their readings."""
        known = next((each for each in self.countries if each["code"] == code), {})
        return list(known.get("offers", []))

    async def async_load(self) -> None:
        """Know the countries the service last described, without asking it."""
        if self._is_loaded:
            # Whoever asks the service just now holds the lock, and nobody has to wait for that
            return
        async with self._lock:
            await self._load()

    async def async_refresh(self) -> None:
        """Know the countries the service describes now. When it doesn't answer, the last ones."""
        async with self._lock:
            await self._load()
            if self.is_current:
                return
            now = dt_util.utcnow()
            client = async_get_service(self._hass)
            try:
                described, coverage = await client.described(), await client.coverage()
            except WaterlevelError as err:
                _LOGGER.debug("The service did not describe its countries: %s", err)
                return
            countries = await self._hass.async_add_executor_job(
                parse_catalogue, described, coverage
            )
            self._read = now
            self._know(countries)
            await self._store.async_save({"read": now.isoformat(), "countries": countries})

    async def _load(self) -> None:
        if self._is_loaded:
            return
        if stored := await self._store.async_load():
            if all(ISSUER in country for country in stored["countries"]):
                self._read = dt_util.parse_datetime(stored["read"])
            self._know(stored["countries"])
        self._is_loaded = True

    def _know(self, countries: list[dict[str, Any]]) -> None:
        self.countries = countries
        for country in countries:
            if country["code"] not in CODES_KNOWN:
                COUNTRY_PROVIDERS[country["code"]] = described_provider(country)


DATA_CATALOGUE: HassKey[Catalogue] = HassKey(STORAGE_KEY)


def async_get_catalogue(hass: HomeAssistant) -> Catalogue:
    """The one catalogue, made on first use: the setup steps need it before there is an entry."""
    if DATA_CATALOGUE not in hass.data:
        hass.data[DATA_CATALOGUE] = Catalogue(hass)
    return hass.data[DATA_CATALOGUE]


async def async_know_countries(
    hass: HomeAssistant, entry: ConfigEntry[Any], sources: set[str]
) -> None:
    """Learn from the service about the countries that only it can describe."""
    if not sources - NAMED_PROVIDERS.keys():
        return
    catalogue = async_get_catalogue(hass)
    await catalogue.async_load()
    if sources - COUNTRY_PROVIDERS.keys():
        await catalogue.async_refresh()
        return
    # What is stored is enough to start with. A changed credit or licence is used from next time
    entry.async_create_background_task(hass, catalogue.async_refresh(), f"{DOMAIN} countries")
