"""What the dashboard cards ask of the integration, to find, add and remove stations.

The same searches and checks as setup and **Configure** (`find_station.py`, `add_station.py`),
for admins only, as only they can change the stations there too.
"""

from __future__ import annotations

from typing import Any

from homeassistant.components.websocket_api import async_register_command
from homeassistant.components.websocket_api.connection import ActiveConnection
from homeassistant.components.websocket_api.decorators import (
    async_response,
    require_admin,
    websocket_command,
)
from homeassistant.const import CONF_RADIUS
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.translation import async_get_translations
from homeassistant.util.location import distance

# Home Assistant 2026.10 replaced voluptuous with probatio, which has the same API.
try:
    import probatio as vol
except ImportError:  # pragma: no cover - Home Assistant before 2026.10
    import voluptuous as vol  # type: ignore[no-redef]

from .add_station import StationRefused, async_read_stations, async_shared_entry
from .api import WaterlevelError
from .const import CONF_LATITUDE, CONF_LONGITUDE, CONF_SOURCE, DOMAIN
from .country import COUNTRY_PROVIDERS, Found, async_remove_station, make_provider
from .find_station import NEARBY_REACHES
from .measurements import SENSOR_DESCRIPTIONS
from .name_search import async_search_names, country_options, home_countries
from .search import (
    MapSearch,
    async_configured_ids,
    async_search_map,
    async_sensor_names,
    failure_reason,
    start_location,
    station_unique_id,
)
from .service_api import async_get_service
from .service_catalogue import async_get_catalogue
from .station_limit import always_read, count_read_by_service, kept_stations
from .stations import async_add_stations, stations_of

_PREFIX = f"{DOMAIN}/stations"


def _language(msg: dict[str, Any], hass: HomeAssistant) -> str:
    return str(msg.get("language") or hass.config.language)


async def _async_message(
    hass: HomeAssistant, language: str, reason: str, placeholders: dict[str, str]
) -> str:
    """Why something could not be done, in the words the setup steps use."""
    texts = await async_get_translations(hass, language, "options", {DOMAIN})
    text = texts.get(f"component.{DOMAIN}.options.error.{reason}", reason)
    return text.format(**placeholders)


def _measures(sensors: list[str], names: dict[str, str]) -> list[str]:
    """The names of what a station measures, those we have a name for."""
    keys = (SENSOR_DESCRIPTIONS[key].translation_key for key in sensors)
    return [names[key] for key in keys if key in names]


async def _async_listed(
    hass: HomeAssistant, language: str, found: list[Found]
) -> list[dict[str, Any]]:
    """Stations found, as a card lists them: rivers first, then the closest to home."""
    names = await async_sensor_names(hass, language)
    added = async_configured_ids(hass)
    providers = {source: make_provider(hass, source) for source in {each.country for each in found}}
    listed = []
    for each in found:
        provider = providers[each.country]
        away = distance(hass.config.latitude, hass.config.longitude, each.latitude, each.longitude)
        unique_id = station_unique_id(each.country, each.ref)
        listed.append(
            {
                "country": each.country,
                "ref": each.ref,
                "unique_id": unique_id,
                "device_key": provider.coordinator_class.device_key_of(each.ref),
                "name": each.name or each.ref,
                "river": each.river,
                "latitude": each.latitude,
                "longitude": each.longitude,
                "distance": away,
                "measures": _measures(provider.measured_sensors(each), names),
                "away_from_water": bool(each.away_from_water),
                "added": unique_id in added,
                "counts": bool(count_read_by_service([each.country])),
            }
        )
    return sorted(listed, key=lambda item: (item["away_from_water"], item["distance"] or 0))


async def _async_result(hass: HomeAssistant, language: str, search: MapSearch) -> dict[str, Any]:
    """What a search found, or why it found nothing."""
    result: dict[str, Any] = {
        "stations": await _async_listed(hass, language, list(search.found.values()))
    }
    reason = search.errors.get("base")
    # The other reasons speak of the form's pin, which a card doesn't have
    if reason in ("country_unreachable", "service_full"):
        result["error"] = await _async_message(hass, language, reason, search.placeholders)
    return result


async def _async_count(hass: HomeAssistant) -> tuple[int, int | None]:
    """How many stations count towards the limit, and how many are kept up to date."""
    entry = async_shared_entry(hass)
    stations = stations_of(entry) if entry else []
    count = count_read_by_service(station.data[CONF_SOURCE] for station in stations)
    try:
        limits = await async_get_service(hass).station_limits()
    except WaterlevelError:
        return count, None
    return count, always_read(limits, kept_stations(entry))


@require_admin
@websocket_command({vol.Required("type"): f"{_PREFIX}/options", vol.Optional("language"): str})
@async_response
async def _ws_options(
    hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]
) -> None:
    """What adding opens with: the countries, where home is, and the room left."""
    await async_get_catalogue(hass).async_refresh()
    chosen = set(home_countries(hass))
    count, most = await _async_count(hass)
    connection.send_result(
        msg["id"],
        {
            "countries": [
                {
                    "value": option["value"],
                    "name": option["label"],
                    "chosen": option["value"] in chosen,
                }
                for option in country_options()
            ],
            "home": {
                "latitude": hass.config.latitude,
                "longitude": hass.config.longitude,
            },
            "count": count,
            "most": most,
        },
    )


