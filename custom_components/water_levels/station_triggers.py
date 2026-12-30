"""What each trigger of a station watches for.

It needs the entity triggers of Home Assistant 2026.10 or later: `trigger.py` does without it on
an older one.
"""

from __future__ import annotations

from typing import ClassVar

from homeassistant.const import CONF_OPTIONS, STATE_OFF, STATE_ON, Platform
from homeassistant.core import HomeAssistant, State
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.automation import DomainSpec
from homeassistant.helpers.trigger import (
    ENTITY_STATE_TRIGGER_SCHEMA_WITH_BEHAVIOR,
    EntityTriggerBase,
    Trigger,
    TriggerConfig,
)
from homeassistant.helpers.trigger.entity_trigger import NotTriggeredReasonReporter
import probatio as vol

from .const import DOMAIN, FLOOD_STAGES

CONF_STAGE = "stage"
CONF_RATE = "rate"
# A stage worth telling of is above the first, which is a river at its usual level
STAGES_TO_REACH = FLOOD_STAGES[1:]


class _StationTrigger(EntityTriggerBase):
    """Fires when one kind of entity comes into the states it watches for, from any other."""

    _domain_specs = {
        Platform.SENSOR: DomainSpec(),
        Platform.BINARY_SENSOR: DomainSpec(),
    }
    # Data Stale is a diagnostic entity, and choosing a station has to find it
    _primary_entities_only = False
    # Its translation key, as the user may give an entity another id and name
    _watched: ClassVar[str]

    def entity_filter(self, entities: set[str]) -> set[str]:
        """Only this kind of entity, among all those of the stations and areas chosen."""
        registry = er.async_get(self._hass)
        return {entity_id for entity_id in entities if self._is_watched(registry, entity_id)}

    def _is_watched(self, registry: er.EntityRegistry, entity_id: str) -> bool:
        entry = registry.async_get(entity_id)
        return (
            entry is not None
            and entry.platform == DOMAIN
            and entry.translation_key == self._watched
        )

    def is_valid_state(
        self, state: State, report_not_triggered: NotTriggeredReasonReporter
    ) -> bool:
        return self._is_met(state)

    def is_valid_transition(self, from_state: State, to_state: State) -> bool:
        return not self._is_met(from_state)

    def _is_met(self, state: State) -> bool:
        raise NotImplementedError


def _when(watched: str, state_to_reach: str) -> type[Trigger]:
    """A trigger for an entity that is on or off."""

    class _BinaryTrigger(_StationTrigger):
        _watched = watched

        def _is_met(self, state: State) -> bool:
            return state.state == state_to_reach

    return _BinaryTrigger


class _FloodStageTrigger(_StationTrigger):
    _watched = "flood_stage"
    _schema = ENTITY_STATE_TRIGGER_SCHEMA_WITH_BEHAVIOR.extend(
        {vol.Required(CONF_OPTIONS): {vol.Required(CONF_STAGE): vol.In(STAGES_TO_REACH)}}
    )

    def __init__(self, hass: HomeAssistant, config: TriggerConfig) -> None:
        super().__init__(hass, config)
        self._stage = FLOOD_STAGES.index(self._options[CONF_STAGE])

    def _is_at_stage(self, state: State) -> bool:
        return FLOOD_STAGES.index(state.state) >= self._stage


class FloodStageReachedTrigger(_FloodStageTrigger):
    """The river came up to a stage, or past it."""

    def _is_met(self, state: State) -> bool:
        return self._is_at_stage(state)


class FellBelowFloodStageTrigger(_FloodStageTrigger):
    """The river went down below a stage it had reached."""

    def _is_met(self, state: State) -> bool:
        return not self._is_at_stage(state)


class RisingFastTrigger(_StationTrigger):
    """The river rises faster than a rate, in metres an hour."""

    _watched = "water_level_trend"
    _schema = ENTITY_STATE_TRIGGER_SCHEMA_WITH_BEHAVIOR.extend(
        {
            vol.Required(CONF_OPTIONS): {
                vol.Required(CONF_RATE): vol.All(vol.Coerce(float), vol.Range(min=0))
            }
        }
    )

    def _is_met(self, state: State) -> bool:
        rate: float = self._options[CONF_RATE]
        return float(state.state) > rate


TRIGGERS: dict[str, type[Trigger]] = {
    "flood_stage_reached": FloodStageReachedTrigger,
    "fell_below_flood_stage": FellBelowFloodStageTrigger,
    "rising_fast": RisingFastTrigger,
    "official_warning_issued": _when("official_warning", STATE_ON),
    "official_warning_ended": _when("official_warning", STATE_OFF),
    "water_became_low": _when("low_water", STATE_ON),
    "station_went_quiet": _when("data_stale", STATE_ON),
}
