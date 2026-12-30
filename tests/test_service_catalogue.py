"""The countries only the service describes, and the outlines it draws them with."""

from __future__ import annotations

from datetime import timedelta
from typing import Any

from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
import pytest

from custom_components.water_levels.country import COUNTRY_PROVIDERS
from custom_components.water_levels.outlines import box_of, boxes_of, outline_of
from custom_components.water_levels.service_catalogue import (
    STORAGE_KEY,
    Catalogue,
    parse_catalogue,
)

from .common import coordinator
from .fake_service import FakeService
from .flows import configure, listed, options, pick, start_map
from .service_stations import set_up, shared_entry, stored_station

SQUARE = [[[[10.0, 60.0], [12.0, 60.0], [12.0, 62.0], [10.0, 62.0], [10.0, 60.0]]]]
ATLANTIS = {
    "code": "atlantis",
    "country": "AT",
    "name": {"en": "Atlantis", "de": "Atlantis"},
    "publisher": "Atlantis Water Board",
    "credit": "Data: Atlantis Water Board. The app rounds the levels.",
    "licence": {"title": "CC BY 4.0"},
    "website": "https://water.example",
    "cadenceSeconds": 3600,
    "offers": ["levels", "days"],
}
WEIR = {"id": "W1", "name": "Weir", "lat": 61.0, "lon": 11.0, "sensors": ["level", "flow"]}
NEAR_THE_WEIR = {"location": {"latitude": 61.0, "longitude": 11.0, "radius": 5000}}


def _coverage(area: Any = SQUARE) -> dict[str, Any]:
    return {"areas": [{"code": "atlantis", "area": area}]}


def _describe(service: FakeService, *countries: dict[str, Any], area: Any = SQUARE) -> None:
    service.know("/v2/sources", {"sources": list(countries)})
    service.know("/v2/coverage", _coverage(area))


# --- Reading the description ----------------------------------------------------------------


def test_a_country_keeps_what_is_used_here() -> None:
    (country,) = parse_catalogue({"sources": [ATLANTIS]}, _coverage())
    assert country == {
        "code": "atlantis",
        "country": "AT",
        "name": "Atlantis",
        "publisher": "Atlantis Water Board",
        # The service writes for its app, and here it is the integration that does it
        "credit": "Data: Atlantis Water Board. Water Levels rounds the levels.",
        "licence": "CC BY 4.0",
        "website": "https://water.example",
        "cadence": 3600,
        "offers": ["levels", "days"],
        "boxes": [(59.6, 9.6, 62.4, 12.4)],
        "outline": "M100,-600L120,-600L120,-620L100,-620L100,-600Z",
        "issuer": None,
    }


@pytest.mark.parametrize(
    "broken",
    [
        {key: value for key, value in ATLANTIS.items() if key != "credit"},
        {**ATLANTIS, "name": "Atlantis"},
        {**ATLANTIS, "cadenceSeconds": "often"},
    ],
)
def test_a_country_that_cant_be_read_is_passed_over(broken: dict[str, Any]) -> None:
    other = {**ATLANTIS, "code": "other"}
    (country,) = parse_catalogue({"sources": [broken, other]}, _coverage())
    assert country["code"] == "other"
    # It has no outline, so it is searched wherever the circle is
    assert (country["boxes"], country["outline"]) == (None, "")


def test_an_outline_leaves_out_what_no_picture_shows() -> None:
    islet = [[[20.0, 60.0], [20.1, 60.0], [20.1, 60.1], [20.0, 60.0]]]
    hole = [[10.5, 60.5], [11.5, 60.5], [11.5, 61.5], [10.5, 60.5]]
    # A point so close to the one before it that it adds nothing
    ring = [[10.0, 60.0], [10.05, 60.0], [12.0, 60.0], [12.0, 62.0], [10.0, 60.0]]
    assert outline_of([[ring, hole], islet]) == "M100,-600L120,-600L120,-620L100,-600Z"
    # An area of nothing but islets is still drawn
    assert outline_of([islet]).startswith("M200,-600")
    assert box_of([[ring], islet]) == (60.0, 10.0, 62.0, 20.1)


def _square(south: float, west: float, size: float = 1.0) -> list[list[list[float]]]:
    north, east = south + size, west + size
    return [[[west, south], [east, south], [east, north], [west, north], [west, south]]]


def test_parts_that_stand_apart_have_a_box_each() -> None:
    mainland, near, far = _square(40.0, 0.0), _square(41.5, 0.0), _square(28.0, -18.0)
    assert boxes_of([mainland, far, near], 0.5) == [
        (27.5, -18.5, 29.5, -16.5),
        (39.5, -0.5, 43.0, 1.5),
    ]


def test_a_box_that_joins_two_others_makes_them_one() -> None:
    left, right, between = _square(0.0, 0.0), _square(0.0, 3.0), _square(0.0, 1.0, 2.0)
    assert boxes_of([left, right, between], 0.0) == [(0.0, 0.0, 2.0, 4.0)]


# --- Keeping it -----------------------------------------------------------------------------


