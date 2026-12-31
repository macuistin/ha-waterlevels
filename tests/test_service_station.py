"""Stations found and read through the Water Levels service."""

from __future__ import annotations

import asyncio
from datetime import timedelta
from http import HTTPStatus
from typing import Any

from freezegun.api import FrozenDateTimeFactory
from homeassistant.components.repairs import DOMAIN as REPAIRS_DOMAIN
from homeassistant.config_entries import ConfigEntryState, ConfigSubentryData
from homeassistant.const import CONF_LOCATION, CONF_RADIUS
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers import device_registry as dr, entity_registry as er, issue_registry as ir
from homeassistant.setup import async_setup_component
import pytest
from pytest_homeassistant_custom_component.common import (
    MockConfigEntry,
    async_fire_time_changed,
)
from pytest_homeassistant_custom_component.test_util.aiohttp import (
    AiohttpClientMockResponse,
)

from custom_components.water_levels import read_new, service_country
from custom_components.water_levels.away_from_water import device_model
from custom_components.water_levels.const import DOMAIN
from custom_components.water_levels.country import COUNTRY_PROVIDERS, make_provider
from custom_components.water_levels.diagnostics import async_get_config_entry_diagnostics
from custom_components.water_levels.look_up import LOOK_UP_AGAIN
from custom_components.water_levels.measurements import SENSOR_DESCRIPTIONS
from custom_components.water_levels.providers import NAMED_PROVIDERS
from custom_components.water_levels.read_new import async_read_new_stations
from custom_components.water_levels.service_api import DATA_CLIENT, PASS_URL, ServiceClient
from custom_components.water_levels.service_sensors import (
    SERVICE_SENSORS,
    day_so_far,
    sensor_key,
)
from custom_components.water_levels.stations import async_forget_station, stations_of

from .common import coordinator, device, station, station_ids
from .fake_service import NOW, FakeService
from .flows import configure, open_settings, pick, search, start, start_map
from .service_stations import read_added, set_up, shared_entry, stored_station

pytestmark = pytest.mark.usefixtures("every_country")

KINGSTON = {
    "id": "3400TH",
    "name": "Kingston",
    "lat": 51.415,
    "lon": -0.309,
    "sensors": ["level", "flow", "waterTemperature", "suspendedSediment"],
    "river": "River Thames",
    "page": "7267",
}
NEAR_KINGSTON = {CONF_LOCATION: {"latitude": 51.415, "longitude": -0.309, CONF_RADIUS: 5000}}
GRAIGUE = {
    "id": "14029",
    "name": "Graiguenamanagh",
    "lat": 52.54,
    "lon": -6.95,
    "sensors": ["level", "waterTemperature"],
}


# A station its own publisher is asked for
WARSAW = {
    "source": "imgw",
    "station": "1",
    "station_name": "Warszawa",
    "latitude": 52.2,
    "longitude": 21.0,
    "available_sensors": ["0001"],
}


# --- Adding ------------------------------------------------------------------------------


async def test_a_station_is_found_and_added_through_the_service(
    hass: HomeAssistant, service: FakeService, mock_setup_entry: Any
) -> None:
    service.stations("ea", KINGSTON)
    service.series("ea", "3400TH", "level", 1.5)
    service.know("/v2/sources/ea/stations/3400TH/levels", {"watch": 4.0, "alert": 5.0})
    flow_id = await start(hass, "ea")
    result = await configure(hass, flow_id, NEAR_KINGSTON)
    assert result["step_id"] == "stations"
    result = await configure(hass, flow_id, {"stations": ["ea:3400TH"]})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await read_added(hass, result["result"])
    (added,) = stations_of(result["result"])
    assert added.title == "Kingston, River Thames"
    assert added.unique_id == "ea_3400TH"
    assert added.data == {
        "source": "ea",
        "station": "3400TH",
        "station_name": "Kingston",
        "latitude": 51.415,
        "longitude": -0.309,
        "service_station": "3400TH",
        # What is listed is kept, also when it is silent today
        "available_sensors": ["0001", "discharge", "water_temperature", "suspended_sediment"],
        "measurements": {
            "0001": "level",
            "discharge": "flow",
            "water_temperature": "waterTemperature",
            "suspended_sediment": "suspendedSediment",
        },
        "station_info": {
            "details": {"river": "River Thames"},
            "levels": {"watch": 4.0, "alert": 5.0},
        },
        "rloi_id": "7267",
        "sensors_version": added.data["sensors_version"],
        "wants_past_month": True,
    }


async def _add_kingston(hass: HomeAssistant) -> Any:
    flow_id = await start(hass, "ea")
    await configure(hass, flow_id, NEAR_KINGSTON)
    return await configure(hass, flow_id, {"stations": ["ea:3400TH"]})


