"""The dashboard cards are served, and listed as a dashboard resource."""

from http import HTTPStatus
import re

from homeassistant.components.lovelace.resources import ResourceStorageCollection
from homeassistant.core import HomeAssistant
from homeassistant.setup import async_setup_component
import pytest
from pytest_homeassistant_custom_component.typing import ClientSessionGenerator

from custom_components.water_levels.card_resource import (
    CARD_FILE,
    CARD_FOLDER,
    CARD_URL_BASE,
)
from custom_components.water_levels.const import DOMAIN

from .fake_country import country_entry
from .test_metadata import PKG, _load

VERSION = _load(PKG / "manifest.json")["version"]
CARD_URL = f"{CARD_URL_BASE}/{VERSION}/{CARD_FILE}"

pytestmark = pytest.mark.usefixtures("fake_country")


class _Dashboards:
    """What Home Assistant keeps of its dashboards: only the resources matter here."""

    def __init__(self, resources: object) -> None:
        self.resources = resources


@pytest.fixture
def resources(hass: HomeAssistant) -> ResourceStorageCollection:
    """Dashboard resources that Home Assistant keeps, without the whole frontend."""

    class NoDashboard:
        async def async_load(self, _force: bool) -> dict:
            return {}

    kept = ResourceStorageCollection(hass, NoDashboard())  # type: ignore[arg-type]
    hass.data["lovelace"] = _Dashboards(kept)
    return kept


async def _set_up(hass: HomeAssistant) -> None:
    entry = country_entry(hass, "A1")
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()


def _urls(resources: ResourceStorageCollection) -> list[str]:
    return [item["url"] for item in resources.async_items()]


async def test_setup_lists_the_cards_once(
    hass: HomeAssistant, resources: ResourceStorageCollection
) -> None:
    await _set_up(hass)
    assert resources.async_items()[0]["type"] == "module"
    await hass.config_entries.async_reload(hass.config_entries.async_entries(DOMAIN)[0].entry_id)
    assert _urls(resources) == [CARD_URL]


async def test_a_new_version_moves_the_listed_cards(
    hass: HomeAssistant, resources: ResourceStorageCollection
) -> None:
    other = "/local/other-card.js"
    for url in (other, f"{CARD_URL_BASE}/0.1/{CARD_FILE}"):
        await resources.async_create_item({"res_type": "module", "url": url})
    await _set_up(hass)
    assert _urls(resources) == [other, CARD_URL]


async def test_only_the_last_entry_takes_the_cards_away(
    hass: HomeAssistant, resources: ResourceStorageCollection
) -> None:
    await _set_up(hass)
    first = hass.config_entries.async_entries(DOMAIN)[0]
    second = country_entry(hass, "B2")
    await hass.config_entries.async_remove(first.entry_id)
    assert _urls(resources) == [CARD_URL]
    await hass.config_entries.async_remove(second.entry_id)
    assert _urls(resources) == []


async def test_resources_in_yaml_are_left_alone(hass: HomeAssistant) -> None:
    hass.data["lovelace"] = _Dashboards(object())
    await _set_up(hass)
    entry = hass.config_entries.async_entries(DOMAIN)[0]
    assert await hass.config_entries.async_remove(entry.entry_id)


# The second is for a resource written in YAML, so it never changes
@pytest.mark.parametrize("url", [CARD_URL, "/water_levels/card/latest/water-levels-cards.js"])
async def test_the_cards_are_served(
    hass: HomeAssistant, hass_client_no_auth: ClientSessionGenerator, url: str
) -> None:
    assert await async_setup_component(hass, DOMAIN, {})
    client = await hass_client_no_auth()
    answer = await client.get(url)
    assert answer.status == HTTPStatus.OK
    assert "javascript" in answer.headers["Content-Type"]


def test_every_file_a_card_imports_exists() -> None:
    """A browser stops at the first missing module, and then no card shows at all."""
    modules = list(CARD_FOLDER.rglob("*.js"))
    assert CARD_FOLDER / CARD_FILE in modules
    for module in modules:
        text = module.read_text(encoding="utf-8")
        for path in re.findall(r"from '([^']+)'", text):
            assert (module.parent / path).resolve() in modules, f"{module.name}: {path}"