async def test_the_countries_are_kept_and_asked_for_once_a_day(
    hass: HomeAssistant, service: FakeService, hass_storage: dict[str, Any], freezer: Any
) -> None:
    _describe(service, ATLANTIS)
    catalogue = Catalogue(hass)
    await catalogue.async_refresh()
    assert [country["code"] for country in catalogue.countries] == ["atlantis"]
    assert COUNTRY_PROVIDERS["atlantis"].country_name == "Atlantis"
    assert hass_storage[STORAGE_KEY]["data"]["countries"][0]["name"] == "Atlantis"

    _describe(service, {**ATLANTIS, "publisher": "Atlantis Rivers"})
    freezer.tick(timedelta(hours=23))
    await catalogue.async_refresh()
    assert COUNTRY_PROVIDERS["atlantis"].publisher == "Atlantis Water Board"
    freezer.tick(timedelta(hours=2))
    await catalogue.async_refresh()
    assert COUNTRY_PROVIDERS["atlantis"].publisher == "Atlantis Rivers"

    # With the service down a day later, the last ones stay
    service.statuses["/v2/sources"] = 503
    freezer.tick(timedelta(days=2))
    await catalogue.async_refresh()
    assert COUNTRY_PROVIDERS["atlantis"].publisher == "Atlantis Rivers"


async def test_a_country_the_integration_knows_keeps_its_own_provider(
    hass: HomeAssistant, service: FakeService
) -> None:
    england = COUNTRY_PROVIDERS["ea"]
    _describe(service, {**ATLANTIS, "code": "ea"})
    catalogue = Catalogue(hass)
    await catalogue.async_refresh()
    assert COUNTRY_PROVIDERS["ea"] is england
    # Its outline is still there to be drawn
    assert len(catalogue.countries) == 1


@pytest.mark.usefixtures("every_country")
async def test_a_country_read_directly_has_no_second_one_from_the_service(
    hass: HomeAssistant, service: FakeService
) -> None:
    _describe(service, {**ATLANTIS, "code": "poland", "country": "PL"})
    await Catalogue(hass).async_refresh()
    polish = [each for each in COUNTRY_PROVIDERS.values() if each.country_code == "PL"]
    assert polish == [COUNTRY_PROVIDERS["imgw"]]


@pytest.mark.parametrize(
    ("cadence", "interval", "stale_hours"),
    [
        # Never asked more often than every quarter of an hour, nor called old within 3 hours
        (300, 15, 3),
        (3600, 60, 4),
        # A gauge that reports once a day is looked at every 3 hours
        (86400, 180, 96),
    ],
)
async def test_a_country_is_read_at_the_pace_of_its_gauges(
    hass: HomeAssistant, service: FakeService, cadence: int, interval: int, stale_hours: int
) -> None:
    _describe(service, {**ATLANTIS, "cadenceSeconds": cadence})
    await Catalogue(hass).async_refresh()
    reader = COUNTRY_PROVIDERS["atlantis"].coordinator_class
    assert reader.default_scan_interval == interval
    assert reader.default_stale_hours == stale_hours


# --- Its stations ---------------------------------------------------------------------------


async def test_a_station_of_a_described_country_is_added_and_read(
    hass: HomeAssistant, service: FakeService
) -> None:
    _describe(service, ATLANTIS)
    service.stations("atlantis", WEIR)
    service.series("atlantis", "W1", "level", 712.4)
    service.series("atlantis", "W1", "flow", 8.0)
    service.know("/v2/sources/atlantis/stations/W1/levels", {"watch": 713.0})
    result = await configure(hass, await start_map(hass), NEAR_THE_WEIR)
    assert listed(result) == ["atlantis:W1"]
    assert options(result)[0]["label"] == "Weir · 0.0 km · Atlantis · W1"

    result = await pick(hass, result["flow_id"], "atlantis:W1")
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done(wait_background_tasks=True)
    entry = result["result"]
    state = hass.states.get("sensor.weir_water_level")
    # Above sea level, so far higher than a river is deep
    assert float(state.state) == 712.4
    assert state.attributes["attribution"].startswith("Data: Atlantis Water Board.")
    station = coordinator(entry)
    assert station.configuration_url == "https://water.example"
    assert station.device_key == "atlantis_W1"
    assert station.manufacturer == "Atlantis Water Board"


async def test_home_assistant_starts_without_a_connection(
    hass: HomeAssistant, service: FakeService, hass_storage: dict[str, Any], freezer: Any
) -> None:
    countries = parse_catalogue({"sources": [ATLANTIS]}, _coverage())
    data = {"read": "2026-10-19T12:00:00+00:00", "countries": countries}
    hass_storage[STORAGE_KEY] = {"version": 1, "key": STORAGE_KEY, "data": data}
    service.statuses["/v2/sources"] = 503
    service.series("atlantis", "W1", "level", 712.4)
    entry = shared_entry(hass, stored_station("atlantis", "W1", "Weir"))
    await set_up(hass, entry)
    assert entry.state is ConfigEntryState.LOADED
    assert hass.states.get("sensor.weir_water_level") is not None


async def test_a_country_nobody_can_describe_yet_is_tried_again(
    hass: HomeAssistant, service: FakeService
) -> None:
    entry = shared_entry(hass, stored_station("atlantis", "W1", "Weir"))
    await set_up(hass, entry)
    assert entry.state is ConfigEntryState.SETUP_RETRY
    # Once the service answers, its stations are there
    _describe(service, ATLANTIS)
    service.series("atlantis", "W1", "level", 712.4)
    await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done(wait_background_tasks=True)
    assert entry.state is ConfigEntryState.LOADED