async def test_a_station_that_cannot_be_read_yet_is_added_and_read_later(
    hass: HomeAssistant, service: FakeService, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Tried again at once, as the tests' clock stands still
    monkeypatch.setattr(read_new, "READ_AGAIN", timedelta(0))
    service.stations("ea", {**KINGSTON, "sensors": ["level"]})
    service.series("ea", "3400TH", "level", 1.5)
    path = "/v2/sources/ea/stations/3400TH/series?sensor=level"
    service.statuses[path] = HTTPStatus.BAD_GATEWAY
    entry = shared_entry(hass)
    await set_up(hass, entry)
    flow_id = await start(hass, "ea")
    await configure(hass, flow_id, NEAR_KINGSTON)

    result = await configure(hass, flow_id, {"stations": ["ea:3400TH"]})
    await hass.async_block_till_done()

    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert station(entry).data["to_read"] is True
    # It is seen, and can be removed, while it waits
    (device_,) = dr.async_entries_for_config_entry(dr.async_get(hass), entry.entry_id)
    assert (device_.name, device_.identifiers) == ("Kingston", {(DOMAIN, "ea_3400TH")})
    assert hass.states.get("sensor.kingston_water_level") is None

    del service.statuses[path]
    await hass.async_block_till_done(wait_background_tasks=True)

    assert "to_read" not in station(entry).data
    assert hass.states.get("sensor.kingston_water_level").state == "1.5"


async def test_a_station_the_service_no_longer_lists_is_not_waited_for(
    hass: HomeAssistant, service: FakeService
) -> None:
    service.stations("ea", KINGSTON)
    gone = {
        "source": "ea",
        "station": "GONE",
        "station_name": "Gone",
        "latitude": 51.4,
        "longitude": -0.3,
        "to_read": True,
    }
    entry = shared_entry(hass, gone)

    await set_up(hass, entry)

    assert "to_read" not in station(entry).data
    issues = ir.async_get(hass).issues
    assert any(issue_id.startswith("station_not_in_service") for _, issue_id in issues)


async def test_adding_does_not_wait_for_a_slow_publisher(
    hass: HomeAssistant,
    service: FakeService,
    mock_setup_entry: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    service.stations("ea", {**KINGSTON, "sensors": ["level"]})
    flow_id = await start(hass, "ea")
    await configure(hass, flow_id, NEAR_KINGSTON)

    async def _never_answers(*_: Any) -> None:
        await asyncio.Event().wait()

    monkeypatch.setattr(ServiceClient, "newest", _never_answers)
    monkeypatch.setattr(service_country, "REFUSED_WITHIN", 0)

    result = await configure(hass, flow_id, {"stations": ["ea:3400TH"]})

    assert result["type"] is FlowResultType.CREATE_ENTRY


async def test_a_station_removed_while_it_is_read_stays_removed(
    hass: HomeAssistant, service: FakeService
) -> None:
    service.stations("ea", {**KINGSTON, "sensors": ["level"]})
    service.series("ea", "3400TH", "level", 1.5)
    waiting = {"source": "ea", "station": "3400TH", "station_name": "Kingston", "to_read": True}
    entry = shared_entry(hass, waiting)
    provider = make_provider(hass, "ea")
    read = provider.async_station_data

    async def _removed_meanwhile(found: Any) -> dict[str, Any]:
        data = await read(found)
        async_forget_station(hass, entry, station(entry).station_id)
        return data

    provider.async_station_data = _removed_meanwhile  # type: ignore[method-assign]

    await async_read_new_stations(hass, entry, {"ea": provider})

    assert not stations_of(entry)


@pytest.mark.parametrize("answers_its_level", [True, False])
async def test_only_a_station_whose_own_series_all_answered_is_called_silent(
    hass: HomeAssistant,
    service: FakeService,
    mock_setup_entry: Any,
    answers_its_level: bool,
) -> None:
    service.stations("ea", {**KINGSTON, "sensors": ["level", "flow"]})
    service.series("ea", "3400TH", "flow")
    if answers_its_level:
        service.series("ea", "3400TH", "level")

    result = await _add_kingston(hass)

    assert result["type"] is FlowResultType.CREATE_ENTRY
    if not answers_its_level:
        # Not known to be silent, so it waits to be read
        assert stations_of(result["result"])[0].data["to_read"] is True
        return
    await read_added(hass, result["result"])
    added = stations_of(result["result"])[0]
    assert added.data["silent_when_added"] is True
    assert added.data["measurements"] == {"0001": "level", "discharge": "flow"}


async def test_a_silent_station_sets_up_and_is_reported_until_it_reads(
    hass: HomeAssistant, service: FakeService, frozen_now: Any
) -> None:
    service.stations("opw", GRAIGUE)
    service.series("opw", "14029", "level")
    entry = shared_entry(hass, stored_station("opw", "14029", "Graigue", silent_when_added=True))

    await set_up(hass, entry)

    assert entry.state is ConfigEntryState.LOADED
    assert hass.states.get("sensor.graigue_water_level").state == "unknown"
    assert hass.states.get("binary_sensor.graigue_data_stale").state == "on"
    issues = ir.async_get(hass)
    issue_id = f"station_inactive_{entry.entry_id}_{stations_of(entry)[0].station_id}"
    issue = issues.async_get_issue(DOMAIN, issue_id)
    assert issue is not None
    assert issue.is_fixable
    station_id = stations_of(entry)[0].station_id
    assert issue.data == {"entry_id": entry.entry_id, "station_id": station_id}

    service.series("opw", "14029", "level", 1.2)
    frozen_now.tick(timedelta(hours=1))
    async_fire_time_changed(hass)
    await hass.async_block_till_done(wait_background_tasks=True)

    assert hass.states.get("sensor.graigue_water_level").state == "1.2"
    assert issues.async_get_issue(DOMAIN, issue_id) is None


@pytest.mark.parametrize("says_since", [True, False])
async def test_a_silent_station_says_since_when_it_has_been_quiet(
    hass: HomeAssistant, service: FakeService, frozen_now: Any, says_since: bool
) -> None:
    service.stations("ea", {**KINGSTON, "sensors": ["level"]})
    service.series("ea", "3400TH", "level")
    details = {"quiet_since": "2026-07-07"} if says_since else {}
    service.know("/v2/sources/ea/stations/3400TH/details", {"details": details})
    entry = shared_entry(hass, stored_station("ea", "3400TH", "Kingston", silent_when_added=True))

    await set_up(hass, entry)

    stale = hass.states.get("binary_sensor.kingston_data_stale")
    assert stale.attributes.get("quiet_since") == details.get("quiet_since")

    service.series("ea", "3400TH", "level", 1.2)
    frozen_now.tick(timedelta(hours=1))
    async_fire_time_changed(hass)
    await hass.async_block_till_done(wait_background_tasks=True)

    assert "quiet_since" not in hass.states.get("binary_sensor.kingston_data_stale").attributes


async def test_since_when_is_not_kept_with_a_station(
    hass: HomeAssistant, service: FakeService, mock_setup_entry: Any
) -> None:
    service.stations("ea", {**KINGSTON, "sensors": ["level"]})
    service.series("ea", "3400TH", "level")
    service.know(
        "/v2/sources/ea/stations/3400TH/details",
        {"details": {"town": "Kingston", "quiet_since": "2026-07-07"}},
    )
    result = await _add_kingston(hass)

    await read_added(hass, result["result"])

    details = stations_of(result["result"])[0].data["station_info"]["details"]
    assert details == {"town": "Kingston", "river": "River Thames"}


async def test_a_series_the_service_had_no_time_for_is_asked_for_again(
    hass: HomeAssistant, service: FakeService, mock_setup_entry: Any
) -> None:
    service.stations("ea", {**KINGSTON, "sensors": ["level"]})
    service.series("ea", "3400TH", "level", 1.5)
    service.puts_off = {"/v2/sources/ea/stations/3400TH/series?sensor=level"}
    flow_id = await start(hass, "ea")
    await configure(hass, flow_id, NEAR_KINGSTON)

    result = await configure(hass, flow_id, {"stations": ["ea:3400TH"]})

    assert result["type"] is FlowResultType.CREATE_ENTRY


async def test_a_home_can_have_only_so_many_stations(
    hass: HomeAssistant, service: FakeService, mock_setup_entry: Any
) -> None:
    service.max_stations = service.max_stations_while_changing = 2
    service.stations("ea", KINGSTON)
    service.series("ea", "3400TH", "level", 1.5)
    # A station read from its own publisher doesn't count
    entry = shared_entry(
        hass,
        stored_station("opw", "14029", "Graigue"),
        stored_station("opw", "14019", "Levi"),
        WARSAW,
    )
    flow_id = await start(hass, "ea")
    COUNTRY_PROVIDERS.update(NAMED_PROVIDERS)
    await configure(hass, flow_id, NEAR_KINGSTON)
    result = await configure(hass, flow_id, {"stations": ["ea:3400TH"]})
    assert result["errors"] == {"base": "too_many_stations"}
    assert result["description_placeholders"]["limit"] == "2"

    service.max_stations_while_changing = 3
    hass.data[DATA_CLIENT]._limits = None
    result = await configure(hass, flow_id, {"stations": ["ea:3400TH"]})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert len(stations_of(entry)) == 4


async def test_a_service_with_no_room_says_so(hass: HomeAssistant, service: FakeService) -> None:
    service.pass_refusal = AiohttpClientMockResponse(
        "post", PASS_URL, status=403, json={"error": "installations_full"}
    )
    flow_id = await start(hass, "ea")
    result = await configure(hass, flow_id, NEAR_KINGSTON)
    assert result["errors"] == {"base": "service_full"}


async def test_an_irish_station_keeps_the_codes_of_its_sensors(
    hass: HomeAssistant, service: FakeService, mock_setup_entry: Any
) -> None:
    service.stations("opw", GRAIGUE)
    service.series("opw", "14029", "level", 1.5)
    area = {
        CONF_LOCATION: {"latitude": GRAIGUE["lat"], "longitude": GRAIGUE["lon"], "radius": 5000}
    }
    result = await search(hass, "opw", area)
    result = await pick(hass, result["flow_id"], "opw:14029")
    await read_added(hass, result["result"])
    (added,) = stations_of(result["result"])
    assert added.title == "Graiguenamanagh"
    # Levels that fail are left out
    assert added.data["measurements"] == {"0001": "level", "0002": "waterTemperature"}
    assert added.data["station_info"] == {"details": {}}


async def test_a_finnish_station_goes_by_the_place_that_measures(
    hass: HomeAssistant, service: FakeService, mock_setup_entry: Any
) -> None:
    service.stations(
        "finland",
        {
            "id": "FI1",
            "name": "Oulujoki",
            "lat": 65.0,
            "lon": 25.5,
            "sensors": ["level"],
            "level": 1234,
            "flow": 5678,
        },
    )
    service.series("finland", "FI1", "level", 1.5)
    flow_id = await start(hass, "fi")
    area = {CONF_LOCATION: {"latitude": 65.0, "longitude": 25.5, CONF_RADIUS: 5000}}
    result = await configure(hass, flow_id, area)
    result = await configure(hass, flow_id, {"stations": ["fi:1234"]})
    await read_added(hass, result["result"])
    (added,) = stations_of(result["result"])
    assert added.data["station"] == "1234"
    assert added.data["service_station"] == "FI1"


async def test_a_finnish_place_with_no_level_and_no_flow_has_its_own_number(
    hass: HomeAssistant, service: FakeService, mock_setup_entry: Any
) -> None:
    ice = {"id": "ice-77", "name": "Inari", "lat": 65.0, "lon": 25.5, "sensors": []}
    service.stations("finland", {**ice, "alsoMeasured": ["iceThickness"], "iceThickness": 77})
    service.series("finland", "ice-77", "iceThickness", 0.4)
    flow_id = await start(hass, "fi")
    area = {CONF_LOCATION: {"latitude": 65.0, "longitude": 25.5, CONF_RADIUS: 5000}}
    result = await configure(hass, flow_id, area)
    result = await configure(hass, flow_id, {"stations": ["fi:ice-77"]})
    await read_added(hass, result["result"])
    (added,) = stations_of(result["result"])
    assert added.data["station"] == added.data["service_station"] == "ice-77"


async def test_all_that_a_weather_station_is_there_for_is_on(
    hass: HomeAssistant, service: FakeService
) -> None:
    turi = {"id": "place-turi", "name": "Turi", "lat": 58.8, "lon": 25.4, "sensors": []}
    of_the_ground = ["soilMoisture", "soilTemperature", "leafWetness", "snowWaterEquivalent"]
    measured = ["airTemperature", "rainfall", *of_the_ground, "gaugeBattery"]
    service.stations("ea", {**turi, "alsoMeasured": measured})
    for name in measured:
        service.series("ea", "place-turi", name, 2)
    keys = [sensor_key("ea", name) for name in measured]
    await set_up(
        hass, shared_entry(hass, _before("place-turi", "Turi", source="ea", available_sensors=keys))
    )
    assert hass.states.get("sensor.turi_air_temperature").state == "2.0"
    assert hass.states.get("sensor.turi_rainfall").state == "2.0"
    for name in ("soil_moisture", "soil_temperature", "leaf_wetness", "water_in_the_snow"):
        assert hass.states.get(f"sensor.turi_{name}").state in ("2", "2.0"), name
    # The battery is of the gauge, not of the weather
    assert hass.states.get("sensor.turi_battery_voltage") is None


COLOGNE = {"lat": 50.94, "lon": 6.96}
PERTH = {"lat": 56.4, "lon": -3.43}


def _near(place: dict[str, float]) -> dict[str, Any]:
    location = {"latitude": place["lat"], "longitude": place["lon"], CONF_RADIUS: 5000}
    return {CONF_LOCATION: location}


async def test_what_is_not_of_the_river_is_read_too(
    hass: HomeAssistant, service: FakeService
) -> None:
    levels = {"watch": 6.2, "alert": 7.25, "serious": 8.3, "meanLowWater": 1.39}
    service.stations(
        "pegelonline", {**KINGSTON, **COLOGNE, "sensors": ["level"], "alsoMeasured": ["windSpeed"]}
    )
    service.series("pegelonline", "3400TH", "level", 1.5)
    service.know("/v2/sources/pegelonline/stations/3400TH/levels", levels)
    flow_id = await start(hass, "pegelonline")
    await configure(hass, flow_id, _near(COLOGNE))
    result = await configure(hass, flow_id, {"stations": ["pegelonline:3400TH"]})
    await hass.async_block_till_done(wait_background_tasks=True)
    (added,) = stations_of(result["result"])
    assert added.data["measurements"] == {"0001": "level", "wind_speed": "windSpeed"}
    assert coordinator(result["result"]).default_low_water() == 1.39


async def test_a_gauge_that_only_measures_rain_now_waits_for_its_level(
    hass: HomeAssistant, service: FakeService, mock_setup_entry: Any
) -> None:
    service.stations(
        "sepa", {**KINGSTON, **PERTH, "sensors": ["level"], "alsoMeasured": ["rainfall"]}
    )
    service.series("sepa", "3400TH", "rainfall", 0.2)
    flow_id = await start(hass, "sepa")
    await configure(hass, flow_id, _near(PERTH))
    result = await configure(hass, flow_id, {"stations": ["sepa:3400TH"]})
    # Its river level didn't answer, so it isn't known yet whether the gauge is silent
    assert stations_of(result["result"])[0].data["to_read"] is True


async def test_a_place_with_no_river_is_added_and_shown(
    hass: HomeAssistant, service: FakeService
) -> None:
    """A wave buoy has neither a level nor a flow, and nothing it measures is on by default."""
    buoy = {**KINGSTON, **COLOGNE, "alsoMeasured": ["windGust", "significantWaveHeight"]}
    service.stations("pegelonline", {**buoy, "sensors": []})
    service.series("pegelonline", "3400TH", "windGust", 9.5)
    service.series("pegelonline", "3400TH", "significantWaveHeight", 1.2)
    flow_id = await start(hass, "pegelonline")
    await configure(hass, flow_id, _near(COLOGNE))
    result = await configure(hass, flow_id, {"stations": ["pegelonline:3400TH"]})
    entry = result["result"]
    await hass.async_block_till_done(wait_background_tasks=True)
    # The first thing it measures is on, so there is something to see, and says how old it is
    assert hass.states.get("sensor.kingston_wind_gust").state == "34.2"  # km/h
    assert hass.states.get("sensor.kingston_significant_wave_height") is None
    assert hass.states.get("sensor.kingston_last_reading").state == NOW.isoformat()
    assert hass.states.get("binary_sensor.kingston_data_stale").state == "off"
    assert hass.states.get("sensor.kingston_flood_stage") is None

    # Also when it is switched off, the station goes on being read by it
    registry = er.async_get(hass)
    registry.async_update_entity(
        "sensor.kingston_wind_gust", disabled_by=er.RegistryEntryDisabler.USER
    )
    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done(wait_background_tasks=True)
    assert coordinator(entry).last_reading_time == NOW


async def test_an_irish_stations_flow_percentiles_are_looked_up_once(
    hass: HomeAssistant, service: FakeService
) -> None:
    entry = shared_entry(
        hass,
        stored_station(
            "opw",
            "14029",
            "Graiguenamanagh",
            available_sensors=["0001", "discharge"],
            measurements={"0001": "level", "discharge": "flow"},
        ),
    )
    service.series("opw", "14029", "level", 1.5)
    service.series("opw", "14029", "flow", 20.0)
    # The service fails at first, and the station is set up without them
    await set_up(hass, entry)
    assert coordinator(entry).flow_percentiles is None
    record = {"exceeded": {"50": 0.5}, "flowExceeded": {"5": 60.0, "50": 20.0, "95": 5.0}}
    service.know("/v2/sources/opw/stations/14029/record", record)
    await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done(wait_background_tasks=True)
    assert coordinator(entry).flow_percentiles == {"p05": 60.0, "p50": 20.0, "p95": 5.0}
    assert float(hass.states.get("sensor.graiguenamanagh_flow_percentile").state) == 50


# --- Adding to the shared entry -----------------------------------------------------------


async def test_the_shared_entry_adds_a_station_of_any_country(
    hass: HomeAssistant, service: FakeService, mock_setup_entry: Any
) -> None:
    entry = shared_entry(hass)
    flow_id = await start_map(hass)

    # The service and every publisher are down, then nothing is near
    result = await configure(hass, flow_id, NEAR_KINGSTON)
    assert result["errors"] == {"base": "country_unreachable"}
    service.stations("ea")
    result = await configure(hass, flow_id, NEAR_KINGSTON)
    assert result["errors"] == {"base": "no_nearby_stations"}

    # Forget the empty list, as an hour does
    hass.data[DATA_CLIENT]._stations.clear()
    service.stations("ea", KINGSTON)
    result = await configure(hass, flow_id, NEAR_KINGSTON)
    assert result["step_id"] == "stations"
    options = result["data_schema"].schema["stations"].config["options"]
    assert options[0]["label"].endswith(" · England · 3400TH")
    result = await configure(hass, flow_id, {"stations": ["ea:3400TH"]})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert station(entry).unique_id == "ea_3400TH"


# --- Reading ------------------------------------------------------------------------------


@pytest.mark.usefixtures("entity_registry_enabled_by_default")
async def test_an_irish_station_is_read_through_the_service(
    hass: HomeAssistant, service: FakeService, frozen_now: FrozenDateTimeFactory
) -> None:
    service.series("opw", "14029", "level", 1.0, 1.1, 1.2, 1.3, 1.4, every=60)
    service.series("opw", "14029", "flow", 20.0)
    service.know(
        "/v2/sources/opw/stations/14029/series?sensor=level&span=week",
        {"readings": [[int(NOW.timestamp()) - 400_000, 0.4]]},
    )
    entry = shared_entry(
        hass,
        stored_station(
            "opw",
            "14029",
            "Graiguenamanagh",
            available_sensors=["0001", "discharge", "0001_daily_min", "0001_daily_max"],
            measurements={"0001": "level", "discharge": "flow"},
            flow_percentiles={"Q5": 60.0, "Q50": 20.0, "Q95": 5.0},
            suggested_thresholds={"watch": 1.5, "alert": 2.0, "serious": 2.5},
        ),
    )
    await set_up(hass, entry)
    assert entry.state is ConfigEntryState.LOADED

    level = hass.states.get("sensor.graiguenamanagh_water_level")
    assert level.state == "1.4"
    assert level.attributes["trend"] == "rising"
    assert (level.attributes["week_min"], level.attributes["week_max"]) == (0.4, 1.4)
    assert hass.states.get("sensor.graiguenamanagh_daily_min_water_level").state == "1.0"
    assert hass.states.get("sensor.graiguenamanagh_daily_max_water_level").state == "1.4"
    assert float(hass.states.get("sensor.graiguenamanagh_flow_percentile").state) == 50
    assert float(hass.states.get("number.graiguenamanagh_alert_level").state) == 2.0
    # The same device as before the service
    assert device(hass, "14029") is not None
    diagnostics = await async_get_config_entry_diagnostics(hass, entry)
    assert diagnostics["stations"]["14029"]["read_by"] == "service"

    # The service goes down: the last reading stays, and is said to be old
    service.statuses.update(dict.fromkeys(service.documents, HTTPStatus.SERVICE_UNAVAILABLE))
    frozen_now.tick(timedelta(hours=7))
    await coordinator(entry).async_refresh()
    await hass.async_block_till_done()
    level = hass.states.get("sensor.graiguenamanagh_water_level")
    assert level.state == "1.4"
    assert level.attributes["stale"] is True
    assert level.attributes["week_min"] == 0.4


async def test_a_station_never_read_is_tried_again(
    hass: HomeAssistant, service: FakeService
) -> None:
    entry = shared_entry(hass, stored_station("ea", "3400TH", "Kingston"))
    await set_up(hass, entry)
    assert entry.state is ConfigEntryState.SETUP_RETRY


async def test_a_sensor_switched_off_is_not_read(hass: HomeAssistant, service: FakeService) -> None:
    service.series("ea", "3400TH", "level", 1.5)
    service.series("ea", "3400TH", "flow", 60)
    data = stored_station(
        "ea",
        "3400TH",
        "Kingston",
        available_sensors=["0001", "discharge", "water_temperature"],
        measurements={
            "0001": "level",
            "discharge": "flow",
            "water_temperature": "waterTemperature",
        },
    )
    entry = shared_entry(hass, data)
    er.async_get(hass).async_get_or_create(
        "sensor",
        DOMAIN,
        f"{DOMAIN}_ea_3400TH_water_temperature",
        config_entry=entry,
        disabled_by=er.RegistryEntryDisabler.USER,
    )
    await set_up(hass, entry)
    assert {path.rpartition("=")[2] for path in service.asked()} == {"level", "flow"}


async def test_a_swedish_station_has_a_flow_and_no_level(
    hass: HomeAssistant, service: FakeService
) -> None:
    abisko = {"id": "2357", "name": "Abisko", "lat": 68.2, "lon": 19.99, "sensors": ["flow"]}
    service.stations("smhi", abisko)
    service.series("smhi", "2357", "flow", 13.1)
    result = await search(hass, "se", _near({"lat": 68.2, "lon": 19.99}))
    result = await pick(hass, result["flow_id"], "se:2357")
    await read_added(hass, result["result"])
    (added,) = stations_of(result["result"])
    assert added.data["measurements"] == {"discharge": "flow"}
    await hass.async_block_till_done(wait_background_tasks=True)
    assert hass.states.get("sensor.abisko_discharge").state == "13.1"
    assert hass.states.get("sensor.abisko_flood_stage") is None


async def test_conductivity_is_shown_in_our_unit(hass: HomeAssistant, service: FakeService) -> None:
    service.series("pegelonline", "1", "level", 1.5)
    service.series("pegelonline", "1", "conductivityInMillisiemens", 0.6)
    measured = {"0001": "level", "conductivity": "conductivityInMillisiemens"}
    data = stored_station(
        "pegelonline", "1", "Köln", available_sensors=[*measured], measurements=measured
    )
    entry = shared_entry(hass, data)
    await set_up(hass, entry)
    assert coordinator(entry).data["conductivity"] == 600


async def test_the_levels_of_the_service_are_the_first_thresholds(
    hass: HomeAssistant, service: FakeService
) -> None:
    service.series("czechia", "1", "level", 1.5)
    service.series("united_states", "2", "level", 1.5)
    entry = shared_entry(
        hass,
        stored_station(
            "cz", "1", "Praha", station_info={"levels": {"spa1": 2.0, "spa2": 3.0, "spa3": 4.0}}
        ),
        stored_station("us", "2", "Creek", station_info={"levels": {"watch": 3.0, "alert": 4.0}}),
    )
    await set_up(hass, entry)
    assert coordinator(entry, 1).default_thresholds() == (
        {"watch": 3.0, "alert": 4.0, "serious": None},
        "flood_stages",
    )
    # Czechia's flood degrees are shown as they are, and never become thresholds
    assert coordinator(entry).default_thresholds()[1] == "flood_degrees"


@pytest.mark.parametrize(
    ("source", "origin"), [("opw", "alarm_levels"), ("pegelonline", "gauge_marks")]
)
async def test_a_country_that_published_no_levels_before_gets_those_of_the_service(
    hass: HomeAssistant, service: FakeService, source: str, origin: str
) -> None:
    levels = {"watch": 2.0, "alert": 3.0, "serious": 4.0}
    service.series(source, "2730010", "level", 1.5)
    entry = shared_entry(
        hass, stored_station(source, "2730010", "Bridge", station_info={"levels": levels})
    )
    await set_up(hass, entry)
    assert coordinator(entry).default_thresholds() == (levels, origin)


@pytest.mark.parametrize("has_history", [True, False])
async def test_history_suggests_thresholds_where_no_levels_are_published(
    hass: HomeAssistant, service: FakeService, has_history: bool
) -> None:
    service.series("sepa", "1", "level", 1.0)
    if has_history:
        path = "/v2/sources/sepa/stations/1/days"
        days = [[day * 86400, 1 + (day % 50) / 25] for day in range(20000, 20800)]
        service.know(path, {"readings": days})
    entry = shared_entry(hass, stored_station("sepa", "1", "Kilphedir"))
    await set_up(hass, entry)
    thresholds, origin = coordinator(entry).default_thresholds()
    assert origin == ("history" if has_history else "fallback")
    assert (thresholds["watch"] is not None) is has_history
    # What was worked out is stored, so it is asked for once
    assert ("suggested_thresholds" in station(entry).data) is has_history


# --- Stations from before the service -----------------------------------------------------


def _before(ref: str, name: str, **more: Any) -> dict[str, Any]:
    """An Irish station as versions before the service stored it."""
    return {
        "source": "opw",
        "station": ref,
        "station_name": name,
        "latitude": 52.54,
        "longitude": -6.95,
        "available_sensors": ["0001", "0001_daily_min"],
        "suggested_thresholds": {},
        "station_info": {"details": {}, "levels": {}},
        "flow_percentiles": {},
        **more,
    }


async def test_a_station_from_before_is_looked_up_in_the_service_once(
    hass: HomeAssistant, service: FakeService
) -> None:
    service.stations("opw", GRAIGUE)
    service.series("opw", "14029", "level", 1.5)
    entry = shared_entry(hass, _before("14029", "Graigue"))
    await set_up(hass, entry)
    known = station(entry)
    assert known.data["service_station"] == "14029"
    # It gained a sensor, and lost none
    assert known.data["available_sensors"] == ["0001", "0001_daily_min", "0002"]
    assert hass.states.get("sensor.graigue_water_level").state == "1.5"

    # Its details are kept, so the next start asks only for its readings
    service.statuses["/v2/sources/opw/stations"] = HTTPStatus.SERVICE_UNAVAILABLE
    hass.data[DATA_CLIENT]._stations.clear()
    await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done(wait_background_tasks=True)
    assert hass.states.get("sensor.graigue_water_level").state == "1.5"


async def test_a_station_from_before_gets_the_details_it_lacks(
    hass: HomeAssistant, service: FakeService
) -> None:
    service.stations("opw", GRAIGUE)
    service.series("opw", "14029", "level", 1.5)
    given = {"catchment": "BARROW", "catchment_area_km2": 2762.0, "status": "Active"}
    service.know("/v2/sources/opw/stations/14029/details", {"details": given})
    before = {"details": {"catchment": "Barrow"}, "levels": {"p01": 1.4}}
    entry = shared_entry(hass, _before("14029", "Graigue", station_info=before))
    await set_up(hass, entry)
    # What it had stays as it was
    assert station(entry).data["station_info"] == {
        "details": {**given, "catchment": "Barrow"},
        "levels": {"p01": 1.4},
    }


@pytest.mark.parametrize(
    ("details", "shown"),
    [
        (
            {"town": "Kingston", "river": "Thames", "odd": {"x": 1}, "is": True},
            {"town": "Kingston"},
        ),
        ("none", {}),
    ],
)
async def test_a_station_is_added_with_its_details(
    hass: HomeAssistant, service: FakeService, details: Any, shown: dict[str, Any]
) -> None:
    service.stations("ea", KINGSTON)
    service.series("ea", "3400TH", "level", 1.5)
    service.know("/v2/sources/ea/stations/3400TH/details", {"details": details})
    flow_id = await start(hass, "ea")
    await configure(hass, flow_id, NEAR_KINGSTON)
    result = await configure(hass, flow_id, {"stations": ["ea:3400TH"]})
    await read_added(hass, result["result"])
    (added,) = stations_of(result["result"])
    # The river as the list names it, and nothing in a form of its own
    assert added.data["station_info"]["details"] == {**shown, "river": "River Thames"}


def _notice(hass: HomeAssistant, entry: MockConfigEntry, subentry_id: str) -> ir.IssueEntry | None:
    """The notice that the service doesn't have a station."""
    issue_id = f"station_not_in_service_{entry.entry_id}_{subentry_id}"
    return ir.async_get(hass).async_get_issue(DOMAIN, issue_id)


async def test_a_station_the_service_does_not_have_gets_a_notice(
    hass: HomeAssistant, service: FakeService
) -> None:
    service.stations("opw", GRAIGUE)
    service.series("opw", "14029", "level", 1.5)
    entry = shared_entry(hass, _before("14029", "Graigue"), _before("14019", "Levitstown"))
    await set_up(hass, entry)
    known, missing = station_ids(entry)

    # The others are read, and no request is made for the missing one
    assert entry.state is ConfigEntryState.LOADED
    assert hass.states.get("sensor.graigue_water_level").state == "1.5"
    assert hass.states.get("sensor.levitstown_water_level") is None
    assert not any("14019" in path for path in service.asked())
    assert _notice(hass, entry, known) is None
    notice = _notice(hass, entry, missing)
    assert notice is not None
    assert notice.translation_key == "station_not_in_service"
    assert notice.translation_placeholders == {"station": "Levitstown"}

    # Removing the station takes the notice away
    async_forget_station(hass, entry, missing)
    await hass.async_block_till_done(wait_background_tasks=True)
    assert entry.state is ConfigEntryState.LOADED
    assert _notice(hass, entry, missing) is None


async def test_a_missing_station_is_read_once_the_service_has_it(
    hass: HomeAssistant, service: FakeService
) -> None:
    service.stations("opw")
    entry = shared_entry(hass, _before("14029", "Graigue"))
    await set_up(hass, entry)
    (graigue,) = station_ids(entry)
    assert entry.state is ConfigEntryState.LOADED
    assert _notice(hass, entry, graigue) is not None

    service.stations("opw", GRAIGUE)
    service.series("opw", "14029", "level", 1.5)
    hass.data[DATA_CLIENT]._stations.clear()
    await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done(wait_background_tasks=True)
    assert _notice(hass, entry, graigue) is None
    assert hass.states.get("sensor.graigue_water_level").state == "1.5"


async def test_a_station_from_before_waits_while_the_service_is_down(hass: HomeAssistant) -> None:
    entry = shared_entry(hass, _before("14029", "Graigue"))
    await set_up(hass, entry)
    assert entry.state is ConfigEntryState.SETUP_RETRY
    assert entry.error_reason_translation_key == "not_looked_up"
    # Not knowing is not the same as the service not having it
    assert _notice(hass, entry, station(entry).station_id) is None


async def test_a_station_that_could_not_be_looked_up_is_tried_again_soon(
    hass: HomeAssistant, service: FakeService, frozen_now: FrozenDateTimeFactory
) -> None:
    service.series("ea", "3400TH", "level", 1.5)
    entry = shared_entry(
        hass, stored_station("ea", "3400TH", "Kingston"), _before("14029", "Graigue")
    )
    await set_up(hass, entry)
    assert entry.state is ConfigEntryState.LOADED
    assert hass.states.get("sensor.graigue_water_level") is None

    service.stations("opw", GRAIGUE)
    service.series("opw", "14029", "level", 1.2)
    frozen_now.tick(LOOK_UP_AGAIN)
    async_fire_time_changed(hass)
    await hass.async_block_till_done(wait_background_tasks=True)
    assert hass.states.get("sensor.graigue_water_level").state == "1.2"


async def test_a_silent_station_from_before_is_still_known(
    hass: HomeAssistant, service: FakeService
) -> None:
    service.stations("opw", GRAIGUE)
    service.series("opw", "14029", "level")
    entry = shared_entry(hass, _before("14029", "Graigue"))
    await set_up(hass, entry)
    assert station(entry).data["measurements"] == {"0001": "level", "0002": "waterTemperature"}


async def test_finnish_and_welsh_stations_from_before(
    hass: HomeAssistant, service: FakeService
) -> None:
    finnish = {"id": "FI1", "name": "Oulu", "lat": 65, "lon": 25, "sensors": ["level", "flow"]}
    service.stations("finland", {**finnish, "level": 1, "flow": 2})
    service.series("finland", "FI1", "level", 1.5)
    service.series("finland", "FI1", "flow", 60)
    chepstow = {"id": "4059", "name": "Chepstow", "lat": 52, "lon": -3, "sensors": ["level"]}
    service.stations("nrw", chepstow)
    service.series("nrw", "4059", "level", 0.5)
    place = _before("2", "Oulu", source="fi", available_sensors=["discharge"])
    welsh = _before("4059", "Chepstow", source="nrw", available_sensors=["0001"])
    entry = shared_entry(hass, place, welsh)
    await set_up(hass, entry)
    first, second = stations_of(entry)
    # The place that measures the flow has only the flow, as it always had
    assert first.data["available_sensors"] == ["discharge"]
    assert first.data["service_station"] == "FI1"
    assert second.data["service_station"] == "4059"
    assert hass.states.get("sensor.chepstow_water_level").state == "0.5"


async def test_a_norwegian_station_from_before_needs_no_key(
    hass: HomeAssistant, service: FakeService
) -> None:
    gryta = {"id": "6.10.0", "name": "Gryta", "lat": 59.99, "lon": 10.8, "sensors": ["level"]}
    service.stations("norway", {**gryta, "alsoMeasured": ["airTemperature"]})
    service.series("norway", "6.10.0", "level", 0.5)
    service.series("norway", "6.10.0", "airTemperature", -3)
    before = _before("6.10.0", "Gryta", source="no", available_sensors=["0001"])
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Norway",
        unique_id="country_no",
        data={"entry_kind": "country", "source": "no", "api_key": "secret"},
        subentries_data=[
            ConfigSubentryData(
                data=before, subentry_type="station", title="Gryta", unique_id="no_6.10.0"
            )
        ],
    )
    entry.add_to_hass(hass)
    await set_up(hass, entry)
    assert set(entry.data) == {"entry_kind", "held_stations", "kept_stations"}
    assert station(entry).data["service_station"] == "6.10.0"
    # It gains what the service reads besides, under the same device
    assert station(entry).data["available_sensors"] == ["0001", "air_temperature"]
    assert hass.states.get("sensor.gryta_water_level").state == "0.5"
    assert device(hass, "no_6.10.0") is not None


# --- Options ------------------------------------------------------------------------------


async def _save_options(hass: HomeAssistant, entry: MockConfigEntry, **more: Any) -> Any:
    result = await open_settings(hass, entry)
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {"scan_interval": 30, "stale_hours": 6, **more}
    )
    await hass.async_block_till_done()
    return result


