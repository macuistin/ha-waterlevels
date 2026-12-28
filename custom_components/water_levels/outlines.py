"""The outline of a country as an SVG path, and the box around it (pure functions).

An outline is written in tenths of a degree with north up, so every picture can use it as it is.
"""

from __future__ import annotations

from collections.abc import Iterable
import math

type Ring = list[list[float]]
# The coordinates of a GeoJSON MultiPolygon: parts, each a ring around it and then its holes
type Area = list[list[Ring]]
# (south, west, north, east) in degrees
type Box = tuple[float, float, float, float]

TENTHS = 10
# A shorter step than this between two points shows in no picture
SHORTEST_STEP = 1.5
# In tenths of a degree, across: a smaller island only adds weight
SMALLEST_PART = 2.0


def box_of(area: Area) -> Box:
    """The box around an area, as (south, west, north, east)."""
    points = [point for part in area for point in part[0]]
    longitudes = [longitude for longitude, _ in points]
    latitudes = [latitude for _, latitude in points]
    return min(latitudes), min(longitudes), max(latitudes), max(longitudes)


def outline_of(area: Area) -> str:
    """The SVG path of an area, with fewer points and without its smallest islands."""
    rings = [ring for part in area for index, ring in enumerate(part) if index == 0]
    drawn = [path for path in map(_drawn, rings) if path]
    # An area of nothing but small islands is still an area
    return "".join(drawn) or _path(max(rings, key=len))


def _drawn(ring: Ring) -> str:
    longitudes = [longitude for longitude, _ in ring]
    latitudes = [latitude for _, latitude in ring]
    across = max(max(longitudes) - min(longitudes), max(latitudes) - min(latitudes))
    return _path(ring) if across * TENTHS >= SMALLEST_PART else ""


def _path(ring: Ring) -> str:
    points = _thinned((longitude * TENTHS, -latitude * TENTHS) for longitude, latitude in ring)
    return "M" + "L".join(f"{x:.0f},{y:.0f}" for x, y in points) + "Z"


def _thinned(points: Iterable[tuple[float, float]]) -> list[tuple[float, float]]:
    kept: list[tuple[float, float]] = []
    for point in points:
        if not kept or math.dist(point, kept[-1]) >= SHORTEST_STEP:
            kept.append(point)
    return kept
