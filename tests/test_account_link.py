"""Linking a home to an account of the app, and adding the stations it follows."""

from __future__ import annotations

from typing import Any

from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry
from pytest_homeassistant_custom_component.test_util.aiohttp import AiohttpClientMocker

from custom_components.water_levels.const import IMGW_BASE_URL
from custom_components.water_levels.diagnostics import async_get_config_entry_diagnostics
from custom_components.water_levels.service_api import async_get_service
from custom_components.water_levels.station_limit import async_most_stations
from custom_components.water_levels.stations import stations_of

from .fake_service import FakeService
from .flows import configure
from .service_stations import graiguenamanagh, set_up, shared_entry, stored_station
from .test_poland import station_json

LEVITSTOWN = {"id": "14019", "name": "Levitstown", "lat": 52.45, "lon": -6.95, "sensors": ["level"]}
GRAIGUE = {**LEVITSTOWN, "id": "14029", "name": "Graiguenamanagh", "lat": 52.54}
KEY = "wl_tagtagta.secret"
FOLLOWED = [("opw", "14029"), ("opw", "14019"), ("opw", "99999"), ("nowhere", "1")]


@pytest.fixture
def account(service: FakeService) -> FakeService:
    """An account that follows one station already added, a new one and two unknown ones."""
    service.stations("opw", GRAIGUE, LEVITSTOWN)
    for station in (GRAIGUE, LEVITSTOWN):
        service.series("opw", station["id"], "level", 1.42)
    service.followed = list(FOLLOWED)
    return service


async def _setup(hass: HomeAssistant, **data: Any) -> MockConfigEntry:
    entry = shared_entry(hass, graiguenamanagh())
    if data:
        hass.config_entries.async_update_entry(entry, data={**entry.data, **data})
    await set_up(hass, entry)
    return entry


async def _open(hass: HomeAssistant, entry: MockConfigEntry, step: str) -> Any:
    result = await hass.config_entries.options.async_init(entry.entry_id)
    return await configure(hass, result["flow_id"], {"next_step_id": step})


async def _menu(hass: HomeAssistant, entry: MockConfigEntry) -> list[str]:
    result = await hass.config_entries.options.async_init(entry.entry_id)
    return result["menu_options"]


async def _link(hass: HomeAssistant, entry: MockConfigEntry) -> Any:
    """Type the app's code, and let the entry load again with what the account gives."""
    result = await _open(hass, entry, "link_account")
    result = await configure(hass, result["flow_id"], {"code": "ABCD2345"})
    await hass.async_block_till_done(wait_background_tasks=True)
    return result


def _ticked(result: Any) -> list[str]:
    (field,) = result["data_schema"].schema
    return field.default()


async def test_linking_adds_the_followed_stations(
    hass: HomeAssistant, account: FakeService
) -> None:
    entry = await _setup(hass)
    result = await _open(hass, entry, "link_account")
    assert result["type"] is FlowResultType.FORM

    result = await configure(hass, result["flow_id"], {"code": "ABCD2345"})
    assert result["step_id"] == "copy_stations"
    assert result["description_placeholders"] == {"added": "1", "missing": "2"}
    assert _ticked(result) == ["opw:14019"]
    assert entry.data["account_stations"] == [50, 60]
    assert entry.data["account_key"] == KEY
    assert await async_most_stations(hass, entry) == 60

    result = await configure(hass, result["flow_id"], {"stations": ["opw:14019"]})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done(wait_background_tasks=True)
    assert [each.data["station"] for each in stations_of(entry)] == ["14029", "14019"]
    assert async_get_service(hass).kept_stations == 1
    assert await _menu(hass, entry) == [
        "nearby",
        "name",
        "map",
        "copy_stations",
        "unlink_account",
        "settings",
    ]


async def test_no_more_are_ticked_than_there_is_room_for(
    hass: HomeAssistant, account: FakeService
) -> None:
    account.max_stations = account.linked_stations = 0
    account.max_stations_while_changing = 1
    entry = await _setup(hass)
    account.linked_stations = -9  # while changing: 1
    result = await _link(hass, entry)
    assert _ticked(result) == []


async def test_nothing_ticked_is_refused(hass: HomeAssistant, account: FakeService) -> None:
    entry = await _setup(hass)
    result = await _link(hass, entry)
    result = await configure(hass, result["flow_id"], {"stations": []})
    assert result["step_id"] == "copy_stations"
    assert result["errors"] == {"base": "no_stations_selected"}
    assert _ticked(result) == ["opw:14019"]


@pytest.mark.parametrize(
    ("status", "reason"),
    [
        (404, "code_not_known"),
        (409, "account_full"),
        (429, "too_many_tries"),
        (502, "service_unreachable"),
    ],
)
async def test_a_refused_code_says_why(
    hass: HomeAssistant, account: FakeService, status: int, reason: str
) -> None:
    entry = await _setup(hass)
    account.link_status = status
    result = await _open(hass, entry, "link_account")
    result = await configure(hass, result["flow_id"], {"code": "ABCD2345"})
    assert result["step_id"] == "link_account"
    assert result["errors"] == {"base": reason}
    assert "account_stations" not in entry.data


