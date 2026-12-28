"""Tests for the setup and Add station steps."""

from __future__ import annotations

from http import HTTPStatus
from typing import Any
from unittest.mock import patch
from xml.etree import ElementTree

from homeassistant import config_entries
from homeassistant.const import CONF_LOCATION, CONF_RADIUS
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry
from pytest_homeassistant_custom_component.test_util.aiohttp import AiohttpClientMocker

from custom_components.water_levels.api import WaterlevelError
from custom_components.water_levels.const import DOMAIN
from custom_components.water_levels.country_map import COUNTRY_MAP_URL
from custom_components.water_levels.migration import async_migrate_entries
from custom_components.water_levels.search import start_location
from custom_components.water_levels.service_catalogue import async_get_catalogue
from custom_components.water_levels.stations import Station, stations_of

from .fake_country import STATIONS, FakeProvider, country_entry
from .fake_service import FakeService
from .flows import choose, configure, listed, options, pick, start, start_map
from .service_stations import shared_entry, stored_station

pytestmark = pytest.mark.usefixtures("mock_setup_entry")


def _listed_station(ref: str, name: str, lat: float, lon: float, **more: Any) -> dict[str, Any]:
    """A station in the service's list of a country."""
    return {"id": ref, "name": name, "lat": lat, "lon": lon, "sensors": ["level"], **more}


KINGSTON = _listed_station("3400TH", "Kingston", 51.415, -0.309, river="River Thames")
KILPHEDIR = _listed_station("234253", "Kilphedir", 58.137, -3.699, river="Helmsdale")
IRISH_STATIONS = [
    # About 2 km and 11 km from the test home location, and one far away in Donegal
    _listed_station("14029", "Graiguenamanagh", 52.54, -6.95),
    _listed_station("14019", "Levitstown", 52.45, -6.95),
    _listed_station("01041", "Sandy Mills", 54.838318, -7.575758),
]
STATIONS_PATH = "/v2/home-assistant/sources/{country}/stations"


def _added(result: dict[str, Any]) -> Station:
    """The one station a finished flow created with its entry."""
    (subentry,) = stations_of(result["result"])
    return subentry


async def _fake_entry(hass: HomeAssistant, *stations: str) -> MockConfigEntry:
    """The entry with fake stations in it, as it is once Home Assistant has started."""
    entry = country_entry(hass, *stations)
    await async_migrate_entries(hass)
    return entry


def _own_entry(hass: HomeAssistant) -> MockConfigEntry:
    """An English station in an entry of its own, as every station once was."""
    data = {"source": "ea", "station": "3400TH", "station_name": "Kingston"}
    entry = MockConfigEntry(domain=DOMAIN, title="Kingston", unique_id="ea_3400TH", data=data)
    entry.add_to_hass(hass)
    return entry


# --- The map: every country the circle reaches, from one location ------------------------

# The middle of the Irish Sea, with a radius that reaches stations in all three countries
EVERYWHERE = {CONF_LOCATION: {"latitude": 53.5, "longitude": -4.5, CONF_RADIUS: 800000}}
NEAR_GRAIGUE = {CONF_LOCATION: {"latitude": 52.55, "longitude": -6.97, CONF_RADIUS: 20000}}


@pytest.fixture
def three_countries(service: FakeService) -> FakeService:
    """The service lists stations of Ireland, England and Scotland, and reads each."""
    lists = {"opw": IRISH_STATIONS, "ea": [KINGSTON], "sepa": [KILPHEDIR]}
    for country, stations in lists.items():
        service.stations(country, *stations)
        for station in stations:
            service.series(country, station["id"], "level", 1.5)
    return service


async def test_the_map_lists_the_closest_first(
    hass: HomeAssistant, three_countries: FakeService
) -> None:
    hass.config.latitude, hass.config.longitude = 52.55, -6.97
    # Already added, so not listed
    entry = shared_entry(hass, stored_station("opw", "01041", "Sandy Mills"))
    result = await choose(hass, "map")
    assert _map_default(result) == {"latitude": 52.55, "longitude": -6.97, "radius": 15000}

    result = await configure(hass, result["flow_id"], EVERYWHERE)
    distances = [
        float(each["label"].split(" · ")[1].removesuffix(" km")) for each in options(result)
    ]
    assert distances == sorted(distances)
    assert sorted(listed(result)) == ["ea:3400TH", "opw:14019", "opw:14029", "sepa:234253"]

    result = await pick(hass, result["flow_id"], "opw:14029")
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert len(stations_of(entry)) == 2


