"""Tests for moving one-station entries under their country's entry."""

from __future__ import annotations

from unittest.mock import patch

from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr, entity_registry as er, issue_registry as ir
from pytest_homeassistant_custom_component.common import MockConfigEntry
from pytest_homeassistant_custom_component.test_util.aiohttp import AiohttpClientMocker

from custom_components.water_levels.const import DOMAIN, LATEST_GEOJSON_URL
from custom_components.water_levels.country_flow import async_configured_ids
from custom_components.water_levels.diagnostics import async_get_config_entry_diagnostics
from custom_components.water_levels.migration import async_migrate_station_entries

from .common import coordinator as station_coordinator
from .test_england import _entry as england_entry, _mock_api as mock_england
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


async def test_stations_move_under_their_country(  # noqa: PLR0915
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

    # The first station's entry became Ireland; the second joined it and its entry is gone
    (ireland,) = hass.config_entries.async_entries(DOMAIN)
    assert ireland is first
    assert hass.config_entries.async_get_entry(second.entry_id) is None
    assert ireland.state is ConfigEntryState.LOADED
    assert ireland.title == "Ireland"
    assert ireland.unique_id == "country_opw"
    assert ireland.data == {"entry_kind": "country", "source": "opw"}
    # The options are the country's now: the first station's, with the shortest interval
    assert ireland.options == {"scan_interval": 20, "stale_hours": 6, "alert_stage": "alert"}
    assert station_coordinator(ireland, 1).alert_stage == "alert"

    graig, levitstown = ireland.subentries.values()
    assert (graig.title, graig.unique_id, graig.subentry_type) == (
        "Graiguenamanagh",
        "opw_14029",
        "station",
    )
    assert graig.data["station"] == "14029"
    assert levitstown.unique_id == "opw_14019"

    # Devices and entities kept their ids, and belong to the country and their station
    entities = er.async_get(hass)
    devices = dr.async_get(hass)
    country_device = devices.async_get_device(identifiers={(DOMAIN, "country_opw")})
    assert country_device is not None
    for station, subentry in (("14029", graig), ("14019", levitstown)):
        entity = entities.async_get(f"sensor.my_{station}_level")
        assert entity is not None
        assert entity.unique_id == f"{DOMAIN}_{station}_0001"
        assert entity.config_entry_id == ireland.entry_id
        assert entity.config_subentry_id == subentry.subentry_id
        device = devices.async_get_device(identifiers={(DOMAIN, station)})
        assert device is not None
        assert device.id == entity.device_id
        assert device.config_entries == {ireland.entry_id}
        assert device.config_entries_subentries == {ireland.entry_id: {subentry.subentry_id}}
        assert device.via_device_id == country_device.id
        # The station set up on its old entity, with a reading
        assert hass.states.get(f"sensor.my_{station}_level").state not in ("unknown", "unavailable")
    assert not ir.async_get(hass).issues


async def test_each_country_gets_its_own_entry(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    mock_england(aioclient_mock)
    _mock_station(aioclient_mock)
    aioclient_mock.get(LATEST_GEOJSON_URL, json=LATEST)
    irish = _old_entry(hass, "14029", "Graiguenamanagh")
    english = england_entry(hass)

    assert await hass.config_entries.async_setup(irish.entry_id)
    await hass.async_block_till_done()

    assert {entry.title for entry in hass.config_entries.async_entries(DOMAIN)} == {
        "Ireland",
        "England",
    }
    assert english.unique_id == "country_ea"
    assert english.data == {"entry_kind": "country", "source": "ea"}
    (kingston,) = english.subentries.values()
    assert kingston.unique_id == "ea_3400TH"
    assert kingston.data["level_measure"]
    assert english.state is ConfigEntryState.LOADED


async def test_moving_again_changes_nothing(hass: HomeAssistant) -> None:
    entry = _old_entry(hass, "14029", "Graiguenamanagh")
    await async_migrate_station_entries(hass)
    before = entry.as_dict()
    await async_migrate_station_entries(hass)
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

    await async_migrate_station_entries(hass)

    # The others are still moved
    assert good.unique_id == "country_opw"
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
    await async_migrate_station_entries(hass)
    assert entry.unique_id == "country_opw"
    assert ir.async_get(hass).async_get_issue(DOMAIN, issue_id) is None
