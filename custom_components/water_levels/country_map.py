"""The overview picture of the areas covered, shown above the map when setup starts.

Home Assistant's map field can't be shaded by country. The picture is drawn when it is asked
for, from the outlines the service gives, so it shows a country the service has just added.
"""

from __future__ import annotations

from dataclasses import dataclass
import json
import math
from pathlib import Path
from typing import Any

from aiohttp import web
from homeassistant.core import HomeAssistant
from homeassistant.helpers.http import HomeAssistantView
from homeassistant.util.hass_dict import HassKey

from .const import DOMAIN
from .outlines import TENTHS
from .service_catalogue import async_get_catalogue

COUNTRY_MAP_URL = f"/{DOMAIN}/countries.svg"
# The land, and the countries the service doesn't read. `scripts/draw_country_map.py` makes it
BACKDROP_FILE = Path(__file__).parent / "static" / "backdrop.json"
_SERVED: HassKey[bool] = HassKey(f"{DOMAIN}_country_map")

PAPER = "#f3f5f7"
SEA = "#ffffff"
LAND = "#d9dee3"
EDGE = "#aeb6bf"
COVERED = "#14506b"
MARGIN = 12


@dataclass(frozen=True)
class Panel:
    """One framed map: a box of degrees, and how many pixels a degree of latitude takes."""

    west: float
    south: float
    east: float
    north: float
    pixels: float

    @property
    def height(self) -> float:
        return (self.north - self.south) * self.pixels

    @property
    def width(self) -> float:
        # A degree of longitude is shorter than one of latitude, by the middle latitude
        squeeze = math.cos(math.radians((self.south + self.north) / 2))
        return (self.east - self.west) * squeeze * self.pixels

    def drawn_at(self, left: float) -> str:
        """The panel with the land and the countries, which the picture defines once."""
        place = f'x="{left:.0f}" y="{MARGIN}" width="{self.width:.0f}" height="{self.height:.0f}"'
        box = (
            f"{self.west * TENTHS:.0f} {-self.north * TENTHS:.0f} "
            f"{(self.east - self.west) * TENTHS:.0f} {(self.north - self.south) * TENTHS:.0f}"
        )
        return (
            f'<rect {place} fill="{SEA}"/>'
            f'<svg {place} viewBox="{box}" preserveAspectRatio="none"><use href="#map"/></svg>'
            f'<rect {place} fill="none" stroke="{EDGE}"/>'
        )


WORLD = Panel(-170, -56, 180, 75, 2)
# The most and the smallest countries are in Europe, so it is drawn again and larger
EUROPE = Panel(-12, 35, 32, 71, 262 / 36)


def draw(backdrop: dict[str, Any], outlines: list[str]) -> str:
    """The picture: the world and Europe, with the areas covered in dark."""
    covered = "".join([*backdrop["read_directly"].values(), *outlines])
    width = MARGIN + WORLD.width + MARGIN + EUROPE.width + MARGIN
    height = MARGIN + WORLD.height + MARGIN
    line = 'vector-effect="non-scaling-stroke" stroke-width="0.5"'
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width:.0f} {height:.0f}">'
        f'<defs><g id="map"><path d="{backdrop["land"]}" fill="{LAND}" stroke="{EDGE}" {line}/>'
        f'<path d="{covered}" fill="{COVERED}" stroke="{PAPER}" {line}/></g></defs>'
        f'<rect width="100%" height="100%" rx="10" fill="{PAPER}"/>'
        f"{WORLD.drawn_at(MARGIN)}{EUROPE.drawn_at(MARGIN + WORLD.width + MARGIN)}</svg>"
    )


class CountryMapView(HomeAssistantView):
    """The picture. An image in a dialog is fetched without the user's token."""

    url = COUNTRY_MAP_URL
    name = f"{DOMAIN}:country_map"
    requires_auth = False

    def __init__(self, hass: HomeAssistant, backdrop: dict[str, Any]) -> None:
        self._hass = hass
        self._backdrop = backdrop

    async def get(self, request: web.Request) -> web.Response:
        countries = async_get_catalogue(self._hass).countries
        return web.Response(
            text=draw(self._backdrop, [country["outline"] for country in countries]),
            content_type="image/svg+xml",
            headers={"Cache-Control": "no-cache"},
        )


async def async_serve_country_map(hass: HomeAssistant) -> str:
    """Serve the picture, once, and give its address for a step's description."""
    if _SERVED not in hass.data:
        hass.data[_SERVED] = True
        text = await hass.async_add_executor_job(BACKDROP_FILE.read_text, "utf-8")
        hass.http.register_view(CountryMapView(hass, json.loads(text)))
    return COUNTRY_MAP_URL
