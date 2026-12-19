"""Draw the overview picture of the countries the integration covers.

Home Assistant's map field can't be shaded by country, so the add flow shows this picture
above it. Run it after adding a country:

    python scripts/draw_country_map.py WORLD.geojson MAP_UNITS.geojson STATES.geojson

The three files are Natural Earth's `ne_110m_admin_0_countries`, `ne_50m_admin_0_map_units`
and `ne_10m_admin_1_states_provinces` as GeoJSON (public domain, naturalearthdata.com). The
second one splits the United Kingdom into England, Scotland, Wales and Northern Ireland, and the
third gives a region of a country, such as Lombardy, from its provinces. None is kept in the
repository.

A covered country is dark and named; the rest are pale and unnamed, so the picture reads
without colour. `tests/test_standards.py` checks every country is named in it.
"""

from __future__ import annotations

from dataclasses import dataclass
import json
import math
from pathlib import Path
import sys
from typing import Any

sys.path.insert(0, str(Path(__file__).parent.parent))

from custom_components.water_levels import providers  # noqa: F401 - registers the countries
from custom_components.water_levels.country import COUNTRY_PROVIDERS

OUTPUT = Path(__file__).parent.parent / "custom_components/water_levels/static/countries.svg"
# Natural Earth's name where it differs from the country's name here
NATURAL_EARTH_NAMES = {
    "United States": "United States of America",
    "Flanders": "Flemish",
    "Wallonia": "Walloon",
    "Lombardy": "Lombardia",
}
# The covered regions that are part of a country, by their `region` in the states file
REGIONS = {"Lombardia"}
# Where each country's name is written: (longitude, latitude, text anchor)
LABELS: dict[str, tuple[float, float, str]] = {
    "Canada": (-105.0, 58.0, "middle"),
    "United States": (-99.0, 39.0, "middle"),
    "Ireland": (-10.6, 52.3, "end"),
    "Scotland": (-7.6, 58.3, "end"),
    "England": (1.9, 56.1, "start"),
    "France": (2.5, 46.6, "middle"),
    "Germany": (10.3, 51.2, "middle"),
    "Poland": (19.3, 52.6, "middle"),
    "Czechia": (15.4, 47.9, "middle"),
    "Luxembourg": (5.6, 50.4, "end"),
    "Lithuania": (20.8, 56.0, "end"),
    "Finland": (26.2, 65.6, "middle"),
    "Netherlands": (4.6, 54.3, "middle"),
    "Sweden": (17.0, 64.3, "middle"),
    "Switzerland": (8.2, 44.7, "middle"),
    "Denmark": (8.6, 58.4, "middle"),
    "Norway": (4.6, 62.6, "end"),
    "Wales": (-7.4, 51.0, "end"),
    "Flanders": (-1.8, 49.1, "end"),
    "Wallonia": (-3.0, 47.6, "end"),
    "Slovenia": (16.9, 45.0, "start"),
    "Lombardy": (10.2, 43.2, "start"),
    "Colombia": (-73.0, 4.0, "middle"),
}
# A dark fill needs a light name on it; a name beside a small country is dark
NAMED_OUTSIDE = {
    "Ireland",
    "Scotland",
    "England",
    "Czechia",
    "Luxembourg",
    "Lithuania",
    "Finland",
    "Netherlands",
    "Switzerland",
    "Denmark",
    "Norway",
    "Wales",
    "Flanders",
    "Wallonia",
    "Slovenia",
    "Lombardy",
}

PAPER = "#f3f5f7"
SEA = "#ffffff"
OTHER = "#d9dee3"
OTHER_EDGE = "#aeb6bf"
COVERED = "#14506b"
INK = "#1c2731"
HEIGHT = 236
TOP = 12
LEGEND_Y = TOP + HEIGHT + 26


@dataclass(frozen=True)
class Panel:
    """One framed map: a box of longitude and latitude drawn at a place in the picture."""

    name: str
    west: float
    south: float
    east: float
    north: float
    left: float

    @property
    def _squeeze(self) -> float:
        # A degree of longitude is shorter than one of latitude, by the middle latitude
        return math.cos(math.radians((self.south + self.north) / 2))

    @property
    def scale(self) -> float:
        return HEIGHT / (self.north - self.south)

    @property
    def width(self) -> float:
        return (self.east - self.west) * self._squeeze * self.scale

    def point(self, longitude: float, latitude: float) -> tuple[float, float]:
        x = self.left + (longitude - self.west) * self._squeeze * self.scale
        return x, TOP + (self.north - latitude) * self.scale

    def path(self, geometry: dict[str, Any]) -> str:
        """The SVG path of a country's rings that touch the panel, thinned to the pixel."""
        polygons = geometry["coordinates"]
        if geometry["type"] == "Polygon":
            polygons = [polygons]
        parts = []
        for polygon in polygons:
            longitudes = [lon for lon, _ in polygon[0]]
            # A ring across the date line would be drawn as a band over the whole map
            if max(longitudes) - min(longitudes) > 180:
                continue
            ring = [self.point(lon, lat) for lon, lat in polygon[0]]
            xs, ys = [x for x, _ in ring], [y for _, y in ring]
            outside = (
                max(xs) < self.left
                or min(xs) > self.left + self.width
                or max(ys) < TOP
                or min(ys) > TOP + HEIGHT
            )
            # An island under a pixel or so only adds weight
            if outside or (max(xs) - min(xs)) * (max(ys) - min(ys)) < 1.5:
                continue
            kept = [ring[0]]
            for x, y in ring[1:]:
                if math.hypot(x - kept[-1][0], y - kept[-1][1]) >= 1.2:
                    kept.append((x, y))
            if len(kept) > 2:
                parts.append("M" + "L".join(f"{x:.1f},{y:.1f}" for x, y in kept) + "Z")
        return "".join(parts)