async def test_looking_again_finds_new_sensors(hass: HomeAssistant, service: FakeService) -> None:
    service.stations("ea", KINGSTON)
    for sensor in ("level", "flow"):
        service.series("ea", "3400TH", sensor, 1.5)
    entry = shared_entry(
        hass, stored_station("ea", "3400TH", "Kingston", kept_options={"stale_hours": 9})
    )
    await set_up(hass, entry)
    assert coordinator(entry).stale_after == timedelta(hours=9)

    result = await _save_options(hass, entry, redetect_sensors=True)
    assert result["type"] is FlowResultType.CREATE_ENTRY
    data = station(entry).data
    assert data["available_sensors"][:2] == ["0001", "discharge"]
    assert "suspended_sediment" in data["available_sensors"]
    # What is saved is for every station, also one that had kept its country's options
    assert "kept_options" not in data
    assert coordinator(entry).stale_after == timedelta(hours=6)
    assert hass.states.get("sensor.kingston_discharge").state == "1.5"


async def test_looking_again_while_the_service_is_down(
    hass: HomeAssistant, service: FakeService
) -> None:
    service.series("ea", "3400TH", "level", 1.5)
    entry = shared_entry(hass, WARSAW, stored_station("ea", "3400TH", "Kingston"))
    await set_up(hass, entry)
    result = await _save_options(hass, entry, redetect_sensors=True)
    assert result["errors"] == {"base": "country_unreachable"}
    assert entry.options == {}


