"""Tests for moving the stations of older versions into the one shared entry."""

from __future__ import annotations

from unittest.mock import patch

from homeassistant.config_entries import ConfigEntryState, ConfigSubentryData
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr, entity_registry as er, issue_registry as ir
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.water_levels.const import DOMAIN
from custom_components.water_levels.migration import async_migrate_entries
from custom_components.water_levels.search import async_configured_ids
from custom_components.water_levels.stations import stations_of

from .common import coordinator as station_coordinator, device as station_device, device_owner
from .fake_service import FakeService


def _old_entry(hass: HomeAssistant, station: str, name: str, **options: object) -> MockConfigEntry:
    """A station as it was stored before country entries, with its device and one entity."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        unique_id=f"{DOMAIN}_{station}",
        title=name,
        data={
            "station": station,
            "station_name": name,
            "available_sensors": ["0001"],
            "latitude": 52.54,
            "longitude": -6.95,
            "suggested_thresholds": {},
            "station_info": {"details": {}, "levels": {}},
            "flow_percentiles": {},
        },
        options=options,
    )
    entry.add_to_hass(hass)
    device = dr.async_get(hass).async_get_or_create(
        config_entry_id=entry.entry_id, identifiers={(DOMAIN, station)}, name=name
    )
    er.async_get(hass).async_get_or_create(
        "sensor",
        DOMAIN,
        f"{DOMAIN}_{station}_0001",
        config_entry=entry,
        device_id=device.id,
        suggested_object_id=f"my_{station}_level",
    )
    return entry


async def test_station_entries_move_into_the_shared_entry(  # noqa: PLR0915
    hass: HomeAssistant, service: FakeService
) -> None:
    place = {"lat": 52.54, "lon": -6.95, "sensors": ["level"]}
    names = {"14029": "Graiguenamanagh", "14019": "Levitstown"}
    service.stations("opw", *({"id": ref, "name": name, **place} for ref, name in names.items()))
    for ref in names:
        service.series("opw", ref, "level", 1.42)
    first = _old_entry(
        hass, "14029", "Graiguenamanagh", scan_interval=30, stale_hours=6, alert_stage="alert"
    )
    second = _old_entry(hass, "14019", "Levitstown", scan_interval=20, stale_hours=12)

    assert await hass.config_entries.async_setup(first.entry_id)
    await hass.async_block_till_done()

    # The first station's entry became the shared one; the second joined it and its entry is gone
    (shared,) = hass.config_entries.async_entries(DOMAIN)
    assert shared is first
    assert hass.config_entries.async_get_entry(second.entry_id) is None
    assert shared.state is ConfigEntryState.LOADED
    assert shared.title == "Water Levels"
    assert shared.unique_id == "shared_stations"
    assert set(shared.data) == {"entry_kind", "held_stations", "kept_stations"}
    # The options are every station's now: the first station's, with the shortest interval
    assert shared.options == {"scan_interval": 20, "stale_hours": 6, "alert_stage": "alert"}
    assert station_coordinator(shared, 1).alert_stage == "alert"

    # Each station is kept in the entry itself, so the page lists one device for it and no more
    assert not shared.subentries
    graig, levitstown = stations_of(shared)
    assert (graig.title, graig.unique_id) == ("Graiguenamanagh", "opw_14029")
    assert graig.data["station"] == "14029"
    assert graig.data["source"] == "opw"
    assert levitstown.unique_id == "opw_14019"

    # Devices and entities kept their ids, and belong to the entry
    entities = er.async_get(hass)
    assert station_device(hass, "country_opw") is None
    for station in ("14029", "14019"):
        entity = entities.async_get(f"sensor.my_{station}_level")
        assert entity is not None
        assert entity.unique_id == f"{DOMAIN}_{station}_0001"
        assert entity.config_entry_id == shared.entry_id
        assert entity.config_subentry_id is None
        device = station_device(hass, station)
        assert device is not None
        assert device.id == entity.device_id
        assert device_owner(device) == {shared.entry_id: {None}}
        assert device.via_device_id is None
        # The station set up on its old entity, with a reading
        assert hass.states.get(f"sensor.my_{station}_level").state not in ("unknown", "unavailable")
    assert not ir.async_get(hass).issues


def _country_entry(hass: HomeAssistant, source: str, title: str, *old: str, **options: object):
    """A country as 1.x stored it: its stations as subentries, each with a device and an entity."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        unique_id=f"country_{source}",
        title=title,
        data={"entry_kind": "country", "source": source},
        options=options,
        subentries_data=[
            ConfigSubentryData(
                data={
                    "station": station,
                    "station_name": station,
                    "available_sensors": ["0001"],
                    "latitude": 52.54,
                    "longitude": -6.95,
                },
                subentry_type="station",
                title=station,
                unique_id=f"{source}_{station}",
            )
            for station in old
        ],
    )
    entry.add_to_hass(hass)
    registry = dr.async_get(hass)
    registry.async_get_or_create(
        config_entry_id=entry.entry_id, identifiers={(DOMAIN, f"country_{source}")}, name=title
    )
    for subentry in entry.subentries.values():
        device = registry.async_get_or_create(
            config_entry_id=entry.entry_id,
            config_subentry_id=subentry.subentry_id,
            identifiers={(DOMAIN, f"{source}_{subentry.title}")},
            name=subentry.title,
        )
        er.async_get(hass).async_get_or_create(
            "sensor",
            DOMAIN,
            f"{DOMAIN}_{source}_{subentry.title}_0001",
            config_entry=entry,
            config_subentry_id=subentry.subentry_id,
            device_id=device.id,
            suggested_object_id=f"my_{subentry.title}_level",
        )
    return entry


