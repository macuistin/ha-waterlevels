"""Tests for the Flow Percentile sensor, read from a station's published flow percentiles."""

from __future__ import annotations

from typing import Any

from homeassistant.core import HomeAssistant
import pytest

from custom_components.water_levels.flow import flow_percentile

from .common import station
from .fake_service import FakeService
from .service_stations import graiguenamanagh, set_up, shared_entry

RECORD_PATH = "/v2/sources/opw/stations/14029/record"
LEVEL_AND_FLOW = {"0001": "level", "discharge": "flow"}

# Flows (m³/s) exceeded this share of the time, as published for one station
FLOWS = {
    1: 16.154,
    5: 10.745,
    10: 8.135,
    25: 4.961,
    50: 3.084,
    75: 2.045,
    80: 1.856,
    90: 1.447,
    95: 1.158,
    99: 0.712,
}
LEVELS = {f"p{pct:02d}": flow for pct, flow in FLOWS.items()}


def test_flow_percentile_is_read_off_the_published_flows() -> None:
    # A published flow gives its own percentile: exceeded 50% of the time is the median
    assert flow_percentile(3.084, LEVELS) == 50.0
    assert flow_percentile(10.745, LEVELS) == 95.0
    assert flow_percentile(1.158, LEVELS) == 5.0
    # Between two published flows it is interpolated, and rises with the flow
    assert flow_percentile(4.606, LEVELS) == pytest.approx(71.1, abs=0.05)
    values = [flow_percentile(flow, LEVELS) for flow in (0.9, 1.5, 2.5, 4, 7, 12)]
    assert values == sorted(values)
    assert all(value is not None and 1 < value < 99 for value in values)


def test_flow_percentile_stops_at_the_ends_of_the_record() -> None:
    assert flow_percentile(40.0, LEVELS) == 99.0
    assert flow_percentile(0.3, LEVELS) == 1.0
    assert flow_percentile(0.0, LEVELS) == 1.0


def test_flow_percentile_needs_a_usable_record() -> None:
    assert flow_percentile(None, LEVELS) is None
    assert flow_percentile(3.0, {}) is None
    assert flow_percentile(3.0, {"p50": 3.0, "p05": 10.0}) is None
    # Flows that fall as the exceedance rises are out of order
    assert flow_percentile(3.0, {**LEVELS, "p10": 20.0}) is None


def _with_a_flow(service: FakeService) -> dict[str, Any]:
    """An Irish station that measures a flow, from before its percentiles were looked up."""
    service.series("opw", "14029", "level", 1.42)
    service.series("opw", "14029", "flow", 4.606)
    data = graiguenamanagh(available_sensors=[*LEVEL_AND_FLOW], measurements=LEVEL_AND_FLOW)
    return {key: value for key, value in data.items() if key != "flow_percentiles"}


async def test_flow_percentile_sensor(hass: HomeAssistant, service: FakeService) -> None:
    entry = shared_entry(hass, _with_a_flow(service))
    service.know(RECORD_PATH, {"flowExceeded": {str(pct): flow for pct, flow in FLOWS.items()}})
    await set_up(hass, entry)

    percentile = hass.states.get("sensor.graiguenamanagh_flow_percentile")
    assert float(percentile.state) == pytest.approx(71.1, abs=0.05)
    assert percentile.attributes["unit_of_measurement"] == "%"
    assert percentile.attributes["median_flow_m3s"] == 3.084
    assert percentile.attributes["exceeded_5_percent_flow_m3s"] == 10.745
    assert percentile.attributes["exceeded_95_percent_flow_m3s"] == 1.158
    # It is as old as the discharge it comes from
    discharge = hass.states.get("sensor.graiguenamanagh_discharge")
    assert discharge.attributes["unit_of_measurement"] == "m³/s"
    assert percentile.attributes["last_reported"] == discharge.attributes["last_reported"]
    assert percentile.attributes["stale"] == discharge.attributes["stale"]
    assert station(entry).data["flow_percentiles"] == LEVELS


async def test_no_flow_percentile_without_published_percentiles(
    hass: HomeAssistant, service: FakeService
) -> None:
    entry = shared_entry(hass, _with_a_flow(service))
    service.know(RECORD_PATH, {"exceeded": {"50": 0.5}})
    await set_up(hass, entry)

    assert hass.states.get("sensor.graiguenamanagh_discharge").state == "4.606"
    assert hass.states.get("sensor.graiguenamanagh_flow_percentile") is None
    # "None published" is remembered, so it isn't asked again
    assert station(entry).data["flow_percentiles"] == {}


async def test_stations_without_flow_do_not_fetch_percentiles(
    hass: HomeAssistant, service: FakeService
) -> None:
    data = _with_a_flow(service)
    data |= {"available_sensors": ["0001"], "measurements": {"0001": "level"}}
    entry = shared_entry(hass, data)
    service.know(RECORD_PATH, {"flowExceeded": {"50": 3.0}})
    await set_up(hass, entry)
    assert "flow_percentiles" not in station(entry).data
    assert hass.states.get("sensor.graiguenamanagh_flow_percentile") is None
