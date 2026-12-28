"""Tests for the repair issue raised when a station stops reporting for good."""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any

from freezegun.api import FrozenDateTimeFactory
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers import issue_registry as ir

from custom_components.water_levels.const import DOMAIN

from .common import coordinator as station_coordinator, station
from .fake_service import FakeService
from .service_stations import graiguenamanagh, set_up, shared_entry

FORTY_DAYS_AGO = datetime.fromisoformat("2026-09-09T18:00:00+00:00")
YESTERDAY = datetime.fromisoformat("2026-10-18T18:00:00+00:00")


def _issue(hass: HomeAssistant, entry: ConfigEntry[Any]) -> ir.IssueEntry | None:
    # One per station: the entry's id and the station's subentry id
    issue_id = f"station_not_reporting_{entry.entry_id}_{station(entry).subentry_id}"
    return ir.async_get(hass).async_get_issue(DOMAIN, issue_id)


async def test_dead_station_raises_and_clears_a_repair_issue(
    hass: HomeAssistant, service: FakeService, frozen_now: FrozenDateTimeFactory
) -> None:
    service.series("opw", "14029", "level", 1.0, until=FORTY_DAYS_AGO)
    entry = shared_entry(hass, graiguenamanagh())
    await set_up(hass, entry)

    issue = _issue(hass, entry)
    assert issue is not None
    assert issue.translation_key == "station_not_reporting"
    assert issue.translation_placeholders == {"station": "Graiguenamanagh", "days": "40"}
    assert not issue.is_fixable

    # The station reports again: the issue clears itself
    service.series("opw", "14029", "level", 1.1)
    frozen_now.tick(timedelta(minutes=15))
    await station_coordinator(entry).async_refresh()
    await hass.async_block_till_done()
    assert _issue(hass, entry) is None


async def test_quiet_station_raises_no_issue(hass: HomeAssistant, service: FakeService) -> None:
    # A day without a reading is an outage, shown by Data Stale, not a repair issue
    service.series("opw", "14029", "level", 1.0, until=YESTERDAY)
    entry = shared_entry(hass, graiguenamanagh())
    await set_up(hass, entry)
    assert _issue(hass, entry) is None


async def test_unloading_removes_the_issue(hass: HomeAssistant, service: FakeService) -> None:
    service.series("opw", "14029", "level", 1.0, until=FORTY_DAYS_AGO)
    entry = shared_entry(hass, graiguenamanagh())
    await set_up(hass, entry)
    assert _issue(hass, entry) is not None

    await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()
    assert _issue(hass, entry) is None
