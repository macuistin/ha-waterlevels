"""The stations of one country in the entry: each a device, added and removed."""

from __future__ import annotations

from datetime import timedelta

from freezegun.api import FrozenDateTimeFactory
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr, entity_registry as er, issue_registry as ir
from homeassistant.helpers.update_coordinator import UpdateFailed
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.water_levels import async_remove_config_entry_device
from custom_components.water_levels.const import (
    CONF_SCAN_INTERVAL,
    DOMAIN,
)
from custom_components.water_levels.country import (
    CountryRuntime,
    async_remove_station,
    country_device_key,
    device_key,
    is_shared_entry,
    station_coordinators,
)
from custom_components.water_levels.diagnostics import async_get_config_entry_diagnostics
from custom_components.water_levels.stations import (
    Station,
    async_add_stations,
    async_forget_station,
    held,
    stations_of,
)

from .common import device_owner
from .fake_country import (
    LEVELS,
    STATIONS,
    FakeCoordinator,
    FakeProvider,
    country_entry,
    saved,
)

pytestmark = pytest.mark.usefixtures("fake_country")


def _device(hass, entry, identifiers):
    """Find a device by identifier, on every supported Home Assistant version."""
    devices = dr.async_entries_for_config_entry(dr.async_get(hass), entry.entry_id)
    return next((d for d in devices if identifiers <= d.identifiers), None)


async def _setup(hass: HomeAssistant, *stations: str):
    entry = country_entry(hass, *stations)
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry


async def test_a_country_entry_sets_up_every_station(hass: HomeAssistant) -> None:
    entry = await _setup(hass, "A1", "B2")

    assert entry.state is ConfigEntryState.LOADED
    assert is_shared_entry(entry)
    runtime = entry.runtime_data
    assert isinstance(runtime, CountryRuntime)
    assert {c.device_key for c in runtime.coordinators.values()} == {"fake_A1", "fake_B2"}
    assert hass.states.get("sensor.upper_weir_water_level").state == "1.25"
    assert hass.states.get("sensor.lower_bridge_water_level").state == "0.5"


async def test_stations_share_one_provider(hass: HomeAssistant) -> None:
    entry = await _setup(hass, "A1", "B2")
    runtime = entry.runtime_data
    coordinators = list(runtime.coordinators.values())
    assert all(c.provider is runtime.providers["fake"] for c in coordinators)
    assert isinstance(runtime.providers["fake"], FakeProvider)
    # One first refresh per station, all through the one provider
    assert runtime.providers["fake"].fetches == 2


async def test_each_station_is_a_device_of_its_own(hass: HomeAssistant) -> None:
    entry = await _setup(hass, "A1", "B2")

    assert _device(hass, entry, {(DOMAIN, country_device_key("fake"))}) is None
    station = _device(hass, entry, {(DOMAIN, "fake_A1")})
    assert station is not None
    assert station.name == "Upper Weir"
    assert station.manufacturer == "Fakeland Water Agency"
    assert station.via_device_id is None
    # The device is the entry's own, with no row of a subentry above it
    assert not entry.subentries
    assert device_owner(station) == {entry.entry_id: {None}}


async def test_the_country_device_of_an_earlier_version_is_removed(hass: HomeAssistant) -> None:
    entry = await _setup(hass, "A1")
    registry = dr.async_get(hass)
    country = registry.async_get_or_create(
        config_entry_id=entry.entry_id,
        identifiers={(DOMAIN, country_device_key("fake"))},
        entry_type=dr.DeviceEntryType.SERVICE,
        name="Fakeland",
    )
    station = _device(hass, entry, {(DOMAIN, "fake_A1")})
    registry.async_update_device(
        station.id, via_device_id=country.id, entry_type=dr.DeviceEntryType.SERVICE
    )

    await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()

    assert _device(hass, entry, {(DOMAIN, country_device_key("fake"))}) is None
    station = _device(hass, entry, {(DOMAIN, "fake_A1")})
    assert station.via_device_id is None
    assert station.entry_type is None
    assert hass.states.get("sensor.upper_weir_water_level").state == "1.25"


async def test_entity_unique_ids_use_the_source_prefix(hass: HomeAssistant) -> None:
    await _setup(hass, "A1")
    entities = er.async_get(hass)
    assert entities.async_get_entity_id("sensor", DOMAIN, "water_levels_fake_A1_0001")
    assert entities.async_get_entity_id("binary_sensor", DOMAIN, "water_levels_fake_A1_flood_alert")