async def test_countries_move_into_the_shared_entry(hass: HomeAssistant) -> None:
    irish = _country_entry(hass, "opw", "Ireland", "14029", "14019")
    english = _country_entry(hass, "ea", "England", "3400th")
    stations = {**irish.subentries, **english.subentries}
    devices = {key: station_device(hass, key).id for key in ("country_ea", "ea_3400th")}

    await async_migrate_entries(hass)

    (shared,) = hass.config_entries.async_entries(DOMAIN)
    assert shared is irish
    assert shared.unique_id == "shared_stations"
    assert shared.title == "Water Levels"
    assert set(shared.data) == {"entry_kind", "held_stations"}
    # The stations kept their ids, so a repair issue still names its station, and each knows
    # its country
    assert not shared.subentries
    assert {each.station_id for each in stations_of(shared)} == set(stations)
    assert [each.data["source"] for each in stations_of(shared)] == ["opw", "opw", "ea"]
    entities = er.async_get(hass)
    for station in stations.values():
        entity = entities.async_get(f"sensor.my_{station.title}_level")
        assert entity is not None
        assert entity.config_entry_id == shared.entry_id
        assert entity.config_subentry_id is None
    # The devices are the same ones, so automations on a device still work
    for key in ("country_ea", "ea_3400th"):
        device = station_device(hass, key)
        assert device is not None
        assert device.id == devices[key]
        assert device_owner(device) == {shared.entry_id: {None}}


async def test_a_country_keeps_the_options_that_differ(hass: HomeAssistant) -> None:
    _country_entry(hass, "opw", "Ireland", "14029", scan_interval=30, stale_hours=6)
    _country_entry(hass, "ea", "England", "3400th", scan_interval=45, stale_hours=6)
    _country_entry(hass, "sepa", "Scotland", "234253", alert_stage="serious")

    await async_migrate_entries(hass)

    (shared,) = hass.config_entries.async_entries(DOMAIN)
    assert shared.options == {"scan_interval": 30, "stale_hours": 6}
    irish, english, scottish = stations_of(shared)
    assert "kept_options" not in irish.data
    assert english.data["kept_options"] == {"scan_interval": 45}
    # Scotland was at its own defaults, except for the alert
    assert scottish.data["kept_options"] == {"stale_hours": 3, "alert_stage": "serious"}