async def test_linking_with_nothing_to_add(hass: HomeAssistant, account: FakeService) -> None:
    account.followed = [("opw", "14029")]
    entry = await _setup(hass)
    result = await _link(hass, entry)
    assert result["reason"] == "account_linked"
    assert result["description_placeholders"] == {"added": "1", "missing": "0"}

    result = await _open(hass, entry, "copy_stations")
    assert result["reason"] == "nothing_to_copy"


async def test_a_country_that_cannot_be_read(hass: HomeAssistant, account: FakeService) -> None:
    entry = await _setup(hass)
    account.followed = [("ea", "3400TH")]
    result = await _link(hass, entry)
    assert result["reason"] == "account_stations_unread"


async def test_unlinked_in_the_app(hass: HomeAssistant, account: FakeService) -> None:
    account.is_linked = True
    entry = await _setup(hass, account_stations=[50, 60], account_key=KEY)
    account.is_linked = False
    result = await _open(hass, entry, "copy_stations")
    assert result["step_id"] == "link_account"
    assert result["errors"] == {"base": "not_linked"}
    assert "account_stations" not in entry.data


async def test_the_key_goes_with_every_start_and_is_dropped_with_the_link(
    hass: HomeAssistant, account: FakeService
) -> None:
    account.is_linked = True
    entry = await _setup(hass, account_stations=[50, 60], account_key=KEY)
    assert account.shown_keys == [KEY]
    result = await _open(hass, entry, "unlink_account")
    await configure(hass, result["flow_id"], {})
    await hass.async_block_till_done(wait_background_tasks=True)
    assert "account_key" not in entry.data
    assert async_get_service(hass).account_key is None


async def test_a_key_the_service_no_longer_takes_is_dropped(
    hass: HomeAssistant, account: FakeService
) -> None:
    account.is_linked = True
    entry = await _setup(hass, account_stations=[50, 60], account_key="wl_oldoldol.gone")
    assert "account_key" not in entry.data
    assert "account_stations" not in entry.data


async def test_the_key_is_not_in_diagnostics(hass: HomeAssistant, account: FakeService) -> None:
    account.is_linked = True
    entry = await _setup(hass, account_stations=[50, 60], account_key=KEY)
    told = await async_get_config_entry_diagnostics(hass, entry)
    assert KEY not in str(told)


async def test_a_start_asks_the_account_again(hass: HomeAssistant, account: FakeService) -> None:
    account.is_linked = True
    account.linked_stations = 25
    entry = await _setup(hass, account_stations=[50, 60], account_key=KEY)
    assert entry.data["account_stations"] == [25, 35]


async def test_a_start_without_the_service_keeps_what_it_knew(
    hass: HomeAssistant, account: FakeService
) -> None:
    account.link_status = 502
    entry = await _setup(hass, account_stations=[50, 60], account_key=KEY)
    assert entry.data["account_stations"] == [50, 60]
    assert await async_most_stations(hass, entry) == 60


async def test_unlinking(hass: HomeAssistant, account: FakeService) -> None:
    account.is_linked = True
    entry = await _setup(hass, account_stations=[50, 60], account_key=KEY)
    result = await _open(hass, entry, "unlink_account")
    assert result["step_id"] == "unlink_account"
    result = await configure(hass, result["flow_id"], {})
    assert result["reason"] == "account_unlinked"
    assert not account.is_linked
    assert "account_stations" not in entry.data


@pytest.mark.parametrize("step", ["unlink_account", "copy_stations"])
async def test_the_service_down(hass: HomeAssistant, account: FakeService, step: str) -> None:
    account.is_linked = True
    entry = await _setup(hass, account_stations=[50, 60], account_key=KEY)
    account.link_status = 502
    result = await _open(hass, entry, step)
    if step == "unlink_account":
        result = await configure(hass, result["flow_id"], {})
    assert result["reason"] == "service_unreachable"
    assert entry.data["account_stations"] == [50, 60]


@pytest.mark.usefixtures("every_country")
async def test_a_finnish_station_added_by_the_place_that_measures(
    hass: HomeAssistant, service: FakeService
) -> None:
    service.stations("finland", {**LEVITSTOWN, "id": "abc", "level": 7, "flow": 8})
    service.series("finland", "abc", "level", 1.42)
    service.followed = [("finland", "abc")]
    added = stored_station("fi", "8", "Levitstown", service_station="abc")
    entry = shared_entry(hass, added)
    await set_up(hass, entry)
    result = await _link(hass, entry)
    assert result["reason"] == "account_linked"
    assert result["description_placeholders"] == {"added": "1", "missing": "0"}


@pytest.mark.usefixtures("every_country")
async def test_a_polish_station_is_found_by_its_number(
    hass: HomeAssistant, account: FakeService, aioclient_mock: AiohttpClientMocker
) -> None:
    """Poland is read by the integration itself, and the app knows it through the service."""
    aioclient_mock.get(IMGW_BASE_URL, json=[station_json()])
    entry = await _setup(hass)
    account.followed = [("poland", "151140030")]
    result = await _link(hass, entry)
    assert result["step_id"] == "copy_stations"
    assert _ticked(result) == ["imgw:151140030"]