async def test_the_map_names_the_country_of_each_station(
    hass: HomeAssistant, three_countries: FakeService
) -> None:
    flow_id = await start_map(hass)
    result = await configure(hass, flow_id, EVERYWHERE)
    labels = {each["value"]: each["label"] for each in options(result)}
    assert labels["opw:14029"].startswith("Graiguenamanagh · ")
    assert labels["opw:14029"].endswith(" km · Ireland · 14029")
    assert labels["ea:3400TH"].startswith("Kingston, River Thames · ")
    assert labels["ea:3400TH"].endswith(" · England · 3400TH")
    assert labels["sepa:234253"].endswith(" · Scotland · 234253")


async def test_the_map_asks_only_the_countries_the_circle_reaches(
    hass: HomeAssistant, three_countries: FakeService, aioclient_mock: AiohttpClientMocker
) -> None:
    flow_id = await start_map(hass)
    result = await configure(hass, flow_id, NEAR_GRAIGUE)
    assert listed(result) == ["opw:14029", "opw:14019"]
    asked = {call[1].path for call in aioclient_mock.mock_calls}
    assert STATIONS_PATH.format(country="opw") in asked
    assert STATIONS_PATH.format(country="ea") not in asked


async def test_the_map_far_from_every_country(hass: HomeAssistant) -> None:
    flow_id = await start_map(hass)
    far = {CONF_LOCATION: {"latitude": 0.0, "longitude": 0.0, CONF_RADIUS: 1000}}
    result = await configure(hass, flow_id, far)
    assert result["errors"] == {"base": "no_nearby_stations"}


@pytest.mark.parametrize(
    ("picked", "title"),
    [
        ("opw:14029", "Graiguenamanagh"),
        ("ea:3400TH", "Kingston, River Thames"),
        ("sepa:234253", "Kilphedir, Helmsdale"),
    ],
)
async def test_the_map_creates_the_shared_entry(
    hass: HomeAssistant, three_countries: FakeService, picked: str, title: str
) -> None:
    flow_id = await start_map(hass)
    await configure(hass, flow_id, EVERYWHERE)
    result = await pick(hass, flow_id, picked)
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == "Water Levels"
    assert set(result["data"]) == {"entry_kind", "held_stations", "kept_stations"}
    assert result["result"].unique_id == "shared_stations"
    assert _added(result).unique_id == picked.replace(":", "_")
    # The map gave the station's name
    assert _added(result).title == title


async def test_stations_of_two_countries_are_added_at_once(
    hass: HomeAssistant, three_countries: FakeService
) -> None:
    flow_id = await start_map(hass)
    await configure(hass, flow_id, EVERYWHERE)
    result = await pick(hass, flow_id, "opw:14029", "ea:3400TH")
    added = {sub.unique_id for sub in stations_of(result["result"])}
    assert added == {"opw_14029", "ea_3400TH"}


async def test_the_map_skips_a_country_that_is_down(
    hass: HomeAssistant, three_countries: FakeService
) -> None:
    three_countries.statuses["/v2/sources/opw/stations"] = HTTPStatus.BAD_GATEWAY
    flow_id = await start_map(hass)
    result = await configure(hass, flow_id, EVERYWHERE)
    assert sorted(listed(result)) == ["ea:3400TH", "sepa:234253"]


async def test_the_map_while_the_service_is_down(hass: HomeAssistant) -> None:
    flow_id = await start_map(hass)
    result = await configure(hass, flow_id, EVERYWHERE)
    assert result["step_id"] == "map"
    assert result["errors"] == {"base": "country_unreachable"}


