"""scripts/list_countries.py lists every country in the docs, from what the service reads."""

from __future__ import annotations

import importlib.util
from pathlib import Path
import sys
from typing import Any

import pytest

ROOT = Path(__file__).parent.parent
_SPEC = importlib.util.spec_from_file_location(
    "list_countries", ROOT / "scripts" / "list_countries.py"
)
list_countries = importlib.util.module_from_spec(_SPEC)
sys.modules["list_countries"] = list_countries
_SPEC.loader.exec_module(list_countries)

PAGE = (
    f"# Stations\n\n{list_countries.BEGIN}\nold\n{list_countries.END}\n\n"
    "## Ireland\n\n## Flanders\n"
)


def square(west: float, south: float, size: float = 10) -> list[Any]:
    east, north = west + size, south + size
    return [[[west, south], [east, south], [east, north], [west, north], [west, south]]]


def country(name: str, code: str, *parts: list[Any], homepart: int = 1) -> dict[str, Any]:
    return {
        "properties": {"NAME_EN": name, "ISO_A2_EH": code, "HOMEPART": homepart},
        "geometry": {"type": "MultiPolygon", "coordinates": list(parts)},
    }


def source(code: str, country_code: str, name: str, publisher: str, **more: Any) -> dict[str, Any]:
    named = {"code": code, "country": country_code, "name": {"en": name}, "publisher": publisher}
    return {**named, **more}


BORDERS = {
    "features": [
        country("Ireland", "IE", square(0, 0)),
        country("Italy", "IT", square(20, 0)),
        country("Poland", "PL", square(40, 0)),
        country("Belgium", "BE", square(60, 0)),
        # Its islands lie on both sides of the 180th meridian
        country("Fiji", "FJ", square(170, -20, 5), square(-179, -20, 1)),
        country("The Gambia", "GM", square(100, 0)),
        country("Neighbour", "NN", square(110, 0)),
        country("Far Territory", "FT", square(102, 2, 1), homepart=-99),
    ]
}
DESCRIBED = {
    "sources": [
        source("opw", "IE", "Ireland", "Office of Public Works"),
        source("veneto", "IT", "Veneto, Italy", "ARPAV", part={"en": "Veneto"}),
        source("poland", "PL", "Poland", "The service's own reader"),
        source("seen", "XA", "Somewhere (satellite)", "NASA"),
    ]
}
# A little of the neighbour lies in it too, as the outlines are rough
COVERAGE = {"areas": [{"code": "seen", "area": [square(100, 0, 10.4), square(170, -20, 5)]}]}


@pytest.fixture
def countries() -> Any:
    return list_countries.CountryList(DESCRIBED, COVERAGE, BORDERS)


def test_every_publisher_is_under_its_country(countries: Any) -> None:
    assert countries.publishers() == {
        "Belgium": [("Flanders", "Waterinfo.be"), ("Wallonia", "Service public de Wallonie")],
        "Ireland": [("Ireland", "Office of Public Works")],
        "Italy": [("Veneto", "ARPAV")],
        # Read by the integration itself, so named once
        "Poland": [("Poland", "IMGW-PIB")],
    }


def test_a_satellite_covers_the_countries_in_its_outline(countries: Any) -> None:
    assert countries.seen_by_satellite() == {"Somewhere": ["Fiji", "Gambia"]}


def test_a_hole_in_an_outline_is_not_covered() -> None:
    with_a_hole = [square(0, 0)[0], square(0, 0, 5)[0]]
    assert list_countries.share_covered([square(0, 0)], [with_a_hole]) == pytest.approx(0.75)


def test_the_list_links_to_the_sections_of_the_page(countries: Any) -> None:
    made = list_countries.written(countries, PAGE)
    assert "**4 countries have gauges**" in made
    assert "| [Ireland](#ireland) | Office of Public Works |" in made
    assert "| Italy | Veneto: ARPAV |" in made
    assert "[Flanders](#flanders): Waterinfo.be<br>Wallonia: Service public de Wallonie" in made
    assert "**2 more countries have levels measured by satellite**" in made
    assert "- **Somewhere:** Fiji, Gambia." in made


def test_check_fails_until_the_list_is_written(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    answers = {
        list_countries.SOURCES_URL: DESCRIBED,
        list_countries.COVERAGE_URL: COVERAGE,
        list_countries.BORDERS_URL: BORDERS,
    }
    monkeypatch.setattr(list_countries, "read", answers.__getitem__)
    page = tmp_path / list_countries.PAGE
    page.parent.mkdir()
    page.write_text(PAGE, encoding="utf-8")

    assert list_countries.main(["--check"], tmp_path) == 1
    assert page.read_text(encoding="utf-8") == PAGE
    assert list_countries.main([], tmp_path) == 0
    assert "\nold\n" not in page.read_text(encoding="utf-8")
    assert page.read_text(encoding="utf-8").endswith("\n\n## Ireland\n\n## Flanders\n")
    assert list_countries.main(["--check"], tmp_path) == 0
