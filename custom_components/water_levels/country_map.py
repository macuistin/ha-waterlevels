"""The overview picture of the countries covered, shown above the map in the add flow.

Home Assistant's map field can't be shaded by country. `scripts/draw_country_map.py` draws
the picture, and Home Assistant serves it from the integration's own folder.
"""

from __future__ import annotations

from pathlib import Path

from aiohttp import web
from homeassistant.core import HomeAssistant
from homeassistant.helpers.http import HomeAssistantView
from homeassistant.util.hass_dict import HassKey

from .const import DOMAIN

COUNTRY_MAP_URL = f"/{DOMAIN}/countries.svg"
COUNTRY_MAP_FILE = Path(__file__).parent / "static" / "countries.svg"
_SERVED: HassKey[bool] = HassKey(f"{DOMAIN}_country_map")


class CountryMapView(HomeAssistantView):
    """The picture. An image in a dialog is fetched without the user's token."""

    url = COUNTRY_MAP_URL
    name = f"{DOMAIN}:country_map"
    requires_auth = False

    def __init__(self, picture: bytes) -> None:
        self._picture = picture

    async def get(self, request: web.Request) -> web.Response:
        return web.Response(
            body=self._picture,
            content_type="image/svg+xml",
            headers={"Cache-Control": "public, max-age=86400"},
        )


async def async_serve_country_map(hass: HomeAssistant) -> str:
    """Serve the picture, once, and give its address for a step's description."""
    if _SERVED not in hass.data:
        hass.data[_SERVED] = True
        picture = await hass.async_add_executor_job(COUNTRY_MAP_FILE.read_bytes)
        hass.http.register_view(CountryMapView(picture))
    return COUNTRY_MAP_URL