async def test_the_map_skips_a_station_from_before_the_shared_entry(
    hass: HomeAssistant, three_countries: FakeService
) -> None:
    # One that could not be moved is still an entry of its own
    shared_entry(hass)
    _own_entry(hass)
    flow_id = await start_map(hass)
    result = await configure(hass, flow_id, EVERYWHERE)
    assert "ea:3400TH" not in listed(result)


async def test_a_station_the_service_cannot_read_stays_on_the_step(
    hass: HomeAssistant, three_countries: FakeService
) -> None:
    three_countries.series("ea", "3400TH", "level")
    flow_id = await start_map(hass)
    await configure(hass, flow_id, EVERYWHERE)
    result = await pick(hass, flow_id, "ea:3400TH")
    assert result["step_id"] == "stations"
    assert result["errors"] == {"base": "station_no_data"}


# --- Any country: one entry that holds every station --------------------------------------

# The first fake station is here, the second 13 km away, and the third is not in range
FAKELAND = {CONF_LOCATION: {"latitude": 53.0, "longitude": -7.0, CONF_RADIUS: 50000}}


def _map_default(result: Any) -> dict[str, Any]:
    """Where a location form opens."""
    return next(iter(result["data_schema"].schema)).default()


@pytest.mark.usefixtures("fake_country")
async def test_the_shared_entry_is_created_with_its_stations(hass: HomeAssistant) -> None:
    flow_id = await start(hass, "fake")
    result = await configure(hass, flow_id, FAKELAND)
    assert result["step_id"] == "stations"
    # Closest first, and the station out of range is left out
    assert listed(result) == ["fake:A1", "fake:B2"]
    assert options(result)[0]["label"].startswith("Upper Weir, River Fake · ")

    result = await configure(hass, flow_id, {"stations": ["fake:A1", "fake:B2"]})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == "Water Levels"
    assert set(result["data"]) == {"entry_kind", "held_stations", "kept_stations"}
    entry = result["result"]
    assert entry.unique_id == "shared_stations"
    upper, lower = stations_of(entry)
    assert [upper.unique_id, lower.unique_id] == ["fake_A1", "fake_B2"]
    assert upper.title == "Upper Weir, River Fake"
    assert upper.data["station"] == "A1"
    # Nothing is a subentry, so the integration's page has one row for each station
    assert not entry.subentries


@pytest.mark.usefixtures("fake_country")
async def test_stations_already_added_are_not_listed(hass: HomeAssistant) -> None:
    await _fake_entry(hass, "A1")
    flow_id = await start(hass, "fake")
    result = await configure(hass, flow_id, FAKELAND)
    assert listed(result) == ["fake:B2"]


@pytest.mark.usefixtures("fake_country")
async def test_add_station_adds_several_stations_at_once(hass: HomeAssistant) -> None:
    entry = await _fake_entry(hass, "A1")
    flow_id = await start(hass, "fake")
    wide = {CONF_LOCATION: {**FAKELAND[CONF_LOCATION], CONF_RADIUS: 3000000}}
    await configure(hass, flow_id, wide)
    result = await configure(hass, flow_id, {"stations": ["fake:B2", "fake:C3"]})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    added = sorted(sub.unique_id for sub in stations_of(entry))
    assert added == ["fake_A1", "fake_B2", "fake_C3"]
    assert len(hass.config_entries.async_entries(DOMAIN)) == 1


async def test_setup_is_refused_once_there_is_an_entry(hass: HomeAssistant) -> None:
    shared_entry(hass)
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "single_instance_allowed"


@pytest.mark.usefixtures("fake_country")
async def test_choosing_no_station_asks_again(hass: HomeAssistant) -> None:
    flow_id = await start(hass, "fake")
    await configure(hass, flow_id, FAKELAND)
    result = await configure(hass, flow_id, {"stations": []})
    assert result["step_id"] == "stations"
    assert result["errors"] == {"base": "no_stations_selected"}


