"""Which countries a search asks, and which of their stations it finds, by where it is."""

from __future__ import annotations

import pytest

from custom_components.water_levels.country import COUNTRY_PROVIDERS, Found
from custom_components.water_levels.providers import NAMED_PROVIDERS
from custom_components.water_levels.search import found_nearby, reaches

pytestmark = pytest.mark.usefixtures("every_country")


def _circle(latitude: float, longitude: float, radius: float = 15_000) -> dict[str, float]:
    return {"latitude": latitude, "longitude": longitude, "radius": radius}


@pytest.mark.parametrize(
    ("source", "latitude", "longitude"),
    [
        ("us", 38.9, -77.0),
        ("us", 61.2, -149.9),
        ("us", 58.3, -134.4),
        ("us", 21.3, -157.9),
        ("us", 18.4, -66.1),
        ("us", 13.4, 144.8),
        ("fr", 48.9, 2.4),
        ("fr", 42.2, 9.1),
        ("fr", 16.0, -61.7),
        ("fr", 4.9, -52.3),
        ("fr", -20.9, 55.5),
        ("fr", -12.8, 45.2),
    ],
)
def test_a_country_is_asked_wherever_it_has_stations(
    source: str, latitude: float, longitude: float
) -> None:
    assert reaches(COUNTRY_PROVIDERS[source], _circle(latitude, longitude))


def test_a_search_in_ireland_asks_only_the_countries_around_it() -> None:
    assert not reaches(COUNTRY_PROVIDERS["us"], _circle(53.3, -6.3))
    assert not reaches(COUNTRY_PROVIDERS["fr"], _circle(53.3, -6.3))
    # A circle wide enough reaches France
    assert reaches(COUNTRY_PROVIDERS["fr"], _circle(53.3, -6.3, 600_000))


def test_no_country_is_asked_wherever_the_search_is() -> None:
    everywhere = [name for name, provider in NAMED_PROVIDERS.items() if provider.bounds is None]
    assert everywhere == []


@pytest.mark.parametrize("latitude", [0.0, 53.0, 70.0])
def test_a_station_just_inside_the_circle_is_found(latitude: float) -> None:
    """To the north, where a station is passed over by its latitude alone."""
    station = Found("fake", "A1", "Mill Bridge", latitude + 0.0895, 10.0)
    assert found_nearby(_circle(latitude, 10.0, 10_000), set(), [station])
    assert not found_nearby(_circle(latitude, 10.0, 9_000), set(), [station])


def test_a_station_with_no_position_is_passed_over() -> None:
    station = Found("fake", "A1", "Mill Bridge", None, None)
    assert not found_nearby(_circle(53.0, -7.0), set(), [station])
