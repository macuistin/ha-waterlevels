"""Going through the setup steps, for the tests of any country."""

from __future__ import annotations

from typing import Any

from homeassistant.config_entries import SOURCE_USER
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType, UnknownFlow

from custom_components.water_levels.const import DOMAIN, SUBENTRY_STATION
from custom_components.water_levels.country import COUNTRY_PROVIDERS, is_shared_entry
from custom_components.water_levels.country_map import COUNTRY_MAP_URL


def _manager(hass: HomeAssistant, flow_id: str) -> Any:
    """The flows of first setup, or those of Add station, whichever has this one."""
    try:
        hass.config_entries.flow.async_get(flow_id)
    except UnknownFlow:
        return hass.config_entries.subentries
    return hass.config_entries.flow


async def configure(hass: HomeAssistant, flow_id: str, user_input: dict[str, Any]) -> Any:
    """Answer a step, of first setup or of Add station."""
    return await _manager(hass, flow_id).async_configure(flow_id, user_input)


async def start_menu(hass: HomeAssistant) -> Any:
    """Open first setup, or Add station once there is an entry: the ways to find a station."""
    entry = next(filter(is_shared_entry, hass.config_entries.async_entries(DOMAIN)), None)
    if entry is None:
        result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})
        assert result["description_placeholders"] == {"country_map": COUNTRY_MAP_URL}
    else:
        result = await hass.config_entries.subentries.async_init(
            (entry.entry_id, SUBENTRY_STATION), context={"source": SOURCE_USER}
        )
    assert result["type"] is FlowResultType.MENU
    assert result["step_id"] == "user"
    assert result["menu_options"] == ["nearby", "name", "map"]
    return result


async def choose(hass: HomeAssistant, way: str) -> Any:
    """Open the flow and choose a way to find a station."""
    result = await start_menu(hass)
    return await configure(hass, result["flow_id"], {"next_step_id": way})


async def start_map(hass: HomeAssistant) -> str:
    """Open the flow at the map, and give the flow's id."""
    result = await choose(hass, "map")
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "map"
    return result["flow_id"]


async def start(hass: HomeAssistant, country: str) -> str:
    """Open the map with one country to search, so no other needs an answer from a test."""
    only = COUNTRY_PROVIDERS[country]
    COUNTRY_PROVIDERS.clear()
    COUNTRY_PROVIDERS[country] = only
    return await start_map(hass)


async def search(hass: HomeAssistant, country: str, area: dict[str, Any]) -> Any:
    """Search an area in one country: the stations found, or the map with its error."""
    flow_id = await start(hass, country)
    return await configure(hass, flow_id, area)


def options(result: Any) -> list[dict[str, str]]:
    """The stations a step lists, each with its value and label."""
    assert result["step_id"] == "stations"
    listed: list[dict[str, str]] = result["data_schema"].schema[result["step_id"]].config["options"]
    return listed


def listed(result: Any) -> list[str]:
    """The stations a step lists, each as its country and its own id."""
    return [option["value"] for option in options(result)]


async def pick(hass: HomeAssistant, flow_id: str, *stations: str) -> Any:
    """Add stations from the list."""
    return await configure(hass, flow_id, {"stations": list(stations)})