@pytest.mark.usefixtures("fake_country")
async def test_a_country_search_with_nothing_nearby_stays_on_the_step(
    hass: HomeAssistant,
) -> None:
    flow_id = await start(hass, "fake")
    far = {CONF_LOCATION: {"latitude": 48.0, "longitude": -7.0, CONF_RADIUS: 10000}}
    result = await configure(hass, flow_id, far)
    assert result["step_id"] == "map"
    # The message says how far the nearest station is, and the map moves to it
    assert result["errors"] == {"base": "nearest_station"}
    placeholders = result["description_placeholders"]
    assert placeholders["nearest"] == "Upper Weir, River Fake"
    assert placeholders["distance"] == "556"
    assert _map_default(result) == {"latitude": 53.0, "longitude": -7.0, "radius": 15000}

    # Searching where the map now is finds it
    result = await configure(hass, flow_id, {CONF_LOCATION: _map_default(result)})
    assert result["step_id"] == "stations"


@pytest.mark.usefixtures("fake_country")
async def test_a_country_with_every_station_added_has_no_nearest_to_offer(
    hass: HomeAssistant,
) -> None:
    await _fake_entry(hass, "A1", "B2", "C3")
    flow_id = await start(hass, "fake")
    result = await configure(hass, flow_id, FAKELAND)
    assert result["step_id"] == "map"
    assert result["errors"] == {"base": "no_nearby_stations"}
    # The map stays where the user put it
    assert _map_default(result) == FAKELAND[CONF_LOCATION]


@pytest.mark.usefixtures("fake_country")
@pytest.mark.parametrize(
    ("wider_fails", "error"), [(False, "nearest_station"), (True, "no_nearby_stations")]
)
async def test_a_source_that_searches_by_radius_is_asked_again_for_the_nearest(
    hass: HomeAssistant, wider_fails: bool, error: str
) -> None:
    searches: list[float] = []

    async def search(self: FakeProvider, latitude: float, longitude: float, radius: float) -> Any:
        searches.append(radius)
        if len(searches) > 1 and wider_fails:
            raise WaterlevelError("down")
        # Like a source that filters by distance itself: only the wide search reaches
        return list(STATIONS.values()) if radius > 100_000 else []

    flow_id = await start(hass, "fake")
    near = {CONF_LOCATION: {"latitude": 53.5, "longitude": -7.0, CONF_RADIUS: 10000}}
    with patch.object(FakeProvider, "async_search", search):
        result = await configure(hass, flow_id, near)
    assert searches == [10000, FakeProvider.nearest_reach]
    assert result["errors"] == {"base": error}


@pytest.mark.parametrize(
    ("home", "bounds", "opens_at"),
    [
        # Home is inside the country: the search opens there
        ((53.2, -7.2), (51.0, -11.0, 56.0, -5.0), (53.2, -7.2, 15000)),
        # Home is abroad: it opens in the middle of the country, with a wider circle
        ((51.2, 3.8), (51.0, -11.0, 56.0, -5.0), (53.5, -8.0, 50000)),
        # A country that says nothing of where it is opens at home
        ((51.2, 3.8), None, (51.2, 3.8, 15000)),
    ],
)
def test_the_search_of_one_countrys_entry_opens_in_the_country(
    hass: HomeAssistant,
    home: tuple[float, float],
    bounds: tuple[float, float, float, float] | None,
    opens_at: tuple[float, float, int],
) -> None:
    hass.config.latitude, hass.config.longitude = home
    with patch.object(FakeProvider, "bounds", bounds):
        opened = start_location(hass, FakeProvider)
    latitude, longitude, radius = opens_at
    assert opened == {"latitude": latitude, "longitude": longitude, "radius": radius}


@pytest.mark.usefixtures("fake_country")
async def test_a_country_that_is_down_stays_on_the_step(hass: HomeAssistant) -> None:
    FakeProvider.down = True
    flow_id = await start(hass, "fake")
    result = await configure(hass, flow_id, FAKELAND)
    assert result["step_id"] == "map"
    assert result["errors"] == {"base": "country_unreachable"}