async def test_entities_belong_to_the_entry_itself(hass: HomeAssistant) -> None:
    entry = await _setup(hass, "A1", "B2")
    entity = er.async_get(hass).async_get("sensor.upper_weir_water_level")
    assert entity is not None
    assert entity.config_entry_id == entry.entry_id
    assert entity.config_subentry_id is None


async def test_a_country_with_no_stations_sets_up(hass: HomeAssistant) -> None:
    entry = await _setup(hass)
    assert entry.state is ConfigEntryState.LOADED
    assert station_coordinators(entry) == []


async def test_a_station_that_cannot_be_read_does_not_stop_the_others(
    hass: HomeAssistant,
) -> None:
    LEVELS["B2"] = None
    entry = await _setup(hass, "A1", "B2")

    assert entry.state is ConfigEntryState.LOADED
    assert hass.states.get("sensor.upper_weir_water_level").state == "1.25"
    assert hass.states.get("sensor.lower_bridge_water_level").state == "unavailable"

    # It comes back on a later update
    LEVELS["B2"] = 0.75
    coordinator = next(c for _, c in station_coordinators(entry) if c.station == "B2")
    await coordinator.async_refresh()
    await hass.async_block_till_done()
    assert hass.states.get("sensor.lower_bridge_water_level").state == "0.75"


async def test_setup_retries_when_no_station_can_be_read(hass: HomeAssistant) -> None:
    LEVELS["A1"] = LEVELS["B2"] = None
    entry = await _setup(hass, "A1", "B2")
    assert entry.state is ConfigEntryState.SETUP_RETRY


async def test_a_station_keeps_its_last_reading_through_an_outage(
    hass: HomeAssistant, frozen_now: FrozenDateTimeFactory
) -> None:
    entry = await _setup(hass, "A1")
    LEVELS["A1"] = None
    frozen_now.tick(timedelta(hours=5))
    coordinator = station_coordinators(entry)[0][1]
    await coordinator.async_refresh()
    await hass.async_block_till_done()

    state = hass.states.get("sensor.upper_weir_water_level")
    assert state.state == "1.25"
    assert state.attributes["stale"] is True


async def test_an_unknown_country_retries(hass: HomeAssistant) -> None:
    from custom_components.water_levels.country import COUNTRY_PROVIDERS

    entry = country_entry(hass, "A1")
    del COUNTRY_PROVIDERS["fake"]
    await hass.config_entries.async_setup(entry.entry_id)
    assert entry.state is ConfigEntryState.SETUP_RETRY


async def test_adding_a_station_adds_its_device_and_entities(hass: HomeAssistant) -> None:
    entry = await _setup(hass, "A1")
    assert hass.states.get("sensor.lower_bridge_water_level") is None

    async_add_stations(hass, entry, [saved("B2")])
    await hass.async_block_till_done()

    assert entry.state is ConfigEntryState.LOADED
    assert hass.states.get("sensor.lower_bridge_water_level").state == "0.5"
    assert _device(hass, entry, {(DOMAIN, "fake_B2")}) is not None


async def test_removing_a_station_removes_its_device_and_entities(hass: HomeAssistant) -> None:
    entry = await _setup(hass, "A1", "B2")
    lower = _device(hass, entry, {(DOMAIN, "fake_B2")})

    # Delete on the device's page asks the integration, then takes the device away
    assert await async_remove_config_entry_device(hass, entry, lower)
    dr.async_get(hass).async_remove_device(lower.id)
    await hass.async_block_till_done()

    assert [each.unique_id for each in stations_of(entry)] == ["fake_A1"]
    assert hass.states.get("sensor.lower_bridge_water_level") is None
    assert _device(hass, entry, {(DOMAIN, "fake_B2")}) is None
    # The other station stays
    assert hass.states.get("sensor.upper_weir_water_level").state == "1.25"


async def test_removing_the_last_station_leaves_no_device(hass: HomeAssistant) -> None:
    entry = await _setup(hass, "A1")
    (station,) = stations_of(entry)
    async_remove_station(hass, entry, station)
    await hass.async_block_till_done()

    assert stations_of(entry) == []

    assert entry.state is ConfigEntryState.LOADED
    assert not dr.async_entries_for_config_entry(dr.async_get(hass), entry.entry_id)


async def test_the_options_apply_to_every_station(hass: HomeAssistant) -> None:
    entry = country_entry(hass, "A1", "B2")
    hass.config_entries.async_update_entry(entry, options={CONF_SCAN_INTERVAL: 45})
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert all(c.update_interval == timedelta(minutes=45) for _, c in station_coordinators(entry))


