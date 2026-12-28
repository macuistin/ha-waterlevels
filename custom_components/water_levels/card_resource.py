"""The dashboard cards: Home Assistant serves them and lists them as a dashboard resource.

The files are in `card/`. A person who keeps their resources in YAML adds the address
themselves, because Home Assistant never writes to that file.
"""

from __future__ import annotations

import asyncio
import logging
from pathlib import Path
from typing import cast

# Not listed in the package's __all__, but the way its documentation shows
from homeassistant.components.http import StaticPathConfig  # type: ignore[attr-defined]
from homeassistant.components.lovelace.const import CONF_RESOURCE_TYPE_WS
from homeassistant.components.lovelace.resources import ResourceStorageCollection
from homeassistant.const import CONF_ID, CONF_URL
from homeassistant.core import HomeAssistant
from homeassistant.loader import async_get_integration
from homeassistant.util.hass_dict import HassKey

from .const import DOMAIN

_LOGGER = logging.getLogger(__name__)

CARD_FOLDER = Path(__file__).parent / "card"
CARD_FILE = "water-levels-cards.js"
CARD_URL_BASE = f"/{DOMAIN}/card"
# Every address of the cards file, whatever its version, for a resource added by an
# earlier version or by hand
LATEST_CARD_URL = f"{CARD_URL_BASE}/latest/{CARD_FILE}"
_LOVELACE = "lovelace"
_LOCK: HassKey[asyncio.Lock] = HassKey(f"{DOMAIN}_card_lock")


async def async_serve_cards(hass: HomeAssistant) -> None:
    """Serve the cards' files.

    The version is in the path, not in a query, so a browser that keeps the files fetches
    every module of a new version and never mixes two. `latest` is for a resource written
    in YAML, which must not have to change with each release.
    """
    folder = str(CARD_FOLDER)
    await hass.http.async_register_static_paths(
        [
            StaticPathConfig(f"{CARD_URL_BASE}/{await _version(hass)}", folder, cache_headers=True),
            StaticPathConfig(f"{CARD_URL_BASE}/latest", folder, cache_headers=False),
        ]
    )


async def async_add_card_resource(hass: HomeAssistant) -> None:
    """List the cards as a dashboard resource, or move the listed one to this version."""
    if (resources := _stored_resources(hass)) is None:
        _LOGGER.debug("Dashboard resources are not kept by Home Assistant; add the cards by hand")
        return
    url = f"{CARD_URL_BASE}/{await _version(hass)}/{CARD_FILE}"
    async with hass.data.setdefault(_LOCK, asyncio.Lock()):
        listed = await _card_resources(resources)
        if not listed:
            await resources.async_create_item({CONF_RESOURCE_TYPE_WS: "module", CONF_URL: url})
        elif listed[0][CONF_URL] != url:
            await resources.async_update_item(listed[0][CONF_ID], {CONF_URL: url})


async def async_remove_card_resource(hass: HomeAssistant) -> None:
    """Take the cards off the dashboard resources."""
    if (resources := _stored_resources(hass)) is None:
        return
    async with hass.data.setdefault(_LOCK, asyncio.Lock()):
        for item in await _card_resources(resources):
            await resources.async_delete_item(item[CONF_ID])


async def _version(hass: HomeAssistant) -> str:
    return str((await async_get_integration(hass, DOMAIN)).version)


def _stored_resources(hass: HomeAssistant) -> ResourceStorageCollection | None:
    """The resources Home Assistant keeps itself, or None where they are in YAML."""
    resources = getattr(hass.data.get(_LOVELACE), "resources", None)
    return resources if isinstance(resources, ResourceStorageCollection) else None


async def _card_resources(resources: ResourceStorageCollection) -> list[dict[str, str]]:
    # Loads the list, which Home Assistant otherwise does when a dashboard first opens
    await resources.async_get_info()
    items = cast(list[dict[str, str]], resources.async_items())
    return [item for item in items if item[CONF_URL].startswith(f"{CARD_URL_BASE}/")]
