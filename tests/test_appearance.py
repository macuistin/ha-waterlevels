"""How the stations of each country appear: device, page, limits and default thresholds.

The service reads these countries. What is checked here is what a station from an earlier version
keeps, so a changed device key or a lost threshold fails.
"""

from __future__ import annotations

from datetime import timedelta
from typing import Any
from unittest.mock import MagicMock

from homeassistant.components.sensor import SensorEntity
from homeassistant.core import HomeAssistant
import pytest

from custom_components.water_levels import sensor
from custom_components.water_levels.coordinator import StationCoordinator
from custom_components.water_levels.country import make_provider
from custom_components.water_levels.past_floods import PastFloods
from custom_components.water_levels.providers import READ_DIRECTLY, THROUGH_SERVICE

from .common import station
from .service_stations import shared_entry, stored_station

pytestmark = pytest.mark.usefixtures("every_country")


def _coordinator(hass: HomeAssistant, source: str, ref: str, **more: Any) -> StationCoordinator:
    entry = shared_entry(hass, stored_station(source, ref, "Bridge", **more))
    provider = make_provider(hass, source)
    return provider.create_coordinator(hass, entry, station(entry))


@pytest.mark.parametrize(
    ("source", "device_key", "limits"),
    [
        ("opw", "123", (0.0, 15.0)),
        ("ea", "ea_123", (-50.0, 1000.0)),
        ("sepa", "sepa_123", (-50.0, 1500.0)),
        ("nrw", "nrw_123", (-10.0, 50.0)),
        ("no", "no_123", (-50.0, 2500.0)),
        ("pegelonline", "de_123", (-10.0, 30.0)),
        ("eccc", "eccc_123", (-50.0, 5000.0)),
        ("fr", "fr_123", (-50.0, 1000.0)),
        ("us", "us_123", (-50.0, 1000.0)),
        ("cz", "cz_123", (0.0, 15.0)),
        ("lu", "lu_123", (-50.0, 100.0)),
        ("lt", "lt_123", (-50.0, 100.0)),
        ("fi", "fi_123", (-50.0, 100.0)),
        ("nl", "nl_123", (-50.0, 100.0)),
        ("ch", "ch_123", (0.0, 2500.0)),
        ("dk", "dk_123", (-10.0, 50.0)),
        ("arso", "arso_123", (-5.0, 20.0)),
        ("arpal", "arpal_123", (-5.0, 20.0)),
        ("ideam", "ideam_123", (-5.0, 100.0)),
        ("se", "se_123", (0.0, 15.0)),
    ],
)
def test_a_station_keeps_its_device_and_limits(
    hass: HomeAssistant, source: str, device_key: str, limits: tuple[float, float]
) -> None:
    coordinator = _coordinator(hass, source, "123")
    assert coordinator.device_key == device_key
    assert coordinator.threshold_limits == limits
    # Its publisher is credited, whoever reads it
    assert coordinator.attribution == coordinator.provider.attribution


def test_every_country_of_the_service_is_checked_here() -> None:
    (cases,) = test_a_station_keeps_its_device_and_limits.pytestmark
    assert {case[0] for case in cases.args[1]} == {shown.source for shown in THROUGH_SERVICE}


@pytest.mark.parametrize(
    ("source", "page"),
    [
        ("opw", "https://waterlevel.ie/0000014029/"),
        ("ea", None),
        ("sepa", "https://waterlevels.sepa.org.uk/Station/14029"),
        ("fr", None),
    ],
)
def test_a_station_links_to_its_page(hass: HomeAssistant, source: str, page: str | None) -> None:
    assert _coordinator(hass, source, "14029").configuration_url == page


@pytest.mark.parametrize("source", ["pegelonline", "eccc"])
def test_a_page_by_the_stations_own_number(hass: HomeAssistant, source: str) -> None:
    page = _coordinator(hass, source, "2730010").configuration_url
    assert page is not None
    assert "2730010" in page