@pytest.mark.usefixtures("fake_country")
async def test_the_map_includes_the_other_countries(
    hass: HomeAssistant,
) -> None:
    flow_id = await start_map(hass)
    result = await configure(hass, flow_id, FAKELAND)
    assert result["step_id"] == "stations"
    assert listed(result) == ["fake:A1", "fake:B2"]
    assert options(result)[0]["label"].endswith(" · Fakeland · A1")

    result = await configure(hass, flow_id, {"stations": ["fake:B2"]})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["result"].unique_id == "shared_stations"
    assert [sub.unique_id for sub in stations_of(result["result"])] == ["fake_B2"]


@pytest.mark.usefixtures("fake_country")
async def test_the_map_skips_an_other_country_that_is_down(
    hass: HomeAssistant, three_countries: FakeService
) -> None:
    FakeProvider.down = True
    flow_id = await start_map(hass)
    result = await configure(hass, flow_id, EVERYWHERE)
    assert {value.split(":")[0] for value in listed(result)} == {"opw", "ea", "sepa"}


# --- Add station: in the entry's Configure ---------------------------------------------------


@pytest.mark.usefixtures("fake_country")
async def test_add_station_adds_a_station_to_the_country(hass: HomeAssistant) -> None:
    entry = await _fake_entry(hass, "A1")
    flow_id = await start(hass, "fake")
    result = await configure(hass, flow_id, FAKELAND)
    assert result["step_id"] == "stations"
    # The station already added is not listed
    assert listed(result) == ["fake:B2"]

    result = await configure(hass, flow_id, {"stations": ["fake:B2"]})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert [each.title for each in stations_of(entry)] == ["Upper Weir", "Lower Bridge, River Fake"]
    assert [each.unique_id for each in stations_of(entry)] == ["fake_A1", "fake_B2"]
    # The settings are left as they were
    assert entry.options == {}


@pytest.mark.usefixtures("fake_country")
async def test_add_station_errors_stay_on_the_step(hass: HomeAssistant) -> None:
    await _fake_entry(hass)
    flow_id = await start(hass, "fake")
    far = {CONF_LOCATION: {"latitude": 48.0, "longitude": -7.0, CONF_RADIUS: 10000}}
    result = await configure(hass, flow_id, far)
    assert result["errors"] == {"base": "nearest_station"}
    assert result["description_placeholders"]["nearest"] == "Upper Weir, River Fake"
    assert _map_default(result) == {"latitude": 53.0, "longitude": -7.0, "radius": 15000}


@pytest.mark.usefixtures("fake_country")
async def test_add_station_with_every_station_added_has_no_nearest_to_offer(
    hass: HomeAssistant,
) -> None:
    await _fake_entry(hass, "A1", "B2", "C3")
    flow_id = await start(hass, "fake")
    result = await configure(hass, flow_id, FAKELAND)
    assert result["step_id"] == "map"
    assert result["errors"] == {"base": "no_nearby_stations"}


@pytest.mark.usefixtures("fake_country")
async def test_add_station_when_the_country_is_down(hass: HomeAssistant) -> None:
    await _fake_entry(hass)
    flow_id = await start(hass, "fake")
    FakeProvider.down = True
    result = await configure(hass, flow_id, FAKELAND)
    assert result["step_id"] == "map"
    assert result["errors"] == {"base": "country_unreachable"}


@pytest.mark.usefixtures("fake_country")
async def test_an_entry_an_earlier_version_left_has_only_the_settings(hass: HomeAssistant) -> None:
    # A station that could not be moved takes no more stations
    result = await hass.config_entries.options.async_init(_own_entry(hass).entry_id)
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "settings"


@pytest.mark.usefixtures("fake_country")
@pytest.mark.parametrize(
    ("no_data", "down", "error"),
    [(True, False, "station_no_data"), (False, True, "country_unreachable")],
)
async def test_a_station_that_cannot_be_read_stays_on_the_step(
    hass: HomeAssistant, no_data: bool, down: bool, error: str
) -> None:
    flow_id = await start(hass, "fake")
    await configure(hass, flow_id, FAKELAND)
    FakeProvider.no_data = {"A1"} if no_data else set()
    FakeProvider.down = down
    result = await configure(hass, flow_id, {"stations": ["fake:A1"]})
    assert result["step_id"] == "stations"
    assert result["errors"] == {"base": error}


