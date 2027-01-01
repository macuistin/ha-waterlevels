"""What the dashboard cards ask of the integration, to find, add and remove stations."""

from __future__ import annotations

from typing import Any

from homeassistant.core import HomeAssistant
from homeassistant.setup import async_setup_component
import pytest
from pytest_homeassistant_custom_component.typing import WebSocketGenerator

from custom_components.water_levels.const import DOMAIN
from custom_components.water_levels.stations import stations_of

from .fake_country import FakeProvider, country_entry
from .fake_service import FakeService

HOME = {"latitude": 53.0, "longitude": -7.0}


@pytest.fixture(autouse=True)
def at_home(hass: HomeAssistant) -> None:
    hass.config.latitude = HOME["latitude"]
    hass.config.longitude = HOME["longitude"]


async def ask(client: Any, command: str, **more: Any) -> dict[str, Any]:
    await client.send_json_auto_id({"type": f"{DOMAIN}/stations/{command}", **more})
    return await client.receive_json()


async def set_up(hass: HomeAssistant, *stations: str) -> Any:
    entry = country_entry(hass, *stations)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry


def refs(entry: Any) -> list[str]:
    return [station.data["station"] for station in stations_of(entry)]


@pytest.mark.usefixtures("fake_country")
async def test_nearby_stations_say_which_are_added(
    hass: HomeAssistant, hass_ws_client: WebSocketGenerator
) -> None:
    await set_up(hass, "A1")
    client = await hass_ws_client(hass)

    result = (await ask(client, "nearby"))["result"]

    assert [(each["ref"], each["added"]) for each in result["stations"]] == [
        ("A1", True),
        ("B2", False),
    ]
    assert result["stations"][1]["river"] == "River Fake"
    assert result["stations"][1]["distance"] > 0


@pytest.mark.usefixtures("fake_country")
async def test_an_area_of_the_map_is_searched(
    hass: HomeAssistant, hass_ws_client: WebSocketGenerator
) -> None:
    await set_up(hass)
    client = await hass_ws_client(hass)

    result = (await ask(client, "nearby", latitude=60.0, longitude=10.0, radius=5000))["result"]

    assert [each["ref"] for each in result["stations"]] == ["C3"]


@pytest.mark.usefixtures("fake_country")
async def test_stations_are_found_by_name(
    hass: HomeAssistant, hass_ws_client: WebSocketGenerator
) -> None:
    await set_up(hass, "A1")
    client = await hass_ws_client(hass)

    found = (await ask(client, "search", name="weir", countries=["fake"]))["result"]
    nothing = (await ask(client, "search", name="", countries=["fake"]))["result"]

    assert [each["ref"] for each in found["stations"]] == ["A1"]
    assert nothing == {"stations": [], "error": "Type a name and choose at least one country."}


@pytest.mark.usefixtures("fake_country")
async def test_a_source_that_is_down_is_said(
    hass: HomeAssistant, hass_ws_client: WebSocketGenerator
) -> None:
    await set_up(hass)
    client = await hass_ws_client(hass)
    FakeProvider.down = True

    result = (await ask(client, "search", name="weir", countries=["fake"]))["result"]
    added = (await ask(client, "add", country="fake", ref="B2"))["result"]

    assert result["stations"] == []
    assert "Could not reach" in result["error"]
    assert "Could not reach" in added["error"]


@pytest.mark.usefixtures("fake_country")
async def test_a_station_is_added_once_and_removed(
    hass: HomeAssistant, hass_ws_client: WebSocketGenerator
) -> None:
    entry = await set_up(hass, "A1")
    client = await hass_ws_client(hass)

    for _ in range(2):
        assert "error" not in (await ask(client, "add", country="fake", ref="B2"))["result"]
    await hass.async_block_till_done()
    assert refs(entry) == ["A1", "B2"]
    assert hass.states.get("sensor.lower_bridge_water_level").state == "0.5"

    await ask(client, "remove", unique_id="fake_B2")
    await ask(client, "remove", unique_id="fake_nothing")
    await hass.async_block_till_done()
    assert refs(entry) == ["A1"]
    assert hass.states.get("sensor.lower_bridge_water_level") is None