@pytest.mark.parametrize("source", ["nrw", "no", "nl", "ch", "dk", "arso", "arpal", "ideam"])
def test_a_publisher_with_no_page_for_each_station_is_linked_to(
    hass: HomeAssistant, source: str
) -> None:
    page = _coordinator(hass, source, "1").configuration_url
    assert page is not None
    assert page.startswith("https://")


def test_an_english_stations_page_has_a_number_of_its_own(hass: HomeAssistant) -> None:
    coordinator = _coordinator(hass, "ea", "3400TH", rloi_id="7267")
    assert coordinator.configuration_url == (
        "https://check-for-flooding.service.gov.uk/station/7267"
    )


@pytest.mark.parametrize(
    ("source", "minutes", "stale_hours"),
    [("opw", 15, 3), ("sepa", 30, 3), ("cz", 30, 3), ("fi", 180, 48), ("ideam", 180, 72)],
)
def test_a_station_is_read_at_the_pace_of_its_publisher(
    hass: HomeAssistant, source: str, minutes: int, stale_hours: int
) -> None:
    coordinator = _coordinator(hass, source, "1")
    assert coordinator.update_interval == timedelta(minutes=minutes)
    assert coordinator.stale_after == timedelta(hours=stale_hours)


@pytest.mark.parametrize(
    ("source", "levels", "thresholds", "origin"),
    [
        (
            "opw",
            {"p01": 1.5, "annual_max_median": 2.5, "annual_max_highest": 3.25},
            (1.5, 2.5, 3.25),
            "alarm_levels",
        ),
        ("ea", {"typical_high": 5.0, "highest_recent": 6.0}, (5.5, 5.8, 6.0), "stage_scale"),
        ("pegelonline", {"m_i": 6.2, "m_ii": 8.3}, (6.2, 7.25, 8.3), "gauge_marks"),
        ("us", {"action": 1.5, "minor": 3.0, "moderate": 3.6}, (1.5, 3.0, 3.6), "flood_stages"),
        ("arso", {"vv1": 2.0, "vv3": 4.0}, (2.0, None, 4.0), "alarm_levels"),
        ("cz", {"spa1": 2.0, "spa2": 3.0, "spa3": 4.0}, (None, None, None), "flood_degrees"),
        ("fr", {}, (None, None, None), "fallback"),
    ],
)
def test_the_levels_a_station_stored_still_set_its_thresholds(
    hass: HomeAssistant,
    source: str,
    levels: dict[str, float],
    thresholds: tuple[float | None, ...],
    origin: str,
) -> None:
    coordinator = _coordinator(hass, source, "1", station_info={"levels": levels})
    expected = dict(zip(("watch", "alert", "serious"), thresholds, strict=True))
    assert coordinator.default_thresholds() == (expected, origin)


def test_only_czechia_has_no_flood_alerts(hass: HomeAssistant) -> None:
    """The terms of its publisher bar warnings made from the data."""
    without = {
        shown.source
        for shown in (*THROUGH_SERVICE, *READ_DIRECTLY)
        if not shown.coordinator_class.supports_alerts
    }
    assert without == {"cz"}


async def test_the_base_coordinator_has_no_extras() -> None:
    assert await StationCoordinator.async_prepare(MagicMock()) is None
    assert await StationCoordinator.async_load_background(MagicMock()) is None
    assert StationCoordinator.extra_sensors(MagicMock()) == []


async def test_a_countrys_own_sensors_are_added() -> None:
    """A country can add sensors that only it has, next to the shared ones."""
    extra = MagicMock(spec=SensorEntity)
    coordinator = MagicMock()
    coordinator.available_sensors = []
    coordinator.main_sensor = None
    coordinator.past_floods = PastFloods()
    coordinator.extra_sensors.return_value = [extra]
    entry = MagicMock()
    entry.runtime_data.coordinators = {"station": coordinator}
    add = MagicMock()
    await sensor.async_setup_entry(MagicMock(), entry, add)
    add.assert_called_once_with([extra])