@pytest.mark.usefixtures("fake_country")
@pytest.mark.parametrize(
    ("no_data", "down", "error"),
    [(True, False, "station_no_data"), (False, True, "country_unreachable")],
)
async def test_add_station_for_a_station_that_cannot_be_read(
    hass: HomeAssistant, no_data: bool, down: bool, error: str
) -> None:
    await _fake_entry(hass)
    flow_id = await start(hass, "fake")
    await configure(hass, flow_id, FAKELAND)
    FakeProvider.no_data = {"A1"} if no_data else set()
    FakeProvider.down = down
    result = await configure(hass, flow_id, {"stations": ["fake:A1"]})
    assert result["step_id"] == "stations"
    assert result["errors"] == {"base": error}


@pytest.mark.usefixtures("fake_country")
async def test_the_map_station_that_cannot_be_read_stays_on_the_step(
    hass: HomeAssistant,
) -> None:
    flow_id = await start_map(hass)
    await configure(hass, flow_id, FAKELAND)
    FakeProvider.no_data = {"A1"}
    result = await configure(hass, flow_id, {"stations": ["fake:A1"]})
    assert result["step_id"] == "stations"
    assert result["errors"] == {"base": "station_no_data"}


async def test_the_country_picture_shows_what_the_service_covers(
    hass: HomeAssistant, hass_client_no_auth: Any
) -> None:
    # Opening setup twice serves it once
    await start_map(hass)
    await start_map(hass)
    client = await hass_client_no_auth()
    response = await client.get(COUNTRY_MAP_URL)
    assert response.status == 200
    assert response.headers["Content-Type"].startswith("image/svg+xml")
    before = await response.text()
    ElementTree.fromstring(before)

    # A country the service adds later is in it with no new version
    async_get_catalogue(hass).countries = [{"outline": "M1,-2L3,-4L5,-6Z"}]
    after = await (await client.get(COUNTRY_MAP_URL)).text()
    assert "M1,-2L3,-4L5,-6Z" in after
    assert "M1,-2L3,-4L5,-6Z" not in before


# --- Nearest to home, and by name ----------------------------------------------------------


@pytest.mark.usefixtures("fake_country")
async def test_nearest_to_home_lists_the_closest_stations(hass: HomeAssistant) -> None:
    hass.config.latitude, hass.config.longitude = 53.0, -7.0
    result = await choose(hass, "nearby")
    assert result["step_id"] == "stations"
    # The third is further than the first reach, and nobody had to say how far to look
    assert listed(result) == ["fake:A1", "fake:B2"]
    # A short list is ticked, not opened
    assert result["data_schema"].schema["stations"].config["mode"] == "list"


@pytest.mark.usefixtures("fake_country")
async def test_nearest_to_home_looks_further_when_nothing_is_close(hass: HomeAssistant) -> None:
    # The closest is some 170 km away
    hass.config.latitude, hass.config.longitude = 54.5, -7.0
    result = await choose(hass, "nearby")
    assert listed(result) == ["fake:B2", "fake:A1"]


@pytest.mark.usefixtures("fake_country")
async def test_a_home_far_from_every_station_gets_the_map(hass: HomeAssistant) -> None:
    hass.config.latitude, hass.config.longitude = 48.0, -7.0
    result = await choose(hass, "nearby")
    assert result["step_id"] == "map"
    assert result["errors"] == {"base": "nearest_station"}
    assert _map_default(result) == {"latitude": 53.0, "longitude": -7.0, "radius": 15000}


async def test_a_long_list_is_a_dropdown_to_search(
    hass: HomeAssistant, service: FakeService
) -> None:
    hass.config.latitude, hass.config.longitude = 52.55, -6.97
    many = [_listed_station(f"1{n:04}", f"Weir {n}", 52.55 + n / 1000, -6.97) for n in range(12)]
    service.stations("opw", *many)
    flow_id = await start_map(hass)
    result = await configure(hass, flow_id, NEAR_GRAIGUE)
    assert len(listed(result)) == 12
    assert result["data_schema"].schema["stations"].config["mode"] == "dropdown"

    # Nearest to home offers only the first ten
    result = await choose(hass, "nearby")
    assert len(listed(result)) == 10


