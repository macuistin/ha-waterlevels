"""Tests for moving the stations of older versions into the one shared entry."""

from __future__ import annotations

from unittest.mock import patch

from homeassistant.config_entries import ConfigEntryState, ConfigSubentryData
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr, entity_registry as er, issue_registry as ir
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry
from pytest_homeassistant_custom_component.test_util.aiohttp import AiohttpClientMocker

from custom_components.water_levels.const import DOMAIN, LATEST_GEOJSON_URL
from custom_components.water_levels.diagnostics import async_get_config_entry_diagnostics
from custom_components.water_levels.migration import async_migrate_entries
from custom_components.water_levels.search import async_configured_ids

from .common import coordinator as station_coordinator, device as station_device, device_owner
from .test_init import LATEST, _mock_station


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
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    _mock_station(aioclient_mock, "14029")
    _mock_station(aioclient_mock, "14019")
    aioclient_mock.get(LATEST_GEOJSON_URL, json=LATEST)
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
    assert shared.data == {"entry_kind": "shared"}
    # The options are every station's now: the first station's, with the shortest interval
    assert shared.options == {"scan_interval": 20, "stale_hours": 6, "alert_stage": "alert"}
    assert station_coordinator(shared, 1).alert_stage == "alert"

    graig, levitstown = shared.subentries.values()
    assert (graig.title, graig.unique_id, graig.subentry_type) == (
        "Graiguenamanagh",
        "opw_14029",
        "station",
    )
    assert graig.data["station"] == "14029"
    assert graig.data["source"] == "opw"
    assert levitstown.unique_id == "opw_14019"

    # Devices and entities kept their ids, and belong to the entry and their station
    entities = er.async_get(hass)
    country_device = station_device(hass, "country_opw")
    assert country_device is not None
    for station, subentry in (("14029", graig), ("14019", levitstown)):
        entity = entities.async_get(f"sensor.my_{station}_level")
        assert entity is not None
        assert entity.unique_id == f"{DOMAIN}_{station}_0001"
        assert entity.config_entry_id == shared.entry_id
        assert entity.config_subentry_id == subentry.subentry_id
        device = station_device(hass, station)
        assert device is not None
        assert device.id == entity.device_id
        assert device_owner(device) == {shared.entry_id: {subentry.subentry_id}}
        assert device.via_device_id == country_device.id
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
    assert shared.data == {"entry_kind": "shared"}
    # The stations kept their subentries, and each knows its country
    assert set(shared.subentries) == set(stations)
    assert [sub.data["source"] for sub in shared.subentries.values()] == ["opw", "opw", "ea"]
    entities = er.async_get(hass)
    for subentry_id, station in stations.items():
        entity = entities.async_get(f"sensor.my_{station.title}_level")
        assert entity is not None
        assert entity.config_entry_id == shared.entry_id
        assert entity.config_subentry_id == subentry_id
    # The devices are the same ones, so automations on a device still work
    (kingston,) = english.subentries
    for key, subentry_id in (("country_ea", None), ("ea_3400th", kingston)):
        device = station_device(hass, key)
        assert device is not None
        assert device.id == devices[key]
        assert device_owner(device) == {shared.entry_id: {subentry_id}}


async def test_a_country_keeps_the_options_that_differ(hass: HomeAssistant) -> None:
    _country_entry(hass, "opw", "Ireland", "14029", scan_interval=30, stale_hours=6)
    _country_entry(hass, "ea", "England", "3400th", scan_interval=45, stale_hours=6)
    _country_entry(hass, "sepa", "Scotland", "234253", alert_stage="serious")

    await async_migrate_entries(hass)

    (shared,) = hass.config_entries.async_entries(DOMAIN)
    assert shared.options == {"scan_interval": 30, "stale_hours": 6}
    irish, english, scottish = shared.subentries.values()
    assert "kept_options" not in irish.data
    assert english.data["kept_options"] == {"scan_interval": 45}
    # Scotland was at its own defaults, except for the alert
    assert scottish.data["kept_options"] == {"stale_hours": 3, "alert_stage": "serious"}


@pytest.mark.usefixtures("service_countries")
async def test_a_country_that_held_a_key_moves_like_the_others(hass: HomeAssistant) -> None:
    norway = _country_entry(hass, "no", "Norway", "6.10.0")
    hass.config_entries.async_update_entry(norway, data={**norway.data, "api_key": "secret"})
    irish = _country_entry(hass, "opw", "Ireland", "14029")
    await async_migrate_entries(hass)
    (shared,) = hass.config_entries.async_entries(DOMAIN)
    assert shared.unique_id == "shared_stations"
    # The key is not kept, as nothing reads with it any more
    assert shared.data == {"entry_kind": "shared"}
    assert [sub.unique_id for sub in shared.subentries.values()] == ["no_6.10.0", "opw_14029"]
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
    assert [sub.unique_id for sub in irish.subentries.values()] == ["opw_14029", "ea_3400th"]


async def test_moving_again_changes_nothing(hass: HomeAssistant) -> None:
    entry = _old_entry(hass, "14029", "Graiguenamanagh")
    await async_migrate_entries(hass)
    before = entry.as_dict()
    await async_migrate_entries(hass)
    assert entry.as_dict() == before
    assert len(entry.subentries) == 1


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
    assert len(good.subentries) == 1
    # The broken ones stay as they were, each with an issue that says what to do
    issues = ir.async_get(hass)
    for entry in (broken, unknown):
        assert not entry.subentries
        issue = issues.async_get_issue(DOMAIN, f"migration_failed_{entry.entry_id}")
        assert issue is not None
        assert issue.translation_key == "migration_failed"
        assert issue.translation_placeholders == {"station": entry.title}
        assert not issue.is_fixable


async def test_a_station_that_cannot_be_moved_keeps_working_until_it_can(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    _mock_station(aioclient_mock)
    aioclient_mock.get(LATEST_GEOJSON_URL, json=LATEST)
    entry = _old_entry(hass, "14029", "Graiguenamanagh")
    issue_id = f"migration_failed_{entry.entry_id}"

    with patch(
        "custom_components.water_levels.migration._async_migrate", side_effect=RuntimeError("no")
    ):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()

    # Still its own entry, with its readings
    assert entry.state is ConfigEntryState.LOADED
    assert entry.unique_id == f"{DOMAIN}_14029"
    assert hass.states.get("sensor.my_14029_level").state == "1.42"
    assert ir.async_get(hass).async_get_issue(DOMAIN, issue_id) is not None
    diagnostics = await async_get_config_entry_diagnostics(hass, entry)
    assert diagnostics["entry"]["data"]["station"] == "14029"
    assert diagnostics["data"]["0001"] == 1.42
    # A search still knows the station is added
    assert "opw_14029" in async_configured_ids(hass)

    # The next start moves it, and the issue goes
    assert await hass.config_entries.async_unload(entry.entry_id)
    await async_migrate_entries(hass)
    assert entry.unique_id == "shared_stations"
    assert ir.async_get(hass).async_get_issue(DOMAIN, issue_id) is None