# --- What is worked out -------------------------------------------------------------------


def test_the_names_of_measurements() -> None:
    assert sensor_key("us", "temperature") == "water_temperature"
    assert sensor_key("us", "airTemperature") == "air_temperature"
    assert sensor_key("opw", "backupLevel") == "0011"
    assert sensor_key("ea", "suspendedSediment") == "suspended_sediment"
    assert sensor_key("ea", "somethingNewer") is None


def test_every_measurement_of_the_service_has_a_sensor() -> None:
    """All the station data the service gives is shown."""
    assert not SERVICE_SENSORS.keys() - SENSOR_DESCRIPTIONS.keys()


def test_a_day_without_levels() -> None:
    assert day_so_far([], NOW.tzinfo) == {}


async def test_the_notice_can_remove_the_station(hass: HomeAssistant, service: FakeService) -> None:
    assert await async_setup_component(hass, REPAIRS_DOMAIN, {})
    service.stations("opw", GRAIGUE)
    service.series("opw", "14029", "level", 1.5)
    entry = shared_entry(hass, _before("14029", "Graigue"), _before("14019", "Levitstown"))
    await set_up(hass, entry)
    known, missing = station_ids(entry)
    notice = _notice(hass, entry, missing)
    assert notice is not None
    assert notice.is_fixable

    # The repair asks first, naming the station
    repairs = hass.data[REPAIRS_DOMAIN]["flow_manager"]
    asked = await repairs.async_init(DOMAIN, data={"issue_id": notice.issue_id})
    assert asked["type"] is FlowResultType.FORM
    assert asked["step_id"] == "confirm"
    assert asked["description_placeholders"] == {"station": "Levitstown"}
    assert missing in station_ids(entry)

    done = await repairs.async_configure(asked["flow_id"], {})
    await hass.async_block_till_done(wait_background_tasks=True)
    assert done["type"] is FlowResultType.CREATE_ENTRY
    assert station_ids(entry) == [known]
    assert _notice(hass, entry, missing) is None
    assert hass.states.get("sensor.graigue_water_level").state == "1.5"


