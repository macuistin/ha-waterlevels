"""Tests for the setup and Add station steps."""

from __future__ import annotations

from http import HTTPStatus
from typing import Any
from unittest.mock import patch
from xml.etree import ElementTree

from homeassistant import config_entries
from homeassistant.config_entries import ConfigSubentry
from homeassistant.const import CONF_LOCATION, CONF_RADIUS
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry
from pytest_homeassistant_custom_component.test_util.aiohttp import AiohttpClientMocker

from custom_components.water_levels.api import WaterlevelError
from custom_components.water_levels.config_flow import WaterlevelConfigFlow
from custom_components.water_levels.const import DOMAIN
from custom_components.water_levels.country_map import COUNTRY_MAP_URL
from custom_components.water_levels.search import start_location
from custom_components.water_levels.service_catalogue import async_get_catalogue

from .fake_country import STATIONS, FakeProvider, country_entry
from .fake_service import FakeService
from .flows import listed, options, pick, start, start_map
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
STATIONS_PATH = "/v2/sources/{country}/stations"


def _added(result: dict[str, Any]) -> ConfigSubentry:
    """The one station a finished flow created with its entry."""
    (subentry,) = result["result"].subentries.values()
    return subentry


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
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": "user"})
    location = next(key for key in result["data_schema"].schema if key == "location")
    assert location.default() == {"latitude": 52.55, "longitude": -6.97, "radius": 15000}

    result = await hass.config_entries.flow.async_configure(result["flow_id"], EVERYWHERE)
    distances = [
        float(each["label"].split(", ")[-2].removesuffix(" km")) for each in options(result)
    ]
    assert distances == sorted(distances)
    assert sorted(listed(result)) == ["ea:3400TH", "opw:14019", "opw:14029", "sepa:234253"]

    result = await pick(hass, result["flow_id"], "opw:14029")
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "stations_added"
    assert len(entry.subentries) == 2


async def test_the_map_names_the_country_of_each_station(
    hass: HomeAssistant, three_countries: FakeService
) -> None:
    flow_id = await start_map(hass)
    result = await hass.config_entries.flow.async_configure(flow_id, EVERYWHERE)
    labels = {each["value"]: each["label"] for each in options(result)}
    assert labels["opw:14029"].startswith("Graiguenamanagh (14029), ")
    assert labels["opw:14029"].endswith(" km, Ireland")
    assert labels["ea:3400TH"].startswith("Kingston, River Thames (3400TH), ")
    assert labels["ea:3400TH"].endswith("England")
    assert labels["sepa:234253"].endswith("Scotland")


async def test_the_map_asks_only_the_countries_the_circle_reaches(
    hass: HomeAssistant, three_countries: FakeService, aioclient_mock: AiohttpClientMocker
) -> None:
    flow_id = await start_map(hass)
    result = await hass.config_entries.flow.async_configure(flow_id, NEAR_GRAIGUE)
    assert listed(result) == ["opw:14029", "opw:14019"]
    asked = {call[1].path for call in aioclient_mock.mock_calls}
    assert STATIONS_PATH.format(country="opw") in asked
    assert STATIONS_PATH.format(country="ea") not in asked


async def test_the_map_far_from_every_country(hass: HomeAssistant) -> None:
    flow_id = await start_map(hass)
    far = {CONF_LOCATION: {"latitude": 0.0, "longitude": 0.0, CONF_RADIUS: 1000}}
    result = await hass.config_entries.flow.async_configure(flow_id, far)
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
    await hass.config_entries.flow.async_configure(flow_id, EVERYWHERE)
    result = await pick(hass, flow_id, picked)
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == "Water Levels"
    assert result["data"] == {"entry_kind": "shared"}
    assert result["result"].unique_id == "shared_stations"
    assert _added(result).unique_id == picked.replace(":", "_")
    # The map gave the station's name
    assert _added(result).title == title


async def test_stations_of_two_countries_are_added_at_once(
    hass: HomeAssistant, three_countries: FakeService
) -> None:
    flow_id = await start_map(hass)
    await hass.config_entries.flow.async_configure(flow_id, EVERYWHERE)
    result = await pick(hass, flow_id, "opw:14029", "ea:3400TH")
    added = {sub.unique_id for sub in result["result"].subentries.values()}
    assert added == {"opw_14029", "ea_3400TH"}