@pytest.mark.usefixtures("every_country")
async def test_a_country_that_held_a_key_moves_like_the_others(hass: HomeAssistant) -> None:
    norway = _country_entry(hass, "no", "Norway", "6.10.0")
    hass.config_entries.async_update_entry(norway, data={**norway.data, "api_key": "secret"})
    irish = _country_entry(hass, "opw", "Ireland", "14029")
    await async_migrate_entries(hass)
    (shared,) = hass.config_entries.async_entries(DOMAIN)
    assert shared.unique_id == "shared_stations"
    # The key is not kept, as nothing reads with it any more
    assert set(shared.data) == {"entry_kind", "held_stations"}
    assert [each.unique_id for each in stations_of(shared)] == ["no_6.10.0", "opw_14029"]
    assert irish.entry_id != shared.entry_id


async def test_a_country_nothing_can_read_keeps_its_own_entry(hass: HomeAssistant) -> None:
    unknown = _country_entry(hass, "nowhere", "Elsewhere", "1")
    irish = _country_entry(hass, "opw", "Ireland", "14029")
    await async_migrate_entries(hass)
    assert irish.unique_id == "shared_stations"
    assert unknown.unique_id == "country_nowhere"


async def test_a_country_that_fails_to_move_joins_at_the_next_start(
    hass: HomeAssistant, caplog: pytest.LogCaptureFixture
) -> None:
    irish = _country_entry(hass, "opw", "Ireland", "14029")
    english = _country_entry(hass, "ea", "England", "3400th")
    # It fails half way: the station is in both entries, and nothing is lost
    with patch.object(hass.config_entries, "async_remove", side_effect=RuntimeError("no")):
        await async_migrate_entries(hass)
    assert "Could not move the stations of England together" in caplog.text
    assert english.unique_id == "country_ea"

    await async_migrate_entries(hass)
    assert hass.config_entries.async_entries(DOMAIN) == [irish]
    assert [each.unique_id for each in stations_of(irish)] == ["opw_14029", "ea_3400th"]


async def test_moving_again_changes_nothing(hass: HomeAssistant) -> None:
    entry = _old_entry(hass, "14029", "Graiguenamanagh")
    await async_migrate_entries(hass)
    before = entry.as_dict()
    await async_migrate_entries(hass)
    assert entry.as_dict() == before
    assert len(stations_of(entry)) == 1


async def test_entries_that_cannot_be_moved_raise_a_repair_issue(hass: HomeAssistant) -> None:
    good = _old_entry(hass, "14029", "Graiguenamanagh")
    broken = MockConfigEntry(domain=DOMAIN, title="Broken", data={"station_name": "Broken"})
    broken.add_to_hass(hass)
    unknown = MockConfigEntry(
        domain=DOMAIN, title="Elsewhere", data={"source": "nowhere", "station": "1"}
    )
    unknown.add_to_hass(hass)

    await async_migrate_entries(hass)

    # The others are still moved
    assert good.unique_id == "shared_stations"
    assert len(stations_of(good)) == 1
    # The broken ones stay as they were, each with an issue that says what to do
    issues = ir.async_get(hass)
    for entry in (broken, unknown):
        assert not entry.subentries
        issue = issues.async_get_issue(DOMAIN, f"migration_failed_{entry.entry_id}")
        assert issue is not None
        assert issue.translation_key == "migration_failed"
        assert issue.translation_placeholders == {"station": entry.title}
        assert not issue.is_fixable


