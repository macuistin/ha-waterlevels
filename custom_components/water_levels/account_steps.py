"""The steps of **Configure** that link an account and add the stations it follows."""

from __future__ import annotations

from typing import Any

from homeassistant.config_entries import ConfigFlowResult, OptionsFlow
from homeassistant.const import CONF_CODE
from homeassistant.helpers.selector import TextSelector

# Home Assistant 2026.10 replaced voluptuous with probatio, which has the same API.
try:
    import probatio as vol
except ImportError:  # pragma: no cover - Home Assistant before 2026.10
    import voluptuous as vol  # type: ignore[no-redef]

from .account_stations import Followed, async_find_followed
from .add_station import StationRefused
from .api import WaterlevelError
from .const import CONF_ACCOUNT_STATIONS
from .find_station_steps import FindStationSteps
from .service_api import AccountLink, LinkRefused, async_get_service
from .station_limit import async_note_account_link, async_room_left

STEP_LINK = "link_account"
STEP_COPY = "copy_stations"
STEP_UNLINK = "unlink_account"


class AccountSteps(FindStationSteps, OptionsFlow):
    """Link this home to an account of the Water Levels app, and copy its stations."""

    def _account_choices(self) -> list[str]:
        is_linked = CONF_ACCOUNT_STATIONS in self.config_entry.data
        return [STEP_COPY, STEP_UNLINK] if is_linked else [STEP_LINK]

    async def async_step_link_account(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Type the code the app shows."""
        if user_input is None:
            return self._link_form({})
        try:
            link = await async_get_service(self.hass).link_account(user_input[CONF_CODE])
        except LinkRefused as refused:
            return self._link_form({"base": refused.reason})
        except WaterlevelError:
            return self._link_form({"base": "service_unreachable"})
        async_note_account_link(self.hass, self.config_entry, link)
        return await self._async_offer_followed(link, just_linked=True)

    async def async_step_copy_stations(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Tick the followed stations to add."""
        if user_input is None:
            try:
                link = await async_get_service(self.hass).account_link()
            except WaterlevelError:
                return self.async_abort(reason="service_unreachable")
            async_note_account_link(self.hass, self.config_entry, link)
            if not link.is_linked:
                # The app can unlink a home
                return self._link_form({"base": "not_linked"})
            return await self._async_offer_followed(link, just_linked=False)
        try:
            stations = await self._stations.async_read(user_input)
        except StationRefused as refused:
            form = await self._stations.async_followed_form(refused=refused)
            return self.async_show_form(**form.shown())
        return await self._async_finish(stations)

    async def async_step_unlink_account(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        if user_input is None:
            return self.async_show_form(step_id=STEP_UNLINK, data_schema=vol.Schema({}))
        try:
            await async_get_service(self.hass).unlink_account()
        except WaterlevelError:
            return self.async_abort(reason="service_unreachable")
        async_note_account_link(self.hass, self.config_entry, None)
        return self.async_abort(reason="account_unlinked")

    def _link_form(self, errors: dict[str, str]) -> ConfigFlowResult:
        return self.async_show_form(
            step_id=STEP_LINK,
            data_schema=vol.Schema({vol.Required(CONF_CODE): TextSelector()}),
            errors=errors,
        )

    async def _async_offer_followed(
        self, link: AccountLink, *, just_linked: bool
    ) -> ConfigFlowResult:
        """The followed stations to tick, or why there are none to add."""
        try:
            followed: Followed = await async_find_followed(self.hass, link.followed)
            room = await async_room_left(self.hass, self.config_entry)
        except WaterlevelError:
            return self.async_abort(reason="account_stations_unread")
        counts = {"added": str(followed.added), "missing": str(followed.missing)}
        if not followed.found:
            reason = "account_linked" if just_linked else "nothing_to_copy"
            return self.async_abort(reason=reason, description_placeholders=counts)
        form = await self._stations.async_followed_form(followed.found, room, counts)
        return self.async_show_form(**form.shown())
