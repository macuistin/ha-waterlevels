"""How many stations the service reads for one home, and what happens to a home with more."""

from __future__ import annotations

from collections.abc import Iterable
import logging
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback

from .api import WaterlevelError
from .const import CONF_KEPT_STATIONS
from .country import COUNTRY_PROVIDERS, CountryRuntime
from .issues import async_report_too_many_stations
from .service_api import StationLimits, async_get_service
from .service_country import ServiceCountryProvider
from .service_station import ServiceStation

_LOGGER = logging.getLogger(__name__)


def _is_read_by_service(source: str) -> bool:
    provider = COUNTRY_PROVIDERS.get(source)
    # Only the service can have told us of a country that isn't known here yet
    return provider is None or issubclass(provider, ServiceCountryProvider)


def count_read_by_service(sources: Iterable[str]) -> int:
    """How many stations of these countries count towards the limit."""
    return sum(_is_read_by_service(source) for source in sources)


def always_read(limits: StationLimits, kept: int) -> int:
    """How many stations the service reads for a home that had `kept` before the limit."""
    return max(limits.usual, min(kept, limits.kept))


def kept_stations(entry: ConfigEntry[Any] | None) -> int:
    """How many stations the home had before there was a limit."""
    return int(entry.data.get(CONF_KEPT_STATIONS, 0)) if entry else 0


async def async_most_stations(hass: HomeAssistant, entry: ConfigEntry[Any] | None) -> int:
    """How many stations a home may add: more than it keeps, so that one can replace another."""
    limits = await async_get_service(hass).station_limits()
    return max(limits.while_changing, always_read(limits, kept_stations(entry)))


@callback
def async_note_kept_stations(
    hass: HomeAssistant, entry: ConfigEntry[Any], sources: Iterable[str]
) -> None:
    """Note once how many stations a home has that is from before the limit, and tell the client."""
    if CONF_KEPT_STATIONS not in entry.data:
        kept = count_read_by_service(sources)
        hass.config_entries.async_update_entry(entry, data={**entry.data, CONF_KEPT_STATIONS: kept})
    # Before anything is read, as the service would take it for a home of the usual size
    async_get_service(hass).kept_stations = kept_stations(entry)


async def async_apply_station_limit(
    hass: HomeAssistant, entry: ConfigEntry[Any], runtime: CountryRuntime
) -> None:
    """Tell the shared readings what this home may read, and the user when it has more."""
    stations = [
        coordinator
        for coordinator in runtime.coordinators.values()
        if isinstance(coordinator, ServiceStation)
    ]
    if not stations:
        return
    kept = kept_stations(entry)
    client = async_get_service(hass)
    try:
        limits = await client.station_limits()
    except WaterlevelError as err:
        # The service keeps the limit itself, so this only means that no notice is shown
        _LOGGER.debug("The number of stations a home may have is not known: %s", err)
        return
    allowed = always_read(limits, kept)
    stations[0].provider.readings.always_read = allowed
    if len(stations) > allowed:
        late = [coordinator.station_name for coordinator in stations[allowed:]]
        async_report_too_many_stations(hass, entry, late, allowed)