def _regions(path: str) -> dict[str, dict[str, Any]]:
    """The covered regions as one shape each, put together from their provinces."""
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    shapes: dict[str, dict[str, Any]] = {}
    for feature in data["features"]:
        region = feature["properties"].get("region")
        geometry = feature["geometry"]
        polygons = (
            geometry["coordinates"]
            if geometry["type"] == "MultiPolygon"
            else [geometry["coordinates"]]
        )
        if region in REGIONS:
            shapes.setdefault(region, {"type": "MultiPolygon", "coordinates": []})
            shapes[region]["coordinates"].extend(polygons)
    return shapes


def _features(path: str) -> dict[str, dict[str, Any]]:
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    return {feature["properties"]["NAME"]: feature["geometry"] for feature in data["features"]}


def _panel_svg(panel: Panel, shapes: dict[str, dict[str, Any]], covered: dict[str, str]) -> str:
    """A panel: the sea, every country pale, the covered ones dark and named."""
    box = f'x="{panel.left:.1f}" y="{TOP}" width="{panel.width:.1f}" height="{HEIGHT}"'
    out = [
        f'<clipPath id="{panel.name}"><rect {box} rx="6"/></clipPath>',
        f'<rect {box} rx="6" fill="{SEA}"/>',
        f'<g clip-path="url(#{panel.name})">',
    ]
    theirs = {NATURAL_EARTH_NAMES.get(name, name): name for name in covered}
    pale = "".join(panel.path(shape) for name, shape in shapes.items() if name not in theirs)
    out.append(f'<path d="{pale}" fill="{OTHER}" stroke="{OTHER_EDGE}" stroke-width="0.5"/>')
    labels = []
    for natural_earth, name in theirs.items():
        longitude, latitude, anchor = LABELS[name]
        if not panel.west <= longitude <= panel.east:
            continue
        drawn = panel.path(shapes[natural_earth])
        out.append(
            f'<path d="{drawn}" fill="{COVERED}" stroke="{PAPER}" stroke-width="0.6">'
            f"<title>{name}</title></path>"
        )
        x, y = panel.point(longitude, latitude)
        # A name beside its country gets a pale edge, so it reads over whatever is under it
        look = (
            f'fill="{INK}" stroke="{PAPER}" stroke-width="3" paint-order="stroke"'
            if name in NAMED_OUTSIDE
            else 'fill="#ffffff"'
        )
        labels.append(f'<text x="{x:.1f}" y="{y:.1f}" text-anchor="{anchor}" {look}>{name}</text>')
    out.append("</g>")
    out.extend(labels)
    out.append(f'<rect {box} rx="6" fill="none" stroke="{OTHER_EDGE}"/>')
    return "\n".join(out)


def draw(world_path: str, map_units_path: str, states_path: str) -> str:
    """The whole picture as SVG."""
    covered = {cls.country_name: cls.source for cls in COUNTRY_PROVIDERS.values()}
    missing = set(covered) - set(LABELS)
    if missing:
        raise SystemExit(f"Add a label position in LABELS for: {', '.join(sorted(missing))}")
    america = Panel("america", -170.0, 16.0, -50.0, 74.0, 12.0)
    europe = Panel("europe", -19.0, 41.0, 32.0, 66.5, america.left + america.width + 12)
    # Colombia lies south of the American panel, so it has one of its own
    south = Panel("south", -82.0, -5.0, -66.0, 14.0, europe.left + europe.width + 12)
    width = south.left + south.width + 12
    names = ", ".join(sorted(covered))
    return "\n".join(
        [
            f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width:.0f} {LEGEND_Y + 14}"'
            ' role="img" font-family="system-ui, sans-serif" font-size="11" font-weight="600">',
            f"<title>Countries you can search: {names}</title>",
            f'<rect width="100%" height="100%" rx="10" fill="{PAPER}"/>',
            _panel_svg(america, _features(world_path), covered),
            _panel_svg(europe, _features(map_units_path) | _regions(states_path), covered),
            _panel_svg(south, _features(world_path), covered),
            f'<rect x="14" y="{LEGEND_Y - 10}" width="22" height="12" rx="2" fill="{COVERED}"/>',
            f'<text x="42" y="{LEGEND_Y}" fill="{INK}">Dark and named: you can search it</text>',
            f'<rect x="268" y="{LEGEND_Y - 10}" width="22" height="12" rx="2" fill="{OTHER}"'
            f' stroke="{OTHER_EDGE}"/>',
            f'<text x="296" y="{LEGEND_Y}" fill="{INK}">Pale, no name: not covered</text>',
            "</svg>",
            "",
        ]
    )


if __name__ == "__main__":
    if len(sys.argv) != 4:
        raise SystemExit(__doc__)
    OUTPUT.parent.mkdir(exist_ok=True)
    OUTPUT.write_text(draw(sys.argv[1], sys.argv[2], sys.argv[3]), encoding="utf-8")
    print(f"Wrote {OUTPUT} ({OUTPUT.stat().st_size / 1024:.0f} KB)")
