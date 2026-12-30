#!/usr/bin/env python3
"""Write, or check, the list of every country in docs/countries.md.

The list comes from the Water Levels service's own description of what it reads, and from the
countries this integration reads itself. The service gains countries without a release of this
integration, so `.github/workflows/countries.yml` checks the list once a week.

Usage:
    python scripts/list_countries.py           # write the list
    python scripts/list_countries.py --check   # exit 1 when the list is out of date

A satellite source covers part of a continent and says only its outline, so its countries are
those whose land lies in it. Their borders are Natural Earth's (public
domain, naturalearthdata.com). Run it from an environment with requirements_test.txt installed.
"""

from __future__ import annotations

import argparse
from collections.abc import Iterator
import json
from pathlib import Path
import sys
from typing import Any
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from custom_components.water_levels.const import SERVICE_READINGS_URL  # noqa: E402
from custom_components.water_levels.providers import (  # noqa: E402
    READ_DIRECTLY,
    READ_HERE_ALL_THE_SAME,
)

type Json = dict[str, Any]
type Ring = list[list[float]]
type Area = list[list[Ring]]

PAGE = "docs/countries.md"
BEGIN = "<!-- Made by scripts/list_countries.py: don't edit by hand -->"
END = "<!-- End of the list made by scripts/list_countries.py -->"
SOURCES_URL = f"{SERVICE_READINGS_URL}/v2/sources"
COVERAGE_URL = f"{SERVICE_READINGS_URL}/v2/coverage"
BORDERS_URL = (
    "https://raw.githubusercontent.com/nvkelso/natural-earth-vector/v5.1.2/geojson/"
    "ne_50m_admin_0_countries.geojson"
)
USER_AGENT = "water-levels-docs"
TIMEOUT_SECONDS = 60

# ISO 3166 leaves the codes that start with an X to its users. The service gives them to the
# satellite sources, which are of no single country
OF_MANY_COUNTRIES = "X"
SATELLITE = " (satellite)"
# Natural Earth's name where the everyday one is another
EVERYDAY_NAMES = {
    "Czech Republic": "Czechia",
    "People's Republic of China": "China",
    "The Gambia": "Gambia",
    "United States of America": "United States",
}
# Natural Earth's `HOMEPART` of a country itself
A_COUNTRY = 1
# The borders and the outlines are both rough, so a neighbour's edge may lie in an outline.
# Of the countries read, Niger has the least of its land in one: 8%
LEAST_SHARE = 0.06
# Points looked at across a country, and as many from south to north
STEPS = 30


def is_inside(ring: Ring, x: float, y: float) -> bool:
    """Whether a point is in a ring: a line drawn east from it crosses the edge an odd number."""
    crossings = 0
    for (x1, y1), (x2, y2) in zip(ring, ring[1:] + ring[:1], strict=True):
        if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1) + x1:
            crossings += 1
    return crossings % 2 == 1


def box_of(area: Area) -> tuple[float, float, float, float]:
    xs = [x for part in area for x, _ in part[0]]
    ys = [y for part in area for _, y in part[0]]
    return min(xs), min(ys), max(xs), max(ys)


def size_of(part: list[Ring]) -> float:
    west, south, east, north = box_of([part])
    return (east - west) * (north - south)


def has_point(area: Area, x: float, y: float) -> bool:
    return any(
        is_inside(part[0], x, y) and not any(is_inside(hole, x, y) for hole in part[1:])
        for part in area
    )


def points_in(area: Area) -> Iterator[tuple[float, float]]:
    """Points spread evenly over an area."""
    west, south, east, north = box_of(area)
    for column in range(STEPS):
        for row in range(STEPS):
            x = west + (column + 0.5) * (east - west) / STEPS
            y = south + (row + 0.5) * (north - south) / STEPS
            if has_point(area, x, y):
                yield x, y


def share_covered(country: Area, outline: Area) -> float:
    """How much of a country's largest part lies in an outline, from 0 to 1.

    Islands may lie on both sides of the 180th meridian, as Fiji's do, with the world between them.
    """
    mainland = [max(country, key=size_of)]
    west, south, east, north = box_of(mainland)
    near = []
    for part in outline:
        left, bottom, right, top = box_of([part])
        if left <= east and right >= west and bottom <= north and top >= south:
            near.append(part)
    if not near:
        return 0.0
    points = list(points_in(mainland))
    return sum(has_point(near, x, y) for x, y in points) / len(points) if points else 0.0


