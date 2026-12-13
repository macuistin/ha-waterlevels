"""The overview picture of the countries covered, shown above the map in the add flow.

Home Assistant's map field can't be shaded by country. `scripts/draw_country_map.py` draws
the picture, and Home Assistant serves it from the integration's own folder.
"""

from __future__ import annotations

from pathlib import Path

from homeassistant.components.http import StaticPathConfig
from homeassistant.core import HomeAssistant
from homeassistant.util.hass_dict import HassKey

from .const import DOMAIN

COUNTRY_MAP_URL = f"/{DOMAIN}/countries.svg"
COUNTRY_MAP_FILE = Path(__file__).parent / "static" / "countries.svg"
_SERVED: HassKey[bool] = HassKey(f"{DOMAIN}_country_map")


async def async_serve_country_map(hass: HomeAssistant) -> str:
    """Serve the picture, once, and give its address for a step's description."""
    if _SERVED not in hass.data:
        hass.data[_SERVED] = True
        await hass.http.async_register_static_paths(
            [StaticPathConfig(COUNTRY_MAP_URL, str(COUNTRY_MAP_FILE), cache_headers=True)]
        )
    return COUNTRY_MAP_URL
