"""How many stations a home may have, and what a home with more is told."""

from __future__ import annotations

from datetime import timedelta

from freezegun.api import FrozenDateTimeFactory
from homeassistant.core import HomeAssistant
from homeassistant.helpers import issue_registry as ir
import pytest
from pytest_homeassistant_custom_component.common import (
    MockConfigEntry,
    async_fire_time_changed,
)

from custom_components.water_levels.add_station import StationRefused, async_read_stations
from custom_components.water_levels.const import DOMAIN
from custom_components.water_levels.country import COUNTRY_PROVIDERS
from custom_components.water_levels.service_api import Series, async_get_service
from custom_components.water_levels.stations import (
    Station,
    async_add_stations,
    async_forget_station,
    stations_of,
)

from .fake_service import FakeService
from .service_stations import set_up, shared_entry, stored_station

WARSAW = stored_station("imgw", "152210170", "Warszawa")


def _home(
    hass: HomeAssistant, service: FakeService, count: int, kept: int | None = 0
) -> MockConfigEntry:
    """A home with so many English stations. `kept` is None before this was ever noted."""
    for at in range(count):
        service.series("ea", f"S{at}", "level", 1.0 + at)
    stations = [stored_station("ea", f"S{at}", f"Gauge {at}") for at in range(count)]
    entry = shared_entry(hass, *stations)
    if kept is not None:
        hass.config_entries.async_update_entry(entry, data={**entry.data, "kept_stations": kept})
    return entry


def _notice(hass: HomeAssistant, entry: MockConfigEntry) -> ir.IssueEntry | None:
    return ir.async_get(hass).async_get_issue(DOMAIN, f"too_many_stations_{entry.entry_id}")


async def test_a_home_with_more_than_it_may_have_is_told_which(
    hass: HomeAssistant, service: FakeService
) -> None:
    service.max_stations = 2
    entry = _home(hass, service, 4)
    await set_up(hass, entry)
    # All are read at first, so that a new station has a level at once
    assert hass.states.get("sensor.gauge_3_water_level").state == "4.0"
    notice = _notice(hass, entry)
    assert notice is not None
    assert notice.translation_key == "too_many_stations"
    assert notice.translation_placeholders == {"limit": "2", "stations": "Gauge 2; Gauge 3"}

    # It goes once enough stations are removed
    for station in stations_of(entry)[:2]:
        async_forget_station(hass, entry, station.station_id)
    await hass.async_block_till_done(wait_background_tasks=True)
    assert _notice(hass, entry) is None


async def test_a_home_from_before_the_limit_keeps_its_stations(
    hass: HomeAssistant, service: FakeService, frozen_now: FrozenDateTimeFactory
) -> None:
    service.max_stations = 2
    service.changing_hours_left = 0
    entry = _home(hass, service, 4, kept=None)
    await set_up(hass, entry)
    assert entry.data["kept_stations"] == 4
    assert service.questions[0]["keeps"] == 4
    assert hass.states.get("sensor.gauge_3_water_level").state == "4.0"
    assert _notice(hass, entry) is None

    # It is noted once: a station more is not one from before
    async_forget_station(hass, entry, stations_of(entry)[0].station_id)
    await hass.async_block_till_done(wait_background_tasks=True)
    assert entry.data["kept_stations"] == 4


async def _add_as_setup_does(
    hass: HomeAssistant, service: FakeService, entry: MockConfigEntry, at: int
) -> None:
    """Read a station, then save it, which reloads the entry."""
    service.series("ea", f"S{at}", "level", 1.0 + at)
    await async_get_service(hass).newest([Series("ea", f"S{at}", "level")])
    data = stored_station("ea", f"S{at}", f"Gauge {at}")
    async_add_stations(hass, entry, [Station(f"Gauge {at}", f"ea_S{at}", data)])
    await hass.async_block_till_done(wait_background_tasks=True)


async def _remove(hass: HomeAssistant, entry: MockConfigEntry, count: int) -> None:
    """Remove the oldest stations one by one, with a reload after each."""
    for station in stations_of(entry)[:count]:
        async_forget_station(hass, entry, station.station_id)
        await hass.async_block_till_done(wait_background_tasks=True)


def _stations_asked(service: FakeService) -> list[set[str]]:
    return [{station["id"] for station in question["stations"]} for question in service.questions]


async def test_changing_stations_reads_only_the_new_ones(
    hass: HomeAssistant, service: FakeService, frozen_now: FrozenDateTimeFactory
) -> None:
    entry = _home(hass, service, 4)
    await set_up(hass, entry)
    service.questions.clear()

    await _remove(hass, entry, 2)
    assert service.questions == []
    for at in range(4, 6):
        await _add_as_setup_does(hass, service, entry, at)
        assert hass.states.get(f"sensor.gauge_{at}_water_level").state == f"{1.0 + at}"
        assert all(asked == {f"S{at}"} for asked in _stations_asked(service))
        service.questions.clear()

    # Once they are due, all are read again in one request
    frozen_now.tick(timedelta(minutes=15))
    async_fire_time_changed(hass)
    await hass.async_block_till_done(wait_background_tasks=True)
    assert _stations_asked(service) == [{"S2", "S3", "S4", "S5"}]


async def test_every_station_can_be_replaced_whatever_the_order(
    hass: HomeAssistant, service: FakeService
) -> None:
    entry = _home(hass, service, 10)
    await set_up(hass, entry)
    # Five new ones before any goes, then the old ones, then five more
    for at in range(10, 15):
        await _add_as_setup_does(hass, service, entry, at)
    for shown in range(15):
        state = hass.states.get(f"sensor.gauge_{shown}_water_level")
        assert state.state == f"{1.0 + shown}"
    await _remove(hass, entry, 10)
    for at in range(15, 20):
        await _add_as_setup_does(hass, service, entry, at)
    for shown in range(10, 20):
        state = hass.states.get(f"sensor.gauge_{shown}_water_level")
        assert state.state == f"{1.0 + shown}"
    assert _notice(hass, entry) is None
    assert service.changing_hours_left == 1


async def test_more_changes_than_the_service_allows_are_refused_with_the_reason(
    hass: HomeAssistant, service: FakeService
) -> None:
    service.changing_hours_left = 0
    await set_up(hass, _home(hass, service, 10))
    service.stations(
        "ea", {"id": "S10", "name": "Gauge 10", "lat": 1, "lon": 1, "sensors": ["level"]}
    )
    service.series("ea", "S10", "level", 11.0)
    provider = COUNTRY_PROVIDERS["ea"](hass)
    found = next(item for item in await provider.async_search(1, 1, 1) if item.ref == "S10")
    with pytest.raises(StationRefused) as refused:
        await async_read_stations(hass, {"ea": provider}, [found])
    assert refused.value.reason == "too_many_changes"


async def test_stations_read_from_their_publisher_do_not_count(
    hass: HomeAssistant, service: FakeService, every_country: None
) -> None:
    entry = shared_entry(hass, WARSAW, stored_station("ea", "S0", "Gauge"))
    service.series("ea", "S0", "level", 1.0)
    await set_up(hass, entry)
    assert entry.data["kept_stations"] == 1


async def test_a_limit_that_is_not_known_changes_nothing(
    hass: HomeAssistant, service: FakeService
) -> None:
    service.max_stations = 2
    entry = _home(hass, service, 4)
    service.says_its_limits = False
    await set_up(hass, entry)
    assert hass.states.get("sensor.gauge_3_water_level").state == "4.0"
    assert _notice(hass, entry) is None
