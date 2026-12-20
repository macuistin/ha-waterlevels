"""Number platform for Water Levels: adjustable flood thresholds."""

from __future__ import annotations

from homeassistant.components.number import NumberMode, RestoreNumber
from homeassistant.const import EntityCategory, UnitOfLength
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .const import LOW_WATER, THRESHOLD_ENTITIES, WATER_LEVEL
from .coordinator import StationCoordinator
from .country import AnyConfigEntry, station_coordinators
from .entity import WaterlevelEntity

# Setting a threshold makes no request, so there is nothing to limit
PARALLEL_UPDATES = 0


async def async_setup_entry(
    hass: HomeAssistant,
    entry: AnyConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    for subentry_id, coordinator in station_coordinators(entry):
        # Only create threshold entities if the station has a water level sensor
        if not coordinator.supports_alerts or WATER_LEVEL not in coordinator.available_sensors:
            continue
        async_add_entities(
            [
                *(
                    WaterlevelThresholdNumber(coordinator, key, threshold_defaults)
                    for key, threshold_defaults in THRESHOLD_ENTITIES.items()
                ),
                LowWaterLevelNumber(coordinator),
            ],
            config_subentry_id=subentry_id,
        )


class WaterlevelThresholdNumber(WaterlevelEntity, RestoreNumber):
    """A number entity for one flood threshold (watch / alert / serious).

    The value is stored in the coordinator so the flood stage sensor can read
    it immediately, and it is also persisted via HA state restore across restarts.
    """

    _attr_native_step = 0.01
    _attr_native_unit_of_measurement = UnitOfLength.METERS
    _attr_mode = NumberMode.BOX
    _attr_entity_category = EntityCategory.CONFIG

    def __init__(
        self,
        coordinator: StationCoordinator,
        threshold_key: str,
        threshold_defaults: dict[str, float],
    ) -> None:
        super().__init__(coordinator, f"{threshold_key}_threshold")
        self._threshold_key = threshold_key
        self._attr_translation_key = f"{threshold_key}_level"
        # OPW's limits are fixed; other sources report levels on other datums
        self._attr_native_min_value, self._attr_native_max_value = coordinator.threshold_limits

    @property
    def available(self) -> bool:
        """A threshold is a local setting, so it stays usable while the station is down."""
        return True

    async def async_added_to_hass(self) -> None:
        """Restore the previous threshold value when HA starts."""
        await super().async_added_to_hass()
        last_data = await self.async_get_last_number_data()
        if last_data is not None and last_data.native_value is not None:
            self.coordinator.set_threshold(self._threshold_key, float(last_data.native_value))

    @property
    def native_value(self) -> float | None:
        return self.coordinator.get_threshold(self._threshold_key)

    @property
    def extra_state_attributes(self) -> dict[str, float]:
        """The level suggested from the station's history, if there is one."""
        if (suggested := (self.coordinator.suggested or {}).get(self._threshold_key)) is None:
            return {}
        return {"suggested_value": suggested}

    async def async_set_native_value(self, value: float) -> None:
        """Update the threshold; the flood entities recalculate from the held reading."""
        self.coordinator.set_threshold(self._threshold_key, value)


class LowWaterLevelNumber(WaterlevelThresholdNumber):
    """The level at or below which Low Water turns on.

    Unlike the flood thresholds it has no fallback value: it starts at the level the
    source publishes for the station, and is unknown (shown empty) when there is none.
    """

    def __init__(self, coordinator: StationCoordinator) -> None:
        super().__init__(coordinator, LOW_WATER, {})

    async def async_added_to_hass(self) -> None:
        """Restore the level the user set before a restart."""
        await WaterlevelEntity.async_added_to_hass(self)
        last_data = await self.async_get_last_number_data()
        if last_data is not None and last_data.native_value is not None:
            self.coordinator.set_low_water(float(last_data.native_value))

    @property
    def native_value(self) -> float | None:
        return self.coordinator.get_low_water()

    @property
    def extra_state_attributes(self) -> dict[str, float]:
        return {}

    async def async_set_native_value(self, value: float) -> None:
        self.coordinator.set_low_water(value)