async def test_a_station_that_cannot_be_moved_says_so_until_it_can(hass: HomeAssistant) -> None:
    entry = _old_entry(hass, "14029", "Graiguenamanagh")
    issue_id = f"migration_failed_{entry.entry_id}"

    with patch(
        "custom_components.water_levels.migration._async_migrate", side_effect=RuntimeError("no")
    ):
        assert not await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()

    # Still its own entry, with its device and entities, and an issue that says what to do
    assert entry.state is ConfigEntryState.SETUP_ERROR
    assert entry.error_reason_translation_key == "station_not_moved"
    assert entry.unique_id == f"{DOMAIN}_14029"
    assert er.async_get(hass).async_get("sensor.my_14029_level") is not None
    assert ir.async_get(hass).async_get_issue(DOMAIN, issue_id) is not None
    # A search still knows the station is added
    assert "opw_14029" in async_configured_ids(hass)

    # The next start moves it, and the issue goes
    await async_migrate_entries(hass)
    assert entry.unique_id == "shared_stations"
    assert ir.async_get(hass).async_get_issue(DOMAIN, issue_id) is None


def _first_beta_entry(hass: HomeAssistant) -> MockConfigEntry:
    """The shared entry as 2.0.0b1 kept it: every station a subentry, with its device under it."""
    entry = _country_entry(hass, "opw", "Ireland", "14029", "14019", scan_interval=30)
    for subentry in list(entry.subentries.values()):
        hass.config_entries.async_update_subentry(
            entry, subentry, data={**subentry.data, "source": "opw", "thresholds": {"watch": 1.5}}
        )
    hass.config_entries.async_update_entry(
        entry, unique_id="shared_stations", title="Water Levels", data={"entry_kind": "shared"}
    )
    return entry


async def test_the_stations_of_the_first_beta_become_plain_devices(hass: HomeAssistant) -> None:
    shared = _first_beta_entry(hass)
    was = dict(shared.subentries)
    devices = {key: station_device(hass, key).id for key in ("opw_14029", "opw_14019")}

    await async_migrate_entries(hass)

    # No subentry is left, so the page has one row for each station
    assert not shared.subentries
    assert shared.options == {"scan_interval": 30}
    kept = {each.station_id: each for each in stations_of(shared)}
    assert list(kept) == list(was)
    for station_id, subentry in was.items():
        assert kept[station_id].title == subentry.title
        assert kept[station_id].unique_id == subentry.unique_id
        # What a station stored, such as levels the user set, is all still there
        assert kept[station_id].data == subentry.data
    # The same devices and entities, now the entry's own
    entities = er.async_get(hass)
    for key, device_id in devices.items():
        device = station_device(hass, key)
        assert device is not None
        assert device.id == device_id
        assert device_owner(device) == {shared.entry_id: {None}}
    for ref in ("14029", "14019"):
        entity = entities.async_get(f"sensor.my_{ref}_level")
        assert entity is not None
        assert entity.unique_id == f"{DOMAIN}_opw_{ref}_0001"
        assert entity.config_subentry_id is None
    assert async_configured_ids(hass) == {"opw_14029", "opw_14019"}


async def test_stations_that_fail_to_leave_their_subentries_are_moved_at_the_next_start(
    hass: HomeAssistant, caplog: pytest.LogCaptureFixture
) -> None:
    shared = _first_beta_entry(hass)
    devices = {key: station_device(hass, key).id for key in ("opw_14029", "opw_14019")}
    # It fails after the first station is safe in the entry and before its subentry is gone
    with patch.object(hass.config_entries, "async_remove_subentry", side_effect=RuntimeError("no")):
        await async_migrate_entries(hass)
    assert "Could not move the stations of Water Levels out of subentries" in caplog.text
    assert len(shared.subentries) == 2

    await async_migrate_entries(hass)

    assert not shared.subentries
    assert [each.unique_id for each in stations_of(shared)] == ["opw_14029", "opw_14019"]
    # Nothing was removed on the way
    for key, device_id in devices.items():
        assert station_device(hass, key).id == device_id
    assert er.async_get(hass).async_get("sensor.my_14029_level") is not None