def area_of(geometry: Json) -> Area:
    coordinates: Any = geometry["coordinates"]
    return coordinates if geometry["type"] == "MultiPolygon" else [coordinates]


def name_of(properties: Json) -> str:
    name = str(properties["NAME_EN"])
    return EVERYDAY_NAMES.get(name, name)


class CountryList:
    """What the service and this integration read, by country."""

    def __init__(self, described: Json, coverage: Json, borders: Json) -> None:
        self._sources: list[Json] = described["sources"]
        self._outlines: dict[str, Area] = {each["code"]: each["area"] for each in coverage["areas"]}
        # The rest are territories far from their country, and land under dispute
        self._borders: list[Json] = [
            each for each in borders["features"] if each["properties"]["HOMEPART"] == A_COUNTRY
        ]
        self._names = {
            each["properties"]["ISO_A2_EH"]: name_of(each["properties"]) for each in self._borders
        }

    def publishers(self) -> dict[str, list[tuple[str, str]]]:
        """Each country with gauges, and there the name and the publisher of each source."""
        found: dict[str, list[tuple[str, str]]] = {}
        for source in self._sources:
            code = source["country"]
            if code.startswith(OF_MANY_COUNTRIES) or source["code"] in READ_HERE_ALL_THE_SAME:
                continue
            country = self._names[code]
            name = source.get("part", source["name"])["en"]
            found.setdefault(country, []).append((name, source["publisher"]))
        for provider in READ_DIRECTLY:
            country = self._names[provider.country_code]
            found.setdefault(country, []).append((provider.country_name, provider.publisher))
        return {country: sorted(found[country]) for country in sorted(found)}

    def seen_by_satellite(self) -> dict[str, list[str]]:
        """Each satellite source by its part of the world, and the countries it covers."""
        return {
            source["name"]["en"].removesuffix(SATELLITE): sorted(
                name_of(each["properties"])
                for each in self._borders
                if share_covered(area_of(each["geometry"]), self._outlines[source["code"]])
                >= LEAST_SHARE
            )
            for source in self._sources
            if source["country"].startswith(OF_MANY_COUNTRIES)
        }


def written(countries: CountryList, page: str) -> str:
    """The list as Markdown, where a name with a section on the page links to it."""

    def linked(name: str) -> str:
        has_section = f"\n## {name}\n" in page
        return f"[{name}](#{name.lower().replace(' ', '-')})" if has_section else name

    publishers, satellite = countries.publishers(), countries.seen_by_satellite()
    more = {name for names in satellite.values() for name in names} - publishers.keys()
    lines = [
        f"**{len(publishers)} countries have gauges**, read from who publishes them:",
        "",
        "| Country | Published by |",
        "| --- | --- |",
    ]
    for country, sources in publishers.items():
        named = [
            publisher if name == country else f"{linked(name)}: {publisher}"
            for name, publisher in sources
        ]
        lines.append(f"| {linked(country)} | {'<br>'.join(named)} |")
    lines += [
        "",
        f"**{len(more)} more countries have levels measured by satellite**, of their large rivers "
        "only. So have the parts of a few countries above that have no gauges here:",
        "",
        *(f"- **{part}:** {', '.join(names)}." for part, names in satellite.items()),
    ]
    return "\n".join(lines)


def with_list(page: str, made: str) -> str:
    """The page with the list between its two marks."""
    before, rest = page.split(BEGIN)
    _, after = rest.split(END)
    return f"{before}{BEGIN}\n\n{made}\n\n{END}{after}"


def read(url: str) -> Json:
    with urlopen(Request(url, headers={"User-Agent": USER_AGENT}), timeout=TIMEOUT_SECONDS) as got:
        document: Json = json.load(got)
    return document


def main(argv: list[str] | None = None, root: Path = ROOT) -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").split("\n\n")[0])
    parser.add_argument("--check", action="store_true", help="check instead of writing")
    args = parser.parse_args(argv)
    path = root / PAGE
    page = path.read_text(encoding="utf-8")
    countries = CountryList(read(SOURCES_URL), read(COVERAGE_URL), read(BORDERS_URL))
    made = with_list(page, written(countries, page))
    if args.check:
        if made != page:
            print(f"{PAGE} is out of date. Run python scripts/list_countries.py", file=sys.stderr)
            return 1
        print(f"{PAGE} lists every country.")
        return 0
    path.write_text(made, encoding="utf-8")
    print(f"Wrote {PAGE}.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