def _name_defaults(result: Any) -> dict[str, Any]:
    return {str(key): key.default() for key in result["data_schema"].schema}


async def test_a_name_finds_stations_by_place_or_river(
    hass: HomeAssistant, three_countries: FakeService
) -> None:
    hass.config.country = "GB"
    result = await choose(hass, "name")
    assert result["step_id"] == "name"
    # The countries of the home are chosen already: both that the United Kingdom has here
    assert _name_defaults(result) == {"name": "", "country": ["ea", "sepa"]}

    result = await configure(hass, result["flow_id"], {"name": "thames KING", "country": ["ea"]})
    assert listed(result) == ["ea:3400TH"]
    result = await pick(hass, result["flow_id"], "ea:3400TH")
    assert _added(result).title == "Kingston, River Thames"


async def test_a_name_is_looked_for_in_every_country_chosen(
    hass: HomeAssistant, three_countries: FakeService
) -> None:
    hass.config.latitude, hass.config.longitude = 58.0, -3.7
    three_countries.stations("opw", _listed_station("14029", "Gráig Kíl", 52.54, -6.95))
    result = await choose(hass, "name")
    result = await configure(
        hass, result["flow_id"], {"name": "kil", "country": ["opw", "ea", "sepa"]}
    )
    # Accents don't matter, and the closest to home is first
    assert listed(result) == ["sepa:234253", "opw:14029"]


async def test_the_home_decides_where_a_name_is_looked_for(hass: HomeAssistant) -> None:
    hass.config.country = None
    hass.config.latitude, hass.config.longitude = 53.3, -8.0
    result = await choose(hass, "name")
    assert _name_defaults(result)["country"] == ["opw"]
    labels = [each["label"] for each in result["data_schema"].schema["country"].config["options"]]
    assert labels == ["England", "Ireland", "Scotland"]


@pytest.mark.parametrize(
    ("answer", "error"),
    [
        ({"name": "Shannon", "country": ["opw"]}, "no_station_named"),
        ({"name": " ", "country": ["opw"]}, "name_needed"),
        ({"name": "Graigue", "country": []}, "name_needed"),
    ],
)
async def test_a_name_that_finds_nothing_stays_on_the_step(
    hass: HomeAssistant, three_countries: FakeService, answer: dict[str, Any], error: str
) -> None:
    result = await choose(hass, "name")
    result = await configure(hass, result["flow_id"], answer)
    assert result["step_id"] == "name"
    assert result["errors"] == {"base": error}
    # What was typed is still there
    assert _name_defaults(result) == answer


@pytest.mark.usefixtures("fake_country")
async def test_a_name_skips_a_country_that_is_down(
    hass: HomeAssistant, three_countries: FakeService
) -> None:
    FakeProvider.down = True
    result = await choose(hass, "name")
    flow_id = result["flow_id"]
    result = await configure(hass, flow_id, {"name": "weir", "country": ["fake"]})
    assert result["errors"] == {"base": "country_unreachable"}

    result = await configure(hass, flow_id, {"name": "kingston", "country": ["fake", "ea"]})
    assert listed(result) == ["ea:3400TH"]


@pytest.mark.usefixtures("fake_country")
async def test_add_station_finds_by_name_too(hass: HomeAssistant) -> None:
    entry = await _fake_entry(hass, "A1")
    result = await choose(hass, "name")
    result = await configure(hass, result["flow_id"], {"name": "bridge", "country": ["fake"]})
    assert listed(result) == ["fake:B2"]

    result = await pick(hass, result["flow_id"])
    assert result["errors"] == {"base": "no_stations_selected"}
    result = await pick(hass, result["flow_id"], "fake:B2")
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert len(stations_of(entry)) == 2


@pytest.mark.usefixtures("fake_country")
async def test_add_station_offers_the_nearest_not_yet_added(hass: HomeAssistant) -> None:
    hass.config.latitude, hass.config.longitude = 53.0, -7.0
    await _fake_entry(hass, "A1")
    result = await choose(hass, "nearby")
    assert listed(result) == ["fake:B2"]
