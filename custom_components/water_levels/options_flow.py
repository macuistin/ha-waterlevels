"""The entry's **Configure** dialog: add stations, or change the settings of all of them."""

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

from .add_station import StationRefused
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
)
from .find_station import WAYS_TO_FIND, Form, StationFinder
from .look_up import async_ask_about, merge_sensors
from .search import failure_reason
from .service_country import ServiceCountryProvider
from .stations import async_add_stations, async_store_in_station, stations_of

_LOGGER = logging.getLogger(__name__)


# What the dialog opens with: the ways to find a station to add, then the settings
SETTINGS = "settings"
CHOICES = [*WAYS_TO_FIND, SETTINGS]


class WaterlevelOptionsFlow(config_entries.OptionsFlow):
    """Add stations, or change how often they update and when they count as stale."""

    def __init__(self) -> None:
        self._finder: StationFinder | None = None

    @property
    def _stations(self) -> StationFinder:
        # `hass` is only set once the flow has started
        if self._finder is None:
            self._finder = StationFinder(self.hass)
        return self._finder

    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Choose between a way to find more stations and the settings."""
        if not self._is_shared:
            # An entry an earlier version left takes no stations
            return await self.async_step_settings()
        await self._stations.async_know_countries()
        return self.async_show_menu(step_id="init", menu_options=CHOICES)

    async def async_step_nearby(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        return await self._async_show(await self._stations.async_nearby())

    async def async_step_name(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        return await self._async_show(await self._stations.async_named(user_input))

    async def async_step_map(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        return await self._async_show(await self._stations.async_on_map(user_input))

    async def _async_show(self, form: Form | None) -> ConfigFlowResult:
        """Show a search step again, or the stations once it found some."""
        if form is None:
            return await self.async_step_stations()
        return self.async_show_form(**form.shown())

    async def async_step_stations(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Tick one or more of the stations found, and add them."""
        if user_input is None:
            return self.async_show_form(**self._stations.stations_form().shown())
        try:
            stations = await self._stations.async_read(user_input)
        except StationRefused as refused:
            return self.async_show_form(**self._stations.stations_form(refused).shown())
        async_add_stations(self.hass, self.config_entry, stations)
        # The settings stay as they are. The entry loads again with the new stations
        return self.async_create_entry(data=dict(self.config_entry.options))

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
        stations = stations_of(self.config_entry)
        sources = {station.data[CONF_SOURCE] for station in stations} & COUNTRY_PROVIDERS.keys()
        providers = {
            source: provider
            for source in sources
            if isinstance(provider := make_provider(self.hass, source), ServiceCountryProvider)
        }
        mine = [station for station in stations if station.data[CONF_SOURCE] in providers]
        found: dict[str, Mapping[str, Any]] = {}
        for station, fresh in await async_ask_about(providers, mine):
            if isinstance(fresh, WaterlevelError):
                _LOGGER.warning("Failed to look again at %s: %s", station.title, fresh)
                return failure_reason(fresh)
            found[station.station_id] = fresh or {}
        if len(found) < len(mine):
            # Some gave no answer in time
            return "country_unreachable"
        for station in mine:
            # Saving the options reloads the entry, which picks up any new sensors
            merged = merge_sensors(station.data, found[station.station_id])
            async_store_in_station(self.hass, self.config_entry, station.station_id, merged)
        return None

    def _forget_kept_options(self) -> None:
        """What was just saved is for every station, also those that kept their country's own."""
        for station in stations_of(self.config_entry):
            if CONF_KEPT_OPTIONS in station.data:
                data = {k: v for k, v in station.data.items() if k != CONF_KEPT_OPTIONS}
                async_store_in_station(self.hass, self.config_entry, station.station_id, data)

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

    async def async_step_settings(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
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
            step_id=SETTINGS,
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
