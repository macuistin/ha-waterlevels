"""What the entities about a station's official warnings share."""

from __future__ import annotations

from collections.abc import Callable, Iterable
from datetime import datetime
from typing import Any

from homeassistant.core import callback
from homeassistant.helpers.entity import Entity
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .country import CountryConfigEntry
from .entity import WaterlevelEntity
from .issuers import Issuer
from .official_warnings import OfficialWarning, OfficialWarnings, Translation
from .service_station import ServiceStation


class OfficialWarningEntity(WaterlevelEntity):
    """Follows the official warnings of a station, apart from its readings."""

    coordinator: ServiceStation

    def __init__(
        self, station: ServiceStation, warnings: OfficialWarnings, unique_suffix: str
    ) -> None:
        super().__init__(station, unique_suffix)
        self._warnings = warnings

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        self.async_on_remove(self._warnings.async_add_listener(self.async_write_ha_state))

    @property
    def available(self) -> bool:
        """A silent gauge says nothing about the warnings. They are unknown when not checked."""
        return True

    @property
    def attribution(self) -> str | None:
        """The issuer's credit, as the terms of most ask for."""
        return issuer.credit if (issuer := self._issuer) else super().attribution

    @property
    def _issuer(self) -> Issuer | None:
        return self._warnings.issuer(self.coordinator)

    @property
    def _in_force(self) -> list[OfficialWarning] | None:
        return self._warnings.in_force(self.coordinator)

    @property
    def _about_water(self) -> list[OfficialWarning] | None:
        """Those about floods, rain or thunder: an issuer of all weather warns of wind too."""
        if (in_force := self._in_force) is None:
            return None
        return [warning for warning in in_force if warning.is_about_water]

    def _issuer_attributes(self) -> dict[str, Any]:
        if (issuer := self._issuer) is None:
            return {}
        attrs = {"issued_by": issuer.name, "issuer_page": issuer.page, "watches": issuer.watches}
        if issuer.rivers_by:
            attrs["rivers_warned_by"] = issuer.rivers_by
        if issuer.rivers_page:
            attrs["rivers_page"] = issuer.rivers_page
        return attrs


def as_attribute(warning: OfficialWarning) -> dict[str, Any]:
    """A warning as an automation or a card reads it, translated where it could be."""
    told: dict[str, str | datetime | None] = {
        "place": warning.place,
        "issued": warning.issued,
        "confirmed": warning.confirmed,
        "starts": warning.starts,
        "ends": warning.ends,
    }
    return {
        "headline": warning.shown_headline,
        "text": warning.shown_text,
        "grade": warning.grade.value,
        "language": warning.language,
        "covers_station": warning.covers_station,
        "about_water": warning.is_about_water,
        **{name: value for name, value in told.items() if value is not None},
        **_translated(warning.translation),
    }


def _translated(translation: Translation | None) -> dict[str, Any]:
    """Which words are a translation, and into what. Nothing for a warning in its own words."""
    if translation is None:
        return {}
    parts = {"headline": translation.headline, "text": translation.text}
    return {
        "translated": [name for name, words in parts.items() if words],
        "translated_into": translation.language,
    }


@callback
def async_add_warning_entities(
    entry: CountryConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
    make: Callable[[ServiceStation, OfficialWarnings], Entity],
) -> None:
    """Add an entity for each station with an issuer, now or once the service has named one.

    The service describes its countries once a day, so a country can gain an issuer meanwhile.
    """
    warnings = entry.runtime_data.official_warnings
    if warnings is None:
        return
    added: set[str] = set()

    def _new() -> Iterable[Entity]:
        for station in warnings.stations:
            if station.device_key not in added and warnings.issuer(station):
                added.add(station.device_key)
                yield make(station, warnings)

    @callback
    def _async_add_new() -> None:
        if new := list(_new()):
            async_add_entities(new)

    _async_add_new()
    entry.async_on_unload(warnings.async_add_listener(_async_add_new))