async def test_the_map_skips_a_country_that_is_down(
    hass: HomeAssistant, three_countries: FakeService
) -> None:
    three_countries.statuses[STATIONS_PATH.format(country="opw")] = HTTPStatus.BAD_GATEWAY
    flow_id = await start_map(hass)
    result = await hass.config_entries.flow.async_configure(flow_id, EVERYWHERE)
    assert sorted(listed(result)) == ["ea:3400TH", "sepa:234253"]


async def test_the_map_while_the_service_is_down(hass: HomeAssistant) -> None:
    flow_id = await start_map(hass)
    result = await hass.config_entries.flow.async_configure(flow_id, EVERYWHERE)
    assert result["step_id"] == "user"
    assert result["errors"] == {"base": "country_unreachable"}


async def test_the_map_skips_a_station_from_before_the_shared_entry(
    hass: HomeAssistant, three_countries: FakeService
) -> None:
    # Starting the flow moves it to the shared entry
    old = _own_entry(hass)
    flow_id = await start_map(hass)
    assert old.unique_id == "shared_stations"
    result = await hass.config_entries.flow.async_configure(flow_id, EVERYWHERE)
    assert "ea:3400TH" not in listed(result)


async def test_a_station_the_service_cannot_read_stays_on_the_step(
    hass: HomeAssistant, three_countries: FakeService
) -> None:
    three_countries.series("ea", "3400TH", "level")
    flow_id = await start_map(hass)
    await hass.config_entries.flow.async_configure(flow_id, EVERYWHERE)
    result = await pick(hass, flow_id, "ea:3400TH")
    assert result["step_id"] == "stations"
    assert result["errors"] == {"base": "station_no_data"}


# --- Any country: one entry, a subentry per station --------------------------------------

# The first fake station is here, the second 13 km away, and the third is not in range
FAKELAND = {CONF_LOCATION: {"latitude": 53.0, "longitude": -7.0, CONF_RADIUS: 50000}}


def _map_default(result: Any) -> dict[str, Any]:
    """Where a location form opens."""
    return next(iter(result["data_schema"].schema)).default()