async def test_each_station_has_its_own_repair_issue(
    hass: HomeAssistant, frozen_now: FrozenDateTimeFactory
) -> None:
    entry = await _setup(hass, "A1", "B2")
    issues = ir.async_get(hass)
    assert not [i for (d, _), i in issues.issues.items() if d == DOMAIN]

    # Both stations fall silent for 40 days, then one reports again
    LEVELS["A1"] = LEVELS["B2"] = None
    frozen_now.tick(timedelta(days=40))
    for _, coordinator in station_coordinators(entry):
        await coordinator.async_refresh()
    await hass.async_block_till_done()
    assert len([1 for (d, _) in issues.issues if d == DOMAIN]) == 2

    # Unloading removes both
    await hass.config_entries.async_unload(entry.entry_id)
    assert not [1 for (d, _) in issues.issues if d == DOMAIN]


async def test_diagnostics_hold_each_station(hass: HomeAssistant) -> None:
    entry = await _setup(hass, "A1", "B2")
    diagnostics = await async_get_config_entry_diagnostics(hass, entry)

    assert set(diagnostics["entry"]["data"]) == {"entry_kind", "held_stations", "kept_stations"}
    assert set(diagnostics["stations"]) == {"fake_A1", "fake_B2"}
    assert diagnostics["stations"]["fake_A1"]["data"]["0001"] == 1.25


async def test_unloading_a_country_unloads_its_entities(hass: HomeAssistant) -> None:
    entry = await _setup(hass, "A1")
    assert await hass.config_entries.async_unload(entry.entry_id)
    assert entry.state is ConfigEntryState.NOT_LOADED
    assert hass.states.get("sensor.upper_weir_water_level").state == "unavailable"


async def test_the_no_reading_error_names_the_station(hass: HomeAssistant) -> None:
    entry = await _setup(hass, "A1")
    coordinator = station_coordinators(entry)[0][1]
    assert isinstance(coordinator, FakeCoordinator)
    err = coordinator.no_reading()
    assert isinstance(err, UpdateFailed)
    assert err.translation_placeholders["station"] == "A1"


async def test_the_base_provider_leaves_search_to_each_country(hass: HomeAssistant) -> None:
    from custom_components.water_levels.country import CountryProvider

    provider = CountryProvider(hass)
    with pytest.raises(NotImplementedError):
        await provider.async_search(0, 0, 1)
    with pytest.raises(NotImplementedError):
        await provider.async_station_data(STATIONS["A1"])


async def test_a_country_entry_nobody_can_read_retries(hass: HomeAssistant) -> None:
    # An entry of an earlier version whose country is unknown here is not moved, and waits
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Elsewhere",
        unique_id="country_nowhere",
        data={"entry_kind": "country", "source": "nowhere"},
    )
    entry.add_to_hass(hass)
    await hass.config_entries.async_setup(entry.entry_id)
    assert entry.state is ConfigEntryState.SETUP_RETRY


async def test_deleting_a_device_leaves_a_station_of_an_unknown_country(
    hass: HomeAssistant,
) -> None:
    entry = await _setup(hass, "A1")
    elsewhere = Station("Elsewhere", "nowhere_1", {"source": "nowhere", "station": "1"})
    hass.config_entries.async_update_entry(
        entry, data={**entry.data, "held_stations": held([*stations_of(entry), elsewhere])}
    )
    upper = _device(hass, entry, {(DOMAIN, "fake_A1")})

    assert await async_remove_config_entry_device(hass, entry, upper)

    assert [each.unique_id for each in stations_of(entry)] == ["nowhere_1"]


async def test_a_station_removed_while_the_entry_sets_up_stays_removed(
    hass: HomeAssistant, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Several removed one after another: each reloads the entry, and the next comes meanwhile."""
    entry = country_entry(hass, *STATIONS)
    first, *rest = stations_of(entry)
    forward = hass.config_entries.async_forward_entry_setups

    async def _remove_during_setup(*args) -> None:
        monkeypatch.undo()
        async_forget_station(hass, entry, first.station_id)
        await forward(*args)

    monkeypatch.setattr(hass.config_entries, "async_forward_entry_setups", _remove_during_setup)
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    assert _device(hass, entry, {(DOMAIN, device_key(first))}) is None
    assert [station.station_id for station in stations_of(entry)] == [s.station_id for s in rest]
    assert len(station_coordinators(entry)) == len(rest)
    assert entry.state is ConfigEntryState.LOADED