async def test_the_notice_of_a_station_already_removed_only_closes(
    hass: HomeAssistant, service: FakeService
) -> None:
    assert await async_setup_component(hass, REPAIRS_DOMAIN, {})
    service.stations("opw", GRAIGUE)
    service.series("opw", "14029", "level", 1.5)
    entry = shared_entry(hass, _before("14029", "Graigue"), _before("14019", "Levitstown"))
    await set_up(hass, entry)
    known, missing = station_ids(entry)
    notice = _notice(hass, entry, missing)
    assert notice is not None
    repairs = hass.data[REPAIRS_DOMAIN]["flow_manager"]
    asked = await repairs.async_init(DOMAIN, data={"issue_id": notice.issue_id})

    # Removed in another window while the repair was open
    async_forget_station(hass, entry, missing)
    await hass.async_block_till_done(wait_background_tasks=True)

    done = await repairs.async_configure(asked["flow_id"], {})
    assert done["type"] is FlowResultType.CREATE_ENTRY
    assert station_ids(entry) == [known]


@pytest.mark.parametrize(
    ("measured", "model"),
    [
        (["rainfall", "gaugeBattery"], "Rain gauge"),
        (["groundwaterLevel", "waterTemperature"], "Groundwater station"),
        (["springFlow"], "Groundwater station"),
        (["airTemperature", "rainfall", "windSpeed"], "Weather station"),
        (["rainfall", "conductivity"], "River gauge station"),
        (["level", "rainfall"], "River gauge station"),
        (["gaugeBattery"], "River gauge station"),
    ],
)
def test_a_device_says_what_kind_of_station_it_is(measured: list[str], model: str) -> None:
    assert device_model(measured) == model