@pytest.mark.usefixtures("fake_country")
async def test_the_shared_entry_is_created_with_its_stations(hass: HomeAssistant) -> None:
    flow_id = await start(hass, "fake")
    result = await hass.config_entries.flow.async_configure(flow_id, FAKELAND)
    assert result["step_id"] == "stations"
    # Closest first, and the station out of range is left out
    assert listed(result) == ["fake:A1", "fake:B2"]
    assert options(result)[0]["label"].startswith("Upper Weir, River Fake (A1), ")

    result = await hass.config_entries.flow.async_configure(
        flow_id, {"stations": ["fake:A1", "fake:B2"]}
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == "Water Levels"
    assert result["data"] == {"entry_kind": "shared"}
    entry = result["result"]
    assert entry.unique_id == "shared_stations"
    subentries = sorted(entry.subentries.values(), key=lambda sub: sub.unique_id)
    assert [sub.unique_id for sub in subentries] == ["fake_A1", "fake_B2"]
    assert subentries[0].subentry_type == "station"
    assert subentries[0].title == "Upper Weir, River Fake"
    assert subentries[0].data["station"] == "A1"


@pytest.mark.usefixtures("fake_country")
async def test_stations_already_added_are_not_listed(hass: HomeAssistant) -> None:
    country_entry(hass, "A1")
    flow_id = await start(hass, "fake")
    result = await hass.config_entries.flow.async_configure(flow_id, FAKELAND)
    assert listed(result) == ["fake:B2"]


@pytest.mark.usefixtures("fake_country")
async def test_a_country_that_has_an_entry_gets_the_stations_added_to_it(
    hass: HomeAssistant,
) -> None:
    entry = country_entry(hass, "A1")
    flow_id = await start(hass, "fake")
    await hass.config_entries.flow.async_configure(flow_id, FAKELAND)
    result = await hass.config_entries.flow.async_configure(flow_id, {"stations": ["fake:B2"]})
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "stations_added"
    assert sorted(sub.unique_id for sub in entry.subentries.values()) == ["fake_A1", "fake_B2"]
    assert len(hass.config_entries.async_entries(DOMAIN)) == 1


@pytest.mark.usefixtures("fake_country")
async def test_choosing_no_station_asks_again(hass: HomeAssistant) -> None:
    flow_id = await start(hass, "fake")
    await hass.config_entries.flow.async_configure(flow_id, FAKELAND)
    result = await hass.config_entries.flow.async_configure(flow_id, {"stations": []})
    assert result["step_id"] == "stations"
    assert result["errors"] == {"base": "no_stations_selected"}


@pytest.mark.usefixtures("fake_country")
async def test_a_country_search_with_nothing_nearby_stays_on_the_step(
    hass: HomeAssistant,
) -> None:
    flow_id = await start(hass, "fake")
    far = {CONF_LOCATION: {"latitude": 48.0, "longitude": -7.0, CONF_RADIUS: 10000}}
    result = await hass.config_entries.flow.async_configure(flow_id, far)
    assert result["step_id"] == "user"
    # The message says how far the nearest station is, and the map moves to it
    assert result["errors"] == {"base": "nearest_station"}
    placeholders = result["description_placeholders"]
    assert placeholders["nearest"] == "Upper Weir, River Fake"
    assert placeholders["distance"] == "556"
    assert _map_default(result) == {"latitude": 53.0, "longitude": -7.0, "radius": 15000}

    # Searching where the map now is finds it
    result = await hass.config_entries.flow.async_configure(
        flow_id, {CONF_LOCATION: _map_default(result)}
    )
    assert result["step_id"] == "stations"


@pytest.mark.usefixtures("fake_country")
async def test_a_country_with_every_station_added_has_no_nearest_to_offer(
    hass: HomeAssistant,
) -> None:
    country_entry(hass, "A1", "B2", "C3")
    flow_id = await start(hass, "fake")
    result = await hass.config_entries.flow.async_configure(flow_id, FAKELAND)
    assert result["step_id"] == "user"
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
        result = await hass.config_entries.flow.async_configure(flow_id, near)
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
    result = await hass.config_entries.flow.async_configure(flow_id, FAKELAND)
    assert result["step_id"] == "user"
    assert result["errors"] == {"base": "country_unreachable"}


@pytest.mark.usefixtures("fake_country")
async def test_the_map_includes_the_other_countries(
    hass: HomeAssistant,
) -> None:
    flow_id = await start_map(hass)
    result = await hass.config_entries.flow.async_configure(flow_id, FAKELAND)
    assert result["step_id"] == "stations"
    assert listed(result) == ["fake:A1", "fake:B2"]
    assert options(result)[0]["label"].endswith(", Fakeland")

    result = await hass.config_entries.flow.async_configure(flow_id, {"stations": ["fake:B2"]})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["result"].unique_id == "shared_stations"
    assert [sub.unique_id for sub in result["result"].subentries.values()] == ["fake_B2"]


@pytest.mark.usefixtures("fake_country")
async def test_the_map_skips_an_other_country_that_is_down(
    hass: HomeAssistant, three_countries: FakeService
) -> None:
    FakeProvider.down = True
    flow_id = await start_map(hass)
    result = await hass.config_entries.flow.async_configure(flow_id, EVERYWHERE)
    assert {value.split(":")[0] for value in listed(result)} == {"opw", "ea", "sepa"}


# --- Add station: a country entry's own button --------------------------------------------


async def _start_add_station(hass: HomeAssistant, entry: MockConfigEntry) -> str:
    result = await hass.config_entries.subentries.async_init(
        (entry.entry_id, "station"), context={"source": config_entries.SOURCE_USER}
    )
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "user"
    assert result["description_placeholders"] == {"country": "Fakeland"}
    return result["flow_id"]


@pytest.mark.usefixtures("fake_country")
async def test_add_station_adds_a_station_to_the_country(hass: HomeAssistant) -> None:
    entry = country_entry(hass, "A1")
    flow_id = await _start_add_station(hass, entry)
    result = await hass.config_entries.subentries.async_configure(flow_id, FAKELAND)
    assert result["step_id"] == "station"
    # The station already added is not listed
    assert listed(result) == ["fake:B2"]

    result = await hass.config_entries.subentries.async_configure(flow_id, {"station": "fake:B2"})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == "Lower Bridge, River Fake"
    assert sorted(sub.unique_id for sub in entry.subentries.values()) == ["fake_A1", "fake_B2"]


@pytest.mark.usefixtures("fake_country")
async def test_add_station_errors_stay_on_the_step(hass: HomeAssistant) -> None:
    entry = country_entry(hass)
    flow_id = await _start_add_station(hass, entry)
    far = {CONF_LOCATION: {"latitude": 48.0, "longitude": -7.0, CONF_RADIUS: 10000}}
    result = await hass.config_entries.subentries.async_configure(flow_id, far)
    assert result["errors"] == {"base": "nearest_station"}
    assert result["description_placeholders"]["nearest"] == "Upper Weir, River Fake"
    assert _map_default(result) == {"latitude": 53.0, "longitude": -7.0, "radius": 15000}


@pytest.mark.usefixtures("fake_country")
async def test_add_station_with_every_station_added_has_no_nearest_to_offer(
    hass: HomeAssistant,
) -> None:
    entry = country_entry(hass, "A1", "B2", "C3")
    flow_id = await _start_add_station(hass, entry)
    result = await hass.config_entries.subentries.async_configure(flow_id, FAKELAND)
    assert result["step_id"] == "user"
    assert result["errors"] == {"base": "no_nearby_stations"}


@pytest.mark.usefixtures("fake_country")
async def test_add_station_when_the_country_is_down(hass: HomeAssistant) -> None:
    entry = country_entry(hass)
    flow_id = await _start_add_station(hass, entry)
    FakeProvider.down = True
    result = await hass.config_entries.subentries.async_configure(flow_id, FAKELAND)
    assert result["step_id"] == "user"
    assert result["errors"] == {"base": "country_unreachable"}


@pytest.mark.usefixtures("fake_country")
async def test_only_a_country_entry_has_an_add_station_button(hass: HomeAssistant) -> None:
    flow = WaterlevelConfigFlow
    assert set(flow.async_get_supported_subentry_types(country_entry(hass))) == {"station"}
    assert flow.async_get_supported_subentry_types(_own_entry(hass)) == {}


@pytest.mark.usefixtures("fake_country")
@pytest.mark.parametrize(
    ("no_data", "down", "error"),
    [(True, False, "station_no_data"), (False, True, "country_unreachable")],
)
async def test_a_station_that_cannot_be_read_stays_on_the_step(
    hass: HomeAssistant, no_data: bool, down: bool, error: str
) -> None:
    flow_id = await start(hass, "fake")
    await hass.config_entries.flow.async_configure(flow_id, FAKELAND)
    FakeProvider.no_data = {"A1"} if no_data else set()
    FakeProvider.down = down
    result = await hass.config_entries.flow.async_configure(flow_id, {"stations": ["fake:A1"]})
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
    entry = country_entry(hass)
    flow_id = await _start_add_station(hass, entry)
    await hass.config_entries.subentries.async_configure(flow_id, FAKELAND)
    FakeProvider.no_data = {"A1"} if no_data else set()
    FakeProvider.down = down
    result = await hass.config_entries.subentries.async_configure(flow_id, {"station": "fake:A1"})
    assert result["step_id"] == "station"
    assert result["errors"] == {"base": error}


@pytest.mark.usefixtures("fake_country")
async def test_the_map_station_that_cannot_be_read_stays_on_the_step(
    hass: HomeAssistant,
) -> None:
    flow_id = await start_map(hass)
    await hass.config_entries.flow.async_configure(flow_id, FAKELAND)
    FakeProvider.no_data = {"A1"}
    result = await hass.config_entries.flow.async_configure(flow_id, {"stations": ["fake:A1"]})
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
