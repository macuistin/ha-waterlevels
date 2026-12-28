"""The options flow: settings for every station."""

from __future__ import annotations

from collections.abc import Mapping
import logging
from typing import Any

from homeassistant import config_entries
from homeassistant.config_entries import ConfigFlowResult
from homeassistant.helpers.selector import (
    BooleanSelector,
    NumberSelector,
    NumberSelectorConfig,
    NumberSelectorMode,
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
)

# Home Assistant 2026.10 replaced voluptuous with probatio, which has the same API.
try:
    import probatio as vol
except ImportError:  # pragma: no cover - Home Assistant before 2026.10
    import voluptuous as vol  # type: ignore[no-redef]

from .api import WaterlevelError
from .const import (
    CONF_ALERT_STAGE,
    CONF_KEPT_OPTIONS,
    CONF_REDETECT,
    CONF_SCAN_INTERVAL,
    CONF_SOURCE,
    CONF_STALE_HOURS,
    DEFAULT_ALERT_STAGE,
    FLOOD_STAGES,
    MAX_SCAN_INTERVAL,
    SOURCE_OPW,
)
from .coordinator import StationCoordinator
from .country import (
    COUNTRY_PROVIDERS,
    is_shared_entry,
    make_provider,
    merge_sensors,
    station_subentries,
)
from .search import failure_reason
from .service_country import ServiceCountryProvider

_LOGGER = logging.getLogger(__name__)


class WaterlevelOptionsFlow(config_entries.OptionsFlow):
    """Change how often a station updates and when it counts as stale."""

    @property
    def _is_shared(self) -> bool:
        return is_shared_entry(self.config_entry)

    @property
    def _reader(self) -> type[StationCoordinator]:
        """The entry's source, which says its own update intervals and options."""
        if self._is_shared:
            return StationCoordinator
        country = self.config_entry.data.get(CONF_SOURCE, SOURCE_OPW)
        return COUNTRY_PROVIDERS[country].coordinator_class

    async def _async_redetect(self) -> str | None:
        """Look for sensors again on every station the service reads. Returns any error."""
        for subentry in station_subentries(self.config_entry):
            provider = make_provider(self.hass, subentry.data[CONF_SOURCE])
            if not isinstance(provider, ServiceCountryProvider):
                continue
            try:
                fresh = await provider.async_redetect(subentry)
            except WaterlevelError as err:
                _LOGGER.warning("Failed to look again at %s: %s", subentry.title, err)
                return failure_reason(err)
            # Saving the options reloads the entry, which picks up any new sensors
            self.hass.config_entries.async_update_subentry(
                self.config_entry, subentry, data=merge_sensors(subentry.data, fresh or {})
            )
        return None

    def _forget_kept_options(self) -> None:
        """What was just saved is for every station, also those that kept their country's own."""
        for subentry in station_subentries(self.config_entry):
            if CONF_KEPT_OPTIONS in subentry.data:
                data = {k: v for k, v in subentry.data.items() if k != CONF_KEPT_OPTIONS}
                self.hass.config_entries.async_update_subentry(
                    self.config_entry, subentry, data=data
                )

    @staticmethod
    def _alert_stage_field(saved: Mapping[str, Any]) -> dict[vol.Marker, Any]:
        """The Flood Alert stage option, for a country whose terms allow flood alerts."""
        return {
            vol.Required(
                CONF_ALERT_STAGE, default=saved.get(CONF_ALERT_STAGE, DEFAULT_ALERT_STAGE)
            ): SelectSelector(
                SelectSelectorConfig(
                    options=[stage for stage in FLOOD_STAGES if stage != "normal"],
                    translation_key=CONF_ALERT_STAGE,
                    mode=SelectSelectorMode.LIST,
                )
            )
        }

    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            options: dict[str, Any] = {
                CONF_SCAN_INTERVAL: int(user_input[CONF_SCAN_INTERVAL]),
                CONF_STALE_HOURS: int(user_input[CONF_STALE_HOURS]),
            }
            if self._reader.supports_alerts:
                options[CONF_ALERT_STAGE] = user_input.get(CONF_ALERT_STAGE, DEFAULT_ALERT_STAGE)
            if user_input.get(CONF_REDETECT) and (error := await self._async_redetect()):
                errors["base"] = error
            else:
                self._forget_kept_options()
                # Saving reloads the station, which picks up the settings and any new sensors
                return self.async_create_entry(data=options)
        saved = self.config_entry.options
        return self.async_show_form(
            step_id="init",
            data_schema=vol.Schema(
                {
                    vol.Required(
                        CONF_SCAN_INTERVAL,
                        default=saved.get(CONF_SCAN_INTERVAL, self._reader.default_scan_interval),
                    ): NumberSelector(
                        NumberSelectorConfig(
                            min=self._reader.min_scan_interval,
                            max=MAX_SCAN_INTERVAL,
                            step=5,
                            unit_of_measurement="min",
                            mode=NumberSelectorMode.BOX,
                        )
                    ),
                    vol.Required(
                        CONF_STALE_HOURS,
                        default=saved.get(CONF_STALE_HOURS, self._reader.default_stale_hours),
                    ): NumberSelector(
                        NumberSelectorConfig(
                            min=1,
                            max=72,
                            step=1,
                            unit_of_measurement="h",
                            mode=NumberSelectorMode.BOX,
                        )
                    ),
                    **(self._alert_stage_field(saved) if self._reader.supports_alerts else {}),
                    **(
                        {vol.Optional(CONF_REDETECT, default=False): BooleanSelector()}
                        if self._is_shared
                        else {}
                    ),
                }
            ),
            errors=errors,
        )
