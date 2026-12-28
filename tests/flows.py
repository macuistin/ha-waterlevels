"""Going through the setup steps, for the tests of any country."""

from __future__ import annotations

from typing import Any

from homeassistant.config_entries import SOURCE_USER
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType

from custom_components.water_levels.const import DOMAIN
from custom_components.water_levels.country import COUNTRY_PROVIDERS
from custom_components.water_levels.country_map import COUNTRY_MAP_URL


async def start_map(hass: HomeAssistant) -> str:
    """Open setup, which is the map, and give the flow's id."""
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "user"
    assert result["description_placeholders"] == {"country_map": COUNTRY_MAP_URL}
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
    return await hass.config_entries.flow.async_configure(flow_id, area)


def options(result: Any) -> list[dict[str, str]]:
    """The stations a step lists, each with its value and label."""
    assert result["step_id"] in ("stations", "station")
    listed: list[dict[str, str]] = result["data_schema"].schema[result["step_id"]].config["options"]
    return listed


def listed(result: Any) -> list[str]:
    """The stations a step lists, each as its country and its own id."""
    return [option["value"] for option in options(result)]


async def pick(hass: HomeAssistant, flow_id: str, *stations: str) -> Any:
    """Add stations from the list."""
    return await hass.config_entries.flow.async_configure(flow_id, {"stations": list(stations)})
