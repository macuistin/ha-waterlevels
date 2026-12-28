"""Stations the service reads, stored as the setup steps store them."""

from __future__ import annotations

from typing import Any

from homeassistant.config_entries import ConfigSubentryData
from homeassistant.core import HomeAssistant
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.water_levels.const import DOMAIN

# Later than any country's own, so a station that has it is not looked up again
SENSORS_VERSION = 99


def stored_station(source: str, ref: str, name: str, **more: Any) -> dict[str, Any]:
    """A station's data, already looked up in the service. It measures a level by default."""
    return {
        "source": source,
        "station": ref,
        "station_name": name,
        "latitude": 51.4,
        "longitude": -0.3,
        "available_sensors": ["0001"],
        "measurements": {"0001": "level"},
        "service_station": ref,
        "sensors_version": SENSORS_VERSION,
        **more,
    }


def graiguenamanagh(**more: Any) -> dict[str, Any]:
    """An Irish station, whose entities the tests know by name, with levels for a stage."""
    levels = {"watch": 1.5, "alert": 2.5, "serious": 3.5}
    place = {"latitude": 52.54, "longitude": -6.95}
    known = {**place, "suggested_thresholds": levels, "flow_percentiles": {}}
    return stored_station("opw", "14029", "Graiguenamanagh", **{**known, **more})


def shared_entry(hass: HomeAssistant, *stations: dict[str, Any], **options: Any) -> MockConfigEntry:
    """The shared entry with stations stored as the setup steps store them."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Water Levels",
        unique_id="shared_stations",
        data={"entry_kind": "shared"},
        options=options,
        subentries_data=[
            ConfigSubentryData(
                data=data,
                subentry_type="station",
                title=data["station_name"],
                unique_id=f"{data['source']}_{data['station']}",
            )
            for data in stations
        ],
    )
    entry.add_to_hass(hass)
    return entry


async def set_up(hass: HomeAssistant, entry: MockConfigEntry) -> None:
    """Set an entry up, with what it looks up in the background."""
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done(wait_background_tasks=True)
