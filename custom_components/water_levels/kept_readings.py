"""The last reading of every sensor, kept on disk.

A gauge can be silent and the service out of reach just when Home Assistant starts again. The
sensors then show the last reading, marked as old, as they do in any other outage.
"""

from __future__ import annotations

from datetime import UTC, datetime
import logging
from typing import Any

from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.storage import Store
from homeassistant.util.hass_dict import HassKey

from .api import Reading
from .const import DOMAIN

_LOGGER = logging.getLogger(__name__)
STORAGE_VERSION = 1
STORAGE_KEY = f"{DOMAIN}.last_readings"
# The stations of a home are read one after another, and are saved together
SAVE_AFTER = 60  # seconds

type Readings = dict[str, Reading]


def _parse(saved: Any) -> Readings:
    """One station's readings as they are stored, without any that can't be read."""
    readings: Readings = {}
    for sensor, stored in saved.items():
        try:
            seconds, value = stored
            readings[sensor] = Reading(datetime.fromtimestamp(seconds, UTC), float(value))
        except (OverflowError, TypeError, ValueError) as err:
            _LOGGER.debug("The last reading of %s can't be read: %s", sensor, err)
    return readings


class KeptReadings:
    """The last readings of each station, by its device key and then by sensor."""

    def __init__(self, hass: HomeAssistant) -> None:
        self._store: Store[dict[str, Any]] = Store(hass, STORAGE_VERSION, STORAGE_KEY)
        self._stations: dict[str, Readings] = {}
        self._is_loaded = False

    async def async_load(self) -> None:
        """Know what was saved before Home Assistant stopped."""
        if self._is_loaded:
            return
        self._is_loaded = True
        saved = await self._store.async_load() or {}
        self._stations = {key: _parse(readings) for key, readings in saved.items()}

    def of(self, device_key: str) -> Readings:
        """A station's last readings. What is changed in them is kept once `async_save` is told."""
        return self._stations.setdefault(device_key, {})

    @callback
    def async_save(self) -> None:
        """Save what has changed soon, or when Home Assistant stops."""
        self._store.async_delay_save(self._to_save, SAVE_AFTER)

    @callback
    def async_keep_only(self, device_keys: set[str]) -> None:
        """Forget the stations that have been removed."""
        for key in self._stations.keys() - device_keys:
            del self._stations[key]

    async def async_forget(self) -> None:
        """Forget everything, once Home Assistant has no station left."""
        self._stations.clear()
        await self._store.async_remove()

    def _to_save(self) -> dict[str, Any]:
        return {
            key: {
                sensor: [reading.time.timestamp(), reading.value]
                for sensor, reading in readings.items()
            }
            for key, readings in self._stations.items()
        }


DATA_KEPT_READINGS: HassKey[KeptReadings] = HassKey(STORAGE_KEY)


def async_get_kept_readings(hass: HomeAssistant) -> KeptReadings:
    """The one set of last readings, which outlives a reload of the entry."""
    if DATA_KEPT_READINGS not in hass.data:
        hass.data[DATA_KEPT_READINGS] = KeptReadings(hass)
    return hass.data[DATA_KEPT_READINGS]
