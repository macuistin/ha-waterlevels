"""The last 30 days of a station just added, so that its graphs are full from the first day.

Home Assistant keeps an hourly average of every sensor for good, and starts with nothing. What the
publisher still has of the days before is written there once, when the station is added.
"""

from __future__ import annotations

from collections.abc import Iterable
from datetime import datetime, timedelta
import logging
from typing import Any, cast

from homeassistant.components.recorder.models import (
    StatisticData,
    StatisticMetaData,
    statistics as statistics_models,
)
from homeassistant.components.recorder.statistics import (
    async_import_statistics,
    statistics_during_period,
)
from homeassistant.components.sensor import ATTR_STATE_CLASS, SensorStateClass
from homeassistant.components.sensor.const import UNIT_CONVERTERS
from homeassistant.const import ATTR_UNIT_OF_MEASUREMENT
from homeassistant.core import HomeAssistant, State
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.event import async_call_later
from homeassistant.helpers.recorder import get_instance
from homeassistant.util import dt as dt_util

from .api import Reading, StationNotFound, WaterlevelError
from .const import CONF_WANTS_PAST_MONTH, DOMAIN
from .coordinator import StationCoordinator
from .measurements import SENSOR_DESCRIPTIONS

_LOGGER = logging.getLogger(__name__)
PAST_MONTH = timedelta(days=30)
RECORDER = "recorder"
# A publisher that takes too long for a month is often quicker later
RETRY_AFTER = (timedelta(hours=1), timedelta(hours=6))
# Older Home Assistant releases know only that there is an average, not which kind
_MEAN_TYPE = getattr(statistics_models, "StatisticMeanType", None)


async def async_fill_past_month(hass: HomeAssistant, coordinator: StationCoordinator) -> None:
    """Write the last 30 days of each of a new station's sensors, once."""
    if coordinator.entry_data.get(CONF_WANTS_PAST_MONTH) and RECORDER in hass.config.components:
        await _async_fill(hass, coordinator, coordinator.available_sensors, RETRY_AFTER)


async def _async_fill(
    hass: HomeAssistant,
    coordinator: StationCoordinator,
    keys: Iterable[str],
    waits: tuple[timedelta, ...],
) -> None:
    """Write the month of some sensors, and try those that failed again after the first wait."""
    failed = [key for key in keys if not await _async_fill_sensor(hass, coordinator, key)]
    if not failed:
        coordinator.async_note_past_month()
        return
    if not waits:
        # The next start tries once more
        return

    async def _try_again(_now: datetime) -> None:
        await _async_fill(hass, coordinator, failed, waits[1:])

    coordinator.config_entry.async_on_unload(async_call_later(hass, waits[0], _try_again))


async def _async_fill_sensor(
    hass: HomeAssistant, coordinator: StationCoordinator, key: str
) -> bool:
    """Write the month of one sensor. False when it could not be read this time."""
    if (state := _averaged_state(hass, coordinator, key)) is None:
        return True
    try:
        readings = await coordinator.async_past_month(key)
    except StationNotFound:
        # The publisher has no more than the newest readings
        return True
    except WaterlevelError as err:
        _LOGGER.debug("No past month of %s yet: %s", state.entity_id, err)
        return False
    await _async_write(hass, state, key, readings)
    return True


def _averaged_state(hass: HomeAssistant, coordinator: StationCoordinator, key: str) -> State | None:
    """The state of a sensor Home Assistant keeps a plain average of. None for one switched off."""
    unique_id = f"{DOMAIN}_{coordinator.device_key}_{key}"
    entity_id = er.async_get(hass).async_get_entity_id("sensor", DOMAIN, unique_id)
    state = hass.states.get(entity_id) if entity_id and key in SENSOR_DESCRIPTIONS else None
    if state is None or state.attributes.get(ATTR_STATE_CLASS) != SensorStateClass.MEASUREMENT:
        return None
    return state


async def _async_write(
    hass: HomeAssistant, state: State, key: str, readings: list[Reading]
) -> None:
    this_hour = _hour_of(dt_util.utcnow())
    first = this_hour - PAST_MONTH
    hours = _by_hour(each for each in readings if first <= each.time < this_hour)
    if not hours:
        return
    kept = await _async_hours_kept(hass, state.entity_id, first, this_hour)
    description = SENSOR_DESCRIPTIONS[key]
    # The averages are kept in the unit the user chose for the sensor
    unit = state.attributes.get(ATTR_UNIT_OF_MEASUREMENT)
    native_unit = description.native_unit_of_measurement
    converter = UNIT_CONVERTERS.get(description.device_class)

    def _shown(value: float) -> float:
        if converter is None or unit == native_unit:
            return value
        return converter.convert(value, native_unit, unit)

    averages = [
        StatisticData(
            start=hour,
            mean=_shown(sum(values) / len(values)),
            min=_shown(min(values)),
            max=_shown(max(values)),
        )
        for hour, values in hours.items()
        if hour not in kept
    ]
    unit_class = converter.UNIT_CLASS if converter else None
    async_import_statistics(hass, _metadata(state.entity_id, unit, unit_class), averages)


def _metadata(entity_id: str, unit: str | None, unit_class: str | None) -> StatisticMetaData:
    """What the averages are of, in the form this release of Home Assistant takes."""
    described: dict[str, Any] = {
        "has_sum": False,
        "name": None,
        "source": RECORDER,
        "statistic_id": entity_id,
        "unit_of_measurement": unit,
    }
    if _MEAN_TYPE is None:
        described["has_mean"] = True
    else:
        described["mean_type"] = _MEAN_TYPE.ARITHMETIC
    if "unit_class" in StatisticMetaData.__annotations__:
        described["unit_class"] = unit_class
    return cast(StatisticMetaData, described)


def _hour_of(time: datetime) -> datetime:
    return time.replace(minute=0, second=0, microsecond=0)


def _by_hour(readings: Iterable[Reading]) -> dict[datetime, list[float]]:
    hours: dict[datetime, list[float]] = {}
    for reading in readings:
        hours.setdefault(_hour_of(dt_util.as_utc(reading.time)), []).append(reading.value)
    return hours


async def _async_hours_kept(
    hass: HomeAssistant, entity_id: str, first: datetime, last: datetime
) -> set[datetime]:
    """The hours Home Assistant has already, from a station removed and added again."""
    kept = await get_instance(hass).async_add_executor_job(
        lambda: statistics_during_period(hass, first, last, {entity_id}, "hour", None, {"mean"})
    )
    return {dt_util.utc_from_timestamp(row["start"]) for row in kept.get(entity_id, [])}