@pytest.mark.usefixtures("fake_country")
async def test_a_station_that_cannot_be_read_says_why(
    hass: HomeAssistant, hass_ws_client: WebSocketGenerator
) -> None:
    entry = await set_up(hass, "A1")
    client = await hass_ws_client(hass)
    FakeProvider.no_data = {"B2"}

    unread = (await ask(client, "add", country="fake", ref="B2"))["result"]
    unlisted = (await ask(client, "add", country="fake", ref="Z9"))["result"]
    unknown = (await ask(client, "add", country="nowhere", ref="B2"))["result"]

    assert unread["error"].startswith("No recent reading was found for Lower Bridge")
    assert "Z9" in unlisted["error"]
    assert unknown["error"]
    assert refs(entry) == ["A1"]


async def test_the_options_give_the_countries_and_the_room_left(
    hass: HomeAssistant, hass_ws_client: WebSocketGenerator, service: FakeService
) -> None:
    await async_setup_component(hass, DOMAIN, {})
    client = await hass_ws_client(hass)

    result = (await ask(client, "options"))["result"]

    assert result["home"] == HOME
    assert result["count"] == 0
    assert result["most"] == 10
    assert {"opw", "ea", "sepa"} <= {each["value"] for each in result["countries"]}


async def test_the_room_left_is_unknown_without_the_service(
    hass: HomeAssistant, hass_ws_client: WebSocketGenerator, service: FakeService
) -> None:
    service.says_its_limits = False
    await async_setup_component(hass, DOMAIN, {})
    client = await hass_ws_client(hass)

    assert (await ask(client, "options"))["result"]["most"] is None


@pytest.mark.usefixtures("every_country")
async def test_stations_of_the_service_say_what_they_measure(
    hass: HomeAssistant, hass_ws_client: WebSocketGenerator, service: FakeService
) -> None:
    service.stations(
        "ea",
        {
            "id": "3400TH",
            "name": "Kingston",
            "lat": 53.0,
            "lon": -7.0,
            "sensors": ["level", "flow"],
            "river": "River Thames",
        },
    )
    await async_setup_component(hass, DOMAIN, {})
    client = await hass_ws_client(hass)

    result = (await ask(client, "search", name="kingston", countries=["ea"]))["result"]

    assert result["stations"][0]["measures"] == ["Water Level", "Discharge"]
    assert result["stations"][0]["counts"] is True


@pytest.mark.parametrize(
    ("command", "fields"),
    [
        ("options", {}),
        ("nearby", {}),
        ("search", {"name": "bridge", "countries": ["opw"]}),
        ("add", {"country": "opw", "ref": "00001"}),
        ("remove", {"unique_id": "opw_00001"}),
    ],
)
async def test_only_an_admin_is_answered(
    hass: HomeAssistant,
    hass_ws_client: WebSocketGenerator,
    hass_read_only_access_token: str,
    command: str,
    fields: dict[str, Any],
) -> None:
    await async_setup_component(hass, DOMAIN, {})
    client = await hass_ws_client(hass, hass_read_only_access_token)

    answer = await ask(client, command, **fields)

    assert not answer["success"]
    assert answer["error"]["code"] == "unauthorized"


@pytest.mark.usefixtures("fake_country")
async def test_an_entry_that_is_not_loaded_is_loaded_with_the_station(
    hass: HomeAssistant, hass_ws_client: WebSocketGenerator
) -> None:
    await async_setup_component(hass, DOMAIN, {})
    entry = country_entry(hass)
    client = await hass_ws_client(hass)

    await ask(client, "add", country="fake", ref="B2")
    await hass.async_block_till_done()

    assert refs(entry) == ["B2"]
    assert hass.states.get("sensor.lower_bridge_water_level").state == "0.5"
