"""How many stations a home may have, and what a home with more is told."""

from __future__ import annotations

from freezegun.api import FrozenDateTimeFactory
from homeassistant.core import HomeAssistant
from homeassistant.helpers import issue_registry as ir
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.water_levels.const import DOMAIN
from custom_components.water_levels.stations import async_forget_station, stations_of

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
    assert notice.translation_placeholders == {"limit": "2", "stations": "Gauge 2, Gauge 3"}

    # It goes once enough stations are removed
    for station in stations_of(entry)[:2]:
        async_forget_station(hass, entry, station.station_id)
    await hass.async_block_till_done(wait_background_tasks=True)
    assert _notice(hass, entry) is None


async def test_a_home_from_before_the_limit_keeps_its_stations(
    hass: HomeAssistant, service: FakeService, frozen_now: FrozenDateTimeFactory
) -> None:
    service.max_stations = 2
    service.larger_left = 0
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
