"""Tests for the trend and the flood stage, which every station's coordinator shares."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from homeassistant.core import HomeAssistant
import pytest

from custom_components.water_levels.api import Reading
from custom_components.water_levels.coordinator import trend_rate, trend_word

from .common import coordinator as station_coordinator
from .fake_service import FakeService
from .service_stations import graiguenamanagh, set_up, shared_entry

START = datetime(2026, 10, 19, 15, 0, tzinfo=UTC)
NOW = START + timedelta(hours=3)


def _rising(count: int, step: float = 0.01) -> list[Reading]:
    """Readings 15 minutes apart, rising by step each time."""
    return [Reading(START + timedelta(minutes=15 * i), 1.0 + i * step) for i in range(count)]


def test_trend_rate() -> None:
    # 1 cm every 15 minutes is 4 cm an hour
    assert trend_rate(_rising(13)) == 0.04
    # Only the last 3 hours count: a flat start doesn't dilute the rate
    flat = [Reading(START - timedelta(hours=10 - i), 1.0) for i in range(10)]
    assert trend_rate(flat + _rising(13)) == 0.04
    assert trend_rate(_rising(13, step=-0.005)) == -0.02
    # Too few readings, or too short a span
    assert trend_rate(_rising(2)) is None
    assert trend_rate([Reading(START + timedelta(minutes=i), 1.0) for i in range(5)]) is None
    assert trend_rate([]) is None


@pytest.mark.parametrize(
    ("level", "trend"), [(1.00, "falling"), (1.21, "steady"), (1.50, "rising")]
)
def test_trend_against_a_reading_two_hours_earlier(level: float, trend: str) -> None:
    current = Reading(NOW, level)
    levels = [Reading(NOW - timedelta(days=6), 0.9), Reading(NOW - timedelta(hours=2), 1.2)]
    assert trend_word(current, [*levels, current]) == trend


def test_no_trend_without_a_reading_near_two_hours_earlier() -> None:
    current = Reading(NOW, 1.5)
    assert trend_word(current, [Reading(NOW - timedelta(days=1), 0.9), current]) is None
    assert trend_word(current, []) is None
    assert trend_word(None, [current]) is None


async def test_flood_stage_sorts_thresholds_set_out_of_order(
    hass: HomeAssistant, service: FakeService
) -> None:
    service.series("opw", "14029", "level", 2.0)
    entry = shared_entry(hass, graiguenamanagh())
    await set_up(hass, entry)
    coordinator = station_coordinator(entry)
    # Watch above Serious: the lowest value still acts as Watch
    coordinator.set_threshold("watch", 3.0)
    coordinator.set_threshold("alert", 2.5)
    coordinator.set_threshold("serious", 1.0)
    assert coordinator.flood_stage() == "watch"
    coordinator.set_threshold("serious", 1.5)
    coordinator.set_threshold("alert", 1.0)
    coordinator.set_threshold("watch", 2.0)
    assert coordinator.flood_stage() == "serious"
