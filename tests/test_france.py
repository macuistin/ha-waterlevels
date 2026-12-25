"""Tests for France, read from Hub'Eau's hydrometry API."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any

import aiohttp
from homeassistant.config_entries import ConfigEntryState
from homeassistant.const import CONF_LOCATION, CONF_RADIUS
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers import device_registry as dr
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry
from pytest_homeassistant_custom_component.test_util.aiohttp import AiohttpClientMocker

from custom_components.water_levels.api import Reading, StationNotFound, WaterlevelError
from custom_components.water_levels.const import (
    CONF_AVAILABLE_SENSORS,
    CONF_ENTRY_KIND,
    CONF_SOURCE,
    CONF_STATION,
    CONF_STATION_NAME,
    DOMAIN,
    ENTRY_KIND_COUNTRY,
    HUBEAU_URL,
    SUBENTRY_STATION,
)
from custom_components.water_levels.countries.france.api import (
    HubeauApi,
    parse_observations,
    parse_stations,
)
from custom_components.water_levels.countries.france.coordinator import FranceProvider
from custom_components.water_levels.country import COUNTRY_PROVIDERS, station_coordinators

pytestmark = pytest.mark.usefixtures("real_countries")

STATIONS_URL = f"{HUBEAU_URL}/referentiel/stations"
OBSERVATIONS_URL = f"{HUBEAU_URL}/observations_tr"
PARIS = "F700000103"
YVETTE = "F466000101"


def _station(code: str, name: str, lat: float, lon: float, **extra: Any) -> dict[str, Any]:
    return {
        "code_station": code,
        "libelle_station": name,
        "libelle_cours_eau": "La Seine",
        "libelle_commune": "PARIS 5E ARRONDISSEMENT",
        "latitude_station": lat,
        "longitude_station": lon,
        "en_service": True,
        **extra,
    }


STATIONS = {
    "data": [
        _station(PARIS, "La Seine à Paris (Austerlitz)", 48.84469, 2.36551),
        _station(YVETTE, "L'Yvette à Villebon-sur-Yvette", 48.70117, 2.23396),
        _station("F000000001", "Closed", 48.8, 2.3, en_service=False),
        _station("F000000002", "No position", None, None),
        {"libelle_station": "No code"},
        "junk",
    ]
}


def _obs(code: str, quantity: str, time: str, value: float) -> dict[str, Any]:
    return {
        "code_station": code,
        "grandeur_hydro": quantity,
        "date_obs": time,
        "resultat_obs": value,
    }


# Heights are in millimetres and flows in litres per second
OBSERVATIONS = {
    "data": [
        _obs(PARIS, "H", "2026-10-19T17:45:00Z", 880.0),
        _obs(PARIS, "H", "2026-10-19T18:00:00Z", 900.0),
        _obs(PARIS, "H", "2026-10-19T18:15:00Z", 908.0),
        _obs(PARIS, "Q", "2026-10-19T18:15:00Z", 142000.0),
        _obs(YVETTE, "H", "2026-10-19T18:10:00Z", 350.0),
        _obs(YVETTE, "X", "2026-10-19T18:10:00Z", 1.0),
        _obs(YVETTE, "H", "2026-10-19T18:10:00Z", None),
        _obs(YVETTE, "H", "not a time", 1.0),
        "junk",
    ]
}


def _subentry(code: str, name: str, sensors: list[str]) -> dict[str, Any]:
    return {
        "data": {
            CONF_STATION: code,
            CONF_STATION_NAME: name,
            CONF_AVAILABLE_SENSORS: sensors,
            "latitude": 48.84,
            "longitude": 2.36,
        },
        "subentry_type": SUBENTRY_STATION,
        "title": name,
        "unique_id": f"fr_{code}",
    }


def _entry(hass: HomeAssistant, *stations: tuple[str, str, list[str]]) -> MockConfigEntry:
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="France",
        unique_id="country_fr",
        data={CONF_ENTRY_KIND: ENTRY_KIND_COUNTRY, CONF_SOURCE: "fr"},
        subentries_data=[_subentry(*station) for station in stations],
    )
    entry.add_to_hass(hass)
    return entry


PARIS_STATION = (PARIS, "La Seine à Paris", ["0001", "discharge"])
YVETTE_STATION = (YVETTE, "L'Yvette à Villebon", ["0001"])


async def _setup(hass: HomeAssistant, entry: MockConfigEntry) -> None:
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()


# --- Parsing ------------------------------------------------------------------------------


def test_parse_stations_skips_closed_and_unplaced_stations() -> None:
    stations = parse_stations(STATIONS)
    assert [s["station"] for s in stations] == [PARIS, YVETTE]
    assert stations[0] == {
        "station": PARIS,
        "name": "La Seine à Paris (Austerlitz)",
        "latitude": 48.84469,
        "longitude": 2.36551,
        "river": "La Seine",
        "town": "Paris 5E Arrondissement",
    }


@pytest.mark.parametrize("payload", [None, [], {"data": "x"}, {}])
def test_parse_stations_of_nothing(payload: object) -> None:
    assert parse_stations(payload) == []


def test_parse_observations_converts_units_and_sorts() -> None:
    parsed = parse_observations(OBSERVATIONS)
    time = datetime(2026, 10, 19, 18, 15, tzinfo=UTC)
    assert parsed[PARIS]["H"][-1] == Reading(time, 0.908)
    assert parsed[PARIS]["Q"] == [Reading(time, 142.0)]
    assert [r.value for r in parsed[PARIS]["H"]] == [0.88, 0.9, 0.908]
    # Rows with no value, no time or another quantity are skipped
    assert parsed[YVETTE] == {"H": [Reading(datetime(2026, 10, 19, 18, 10, tzinfo=UTC), 0.35)]}


@pytest.mark.parametrize("payload", [None, {"data": None}, {"data": [1]}])
def test_parse_observations_of_nothing(payload: object) -> None:
    assert parse_observations(payload) == {}


# --- The client ---------------------------------------------------------------------------


async def test_stations_near_asks_for_the_area_and_caps_the_distance(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    aioclient_mock.get(STATIONS_URL, json=STATIONS)
    api = HubeauApi(aioclient_mock_session(hass))
    assert len(await api.stations_near(48.85, 2.35, 250)) == 2
    query = aioclient_mock.mock_calls[0][1].query
    assert query["distance"] == "100.0"
    assert query["latitude"] == "48.85000"
    assert query["en_service"] == "1"


def aioclient_mock_session(hass: HomeAssistant) -> aiohttp.ClientSession:
    from homeassistant.helpers.aiohttp_client import async_get_clientsession

    return async_get_clientsession(hass)


async def test_recent_follows_pages_and_splits_many_stations(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    page_two = f"{OBSERVATIONS_URL}?cursor=abc"
    # Registered first, so the request for the next page matches it
    aioclient_mock.get(page_two, json={"data": [_obs(PARIS, "H", "2026-10-19T18:30:00Z", 910.0)]})
    aioclient_mock.get(
        OBSERVATIONS_URL,
        json={"data": [_obs(PARIS, "H", "2026-10-19T18:15:00Z", 900.0)], "next": page_two},
    )
    api = HubeauApi(aioclient_mock_session(hass))
    codes = [f"F{n:09d}" for n in range(150)]
    since = datetime(2026, 10, 19, 14, 30, tzinfo=UTC)
    got = await api.recent(codes, since)
    # 150 stations go in two requests, and each follows its next page
    queries = [call[1].query for call in aioclient_mock.mock_calls]
    assert len(queries) == 4
    assert queries[0]["date_debut_obs"] == "2026-10-19T14:30:00Z"
    assert queries[0]["code_entite"].count(",") == 99
    assert [r.value for r in got[PARIS]["H"]] == [0.9, 0.91]


async def test_sensors_say_what_a_station_has(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    aioclient_mock.get(OBSERVATIONS_URL, json=OBSERVATIONS)
    api = HubeauApi(aioclient_mock_session(hass))
    now = datetime(2026, 10, 19, 18, 30, tzinfo=UTC)
    assert await api.sensors(PARIS, now) == ["0001", "discharge"]
    assert await api.sensors(YVETTE, now) == ["0001"]


async def test_a_silent_or_unknown_station_has_no_sensors(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    aioclient_mock.get(OBSERVATIONS_URL, json=OBSERVATIONS)
    api = HubeauApi(aioclient_mock_session(hass))
    with pytest.raises(StationNotFound):
        await api.sensors("F999999999", datetime(2026, 10, 19, 18, 30, tzinfo=UTC))
    # Its newest reading is a month old
    with pytest.raises(StationNotFound):
        await api.sensors(PARIS, datetime(2026, 11, 19, 18, 30, tzinfo=UTC))


async def test_a_failed_request_is_a_waterlevel_error(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    aioclient_mock.get(OBSERVATIONS_URL, status=500)
    with pytest.raises(WaterlevelError):
        await HubeauApi(aioclient_mock_session(hass)).sensors(PARIS, datetime.now(UTC))


# --- A French station ---------------------------------------------------------------------


async def test_a_station_shows_its_level_and_flow(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    aioclient_mock.get(OBSERVATIONS_URL, json=OBSERVATIONS)
    entry = _entry(hass, PARIS_STATION)
    await _setup(hass, entry)

    assert entry.state is ConfigEntryState.LOADED
    level = hass.states.get("sensor.la_seine_a_paris_water_level")
    assert level.state == "0.908"
    assert level.attributes["last_reported"] == "2026-10-19T18:15:00+00:00"
    assert level.attributes["stale"] is False
    assert hass.states.get("sensor.la_seine_a_paris_discharge").state == "142.0"
    # No thresholds are published, so the flood entities start unknown
    assert hass.states.get("sensor.la_seine_a_paris_flood_stage").state == "unknown"
    devices = dr.async_entries_for_config_entry(dr.async_get(hass), entry.entry_id)
    device = next(d for d in devices if (DOMAIN, f"fr_{PARIS}") in d.identifiers)
    assert device.manufacturer == "Hub'Eau (Eaufrance)"
    assert device.via_device_id is not None


async def test_the_trend_is_worked_out_from_the_last_hours(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    aioclient_mock.get(
        OBSERVATIONS_URL,
        json={
            "data": [
                _obs(PARIS, "H", f"2026-10-19T{hour:02d}:{minute:02d}:00Z", 900.0 + n * 20)
                for n, (hour, minute) in enumerate([(17, 0), (17, 30), (18, 0), (18, 15)])
            ]
        },
    )
    entry = _entry(hass, (PARIS, "La Seine à Paris", ["0001"]))
    await _setup(hass, entry)
    assert entry.runtime_data.coordinators and entry.state is ConfigEntryState.LOADED
    coordinator = station_coordinators(entry)[0][1]
    assert coordinator.data["trend_rate"] > 0


async def test_every_station_is_read_in_one_request(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    aioclient_mock.get(OBSERVATIONS_URL, json=OBSERVATIONS)
    entry = _entry(hass, PARIS_STATION, YVETTE_STATION)
    await _setup(hass, entry)

    assert aioclient_mock.call_count == 1
    codes = aioclient_mock.mock_calls[0][1].query["code_entite"].split(",")
    assert sorted(codes) == [YVETTE, PARIS]
    assert hass.states.get("sensor.l_yvette_a_villebon_water_level").state == "0.35"
    assert hass.states.get("sensor.la_seine_a_paris_water_level").state == "0.908"


async def test_a_failed_feed_keeps_the_last_readings(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker, frozen_now: Any
) -> None:
    aioclient_mock.get(OBSERVATIONS_URL, json=OBSERVATIONS)
    entry = _entry(hass, PARIS_STATION)
    await _setup(hass, entry)

    aioclient_mock.clear_requests()
    aioclient_mock.get(OBSERVATIONS_URL, exc=aiohttp.ClientError("down"))
    frozen_now.tick(timedelta(minutes=15))
    await station_coordinators(entry)[0][1].async_refresh()
    await hass.async_block_till_done()
    assert hass.states.get("sensor.la_seine_a_paris_water_level").state == "0.908"


async def test_a_station_with_no_reading_retries_setup(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    aioclient_mock.get(OBSERVATIONS_URL, json={"data": []})
    entry = _entry(hass, PARIS_STATION)
    await _setup(hass, entry)
    assert entry.state is ConfigEntryState.SETUP_RETRY


async def test_france_is_registered_with_its_own_details() -> None:
    assert COUNTRY_PROVIDERS["fr"] is FranceProvider
    assert FranceProvider.licence == "Licence Ouverte 2.0"


# --- Adding a French station --------------------------------------------------------------

PARIS_AREA = {CONF_LOCATION: {"latitude": 48.85, "longitude": 2.35, CONF_RADIUS: 30000}}


async def test_france_is_added_from_a_search(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    aioclient_mock.get(STATIONS_URL, json=STATIONS)
    aioclient_mock.get(OBSERVATIONS_URL, json=OBSERVATIONS)
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": "user"})
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"next_step_id": "country"}
    )
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"country": "fr"})
    assert result["step_id"] == "country_intro"
    assert "Licence Ouverte 2.0" in result["description_placeholders"]["licence"]
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {})
    result = await hass.config_entries.flow.async_configure(result["flow_id"], PARIS_AREA)
    assert result["step_id"] == "country_stations"
    options = result["data_schema"].schema["stations"].config["options"]
    assert [option["value"] for option in options] == [PARIS, YVETTE]

    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"stations": [PARIS]}
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    entry = result["result"]
    assert entry.unique_id == "country_fr"
    (subentry,) = entry.subentries.values()
    assert subentry.unique_id == f"fr_{PARIS}"
    assert subentry.data[CONF_AVAILABLE_SENSORS] == ["0001", "discharge"]
    assert subentry.data["station_info"] == {
        "details": {"river": "La Seine", "town": "Paris 5E Arrondissement"}
    }


async def test_a_station_with_no_recent_reading_cannot_be_added(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    aioclient_mock.get(STATIONS_URL, json=STATIONS)
    aioclient_mock.get(OBSERVATIONS_URL, json={"data": []})
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": "user"})
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"next_step_id": "country"}
    )
    await hass.config_entries.flow.async_configure(result["flow_id"], {"country": "fr"})
    await hass.config_entries.flow.async_configure(result["flow_id"], {})
    result = await hass.config_entries.flow.async_configure(result["flow_id"], PARIS_AREA)
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"stations": [PARIS]}
    )
    assert result["step_id"] == "country_stations"
    assert result["errors"] == {"base": "station_no_data"}


async def test_an_unknown_address_is_station_not_found(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    aioclient_mock.get(OBSERVATIONS_URL, status=404)
    with pytest.raises(StationNotFound):
        await HubeauApi(aioclient_mock_session(hass)).sensors(PARIS, datetime.now(UTC))
