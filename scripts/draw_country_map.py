"""Draw what stands behind the countries in the overview picture of the add flow.

The service gives the outline of every country it reads, so nothing is drawn here for those. This
makes the pale land behind them, and the countries Home Assistant reads by itself. Run it only
when a country of that kind joins or leaves:

    python scripts/draw_country_map.py WORLD.geojson MAP_UNITS.geojson

The files are Natural Earth's `ne_110m_admin_0_countries` and `ne_50m_admin_0_map_units` as
GeoJSON (public domain, naturalearthdata.com). The second one splits Belgium into its regions.
Neither is kept in the repository.
"""

from __future__ import annotations

import json
from pathlib import Path
import sys
from typing import Any

sys.path.insert(0, str(Path(__file__).parent.parent))

from custom_components.water_levels.country_map import BACKDROP_FILE
from custom_components.water_levels.outlines import Area, outline_of
from custom_components.water_levels.providers import OWN_PROVIDERS, SERVICE_COUNTRIES

# Natural Earth's name where it differs from the country's name here
NATURAL_EARTH_NAMES = {"Flanders": "Flemish", "Wallonia": "Walloon"}
# It has no river gauges, and fills a third of the picture
LEFT_OUT = "Antarctica"


def _areas(path: str) -> dict[str, Area]:
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    return {
        feature["properties"]["NAME"]: _area(feature["geometry"]) for feature in data["features"]
    }


def _area(geometry: dict[str, Any]) -> Area:
    coordinates = geometry["coordinates"]
    return coordinates if geometry["type"] == "MultiPolygon" else [coordinates]


def draw(world_path: str, map_units_path: str) -> dict[str, Any]:
    """The land, and each country read directly by its source."""
    world, map_units = _areas(world_path), _areas(map_units_path)
    names = {
        source: NATURAL_EARTH_NAMES.get(provider.country_name, provider.country_name)
        for source, provider in OWN_PROVIDERS.items()
        if source not in SERVICE_COUNTRIES
    }
    return {
        "land": "".join(outline_of(area) for name, area in world.items() if name != LEFT_OUT),
        "read_directly": {source: outline_of(map_units[name]) for source, name in names.items()},
    }


if __name__ == "__main__":
    if len(sys.argv) != 3:
        raise SystemExit(__doc__)
    BACKDROP_FILE.write_text(json.dumps(draw(sys.argv[1], sys.argv[2]), indent=2) + "\n", "utf-8")
    print(f"Wrote {BACKDROP_FILE} ({BACKDROP_FILE.stat().st_size / 1024:.0f} KB)")