@require_admin
@websocket_command(
    {
        vol.Required("type"): f"{_PREFIX}/nearby",
        vol.Inclusive("latitude", "centre"): vol.Coerce(float),
        vol.Inclusive("longitude", "centre"): vol.Coerce(float),
        vol.Inclusive("radius", "centre"): vol.All(
            vol.Coerce(float), vol.Range(min=1, max=NEARBY_REACHES[-1])
        ),
        vol.Optional("language"): str,
    }
)
@async_response
async def _ws_nearby(
    hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]
) -> None:
    """The stations in a circle, or around home, looking further until there is a river."""
    await async_get_catalogue(hass).async_refresh()
    providers = [make_provider(hass, source) for source in COUNTRY_PROVIDERS]
    if "radius" in msg:
        circles = [
            {
                CONF_LATITUDE: msg["latitude"],
                CONF_LONGITUDE: msg["longitude"],
                CONF_RADIUS: msg["radius"],
            }
        ]
    else:
        circles = [{**start_location(hass), CONF_RADIUS: reach} for reach in NEARBY_REACHES]
    search = MapSearch()
    for circle in circles:
        search = await async_search_map(hass, providers, circle, include_added=True)
        if any(not each.away_from_water for each in search.found.values()):
            break
    connection.send_result(msg["id"], await _async_result(hass, _language(msg, hass), search))


@require_admin
@websocket_command(
    {
        vol.Required("type"): f"{_PREFIX}/search",
        vol.Required("name"): str,
        vol.Required("countries"): [str],
        vol.Optional("language"): str,
    }
)
@async_response
async def _ws_search(
    hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]
) -> None:
    """The stations with a name, in the countries chosen."""
    language = _language(msg, hass)
    await async_get_catalogue(hass).async_refresh()
    countries = [source for source in msg["countries"] if source in COUNTRY_PROVIDERS]
    if not msg["name"].strip() or not countries:
        message = await _async_message(hass, language, "name_needed", {})
        connection.send_result(msg["id"], {"stations": [], "error": message})
        return
    search = await async_search_names(hass, countries, msg["name"], include_added=True)
    connection.send_result(msg["id"], await _async_result(hass, language, search))


async def _async_add(hass: HomeAssistant, source: str, ref: str) -> None:
    """Read a station and keep it. Raises StationRefused."""
    entry = async_shared_entry(hass)
    if entry is None or source not in COUNTRY_PROVIDERS:
        raise StationRefused("country_unreachable")
    if station_unique_id(source, ref) in async_configured_ids(hass):
        return
    provider = make_provider(hass, source)
    try:
        found = next((each for each in await provider.async_stations() if each.ref == ref), None)
    except WaterlevelError as err:
        raise StationRefused(failure_reason(err)) from err
    if found is None:
        raise StationRefused("station_no_data", station=ref)
    stations = await async_read_stations(hass, {source: provider}, [found])
    # It may have been added elsewhere while it was read
    if station_unique_id(source, ref) not in async_configured_ids(hass):
        async_add_stations(hass, entry, stations)
        _async_reload_if_not_listening(hass, entry.entry_id)


@callback
def _async_reload_if_not_listening(hass: HomeAssistant, entry_id: str) -> None:
    """A loaded entry loads again by itself when its stations change. Another is asked to."""
    entry = hass.config_entries.async_get_entry(entry_id)
    if entry is not None and not entry.update_listeners:
        hass.config_entries.async_schedule_reload(entry_id)


@require_admin
@websocket_command(
    {
        vol.Required("type"): f"{_PREFIX}/add",
        vol.Required("country"): str,
        vol.Required("ref"): str,
        vol.Optional("language"): str,
    }
)
@async_response
async def _ws_add(hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]) -> None:
    """Add one station, after reading it once."""
    result: dict[str, Any] = {}
    try:
        await _async_add(hass, msg["country"], msg["ref"])
    except StationRefused as err:
        result["error"] = await _async_message(
            hass, _language(msg, hass), err.reason, err.placeholders
        )
    result["count"], result["most"] = await _async_count(hass)
    connection.send_result(msg["id"], result)


@require_admin
@websocket_command({vol.Required("type"): f"{_PREFIX}/remove", vol.Required("unique_id"): str})
@async_response
async def _ws_remove(
    hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]
) -> None:
    """Remove a station, to undo adding it."""
    if entry := async_shared_entry(hass):
        for station in stations_of(entry):
            if station.unique_id == msg["unique_id"]:
                async_remove_station(hass, entry, station)
                _async_reload_if_not_listening(hass, entry.entry_id)
    count, most = await _async_count(hass)
    connection.send_result(msg["id"], {"count": count, "most": most})


@callback
def async_register_card_commands(hass: HomeAssistant) -> None:
    """Register what the cards ask."""
    for command in (_ws_options, _ws_nearby, _ws_search, _ws_add, _ws_remove):
        async_register_command(hass, command)
