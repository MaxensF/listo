"""Config flow for Listo (single instance, mandatory access code)."""

from __future__ import annotations

import secrets

import voluptuous as vol

from homeassistant.config_entries import ConfigFlow, OptionsFlow
from homeassistant.helpers.selector import BooleanSelector

from .const import CONF_API_TOKEN, DOMAIN


def _new_token() -> str:
    """Generate the API access code every device must send."""
    return secrets.token_urlsafe(32)


class ListoConfigFlow(ConfigFlow, domain=DOMAIN):
    """One shared list per Home Assistant instance."""

    VERSION = 1

    async def async_step_user(self, user_input=None):
        """Create the entry; the access code is generated automatically."""
        if self._async_current_entries():
            return self.async_abort(reason="single_instance_allowed")
        if user_input is not None:
            return self.async_create_entry(
                title="Listo", data={CONF_API_TOKEN: _new_token()}
            )
        return self.async_show_form(step_id="user", data_schema=vol.Schema({}))

    @staticmethod
    def async_get_options_flow(config_entry):
        """Let the admin view and regenerate the access code."""
        return ListoOptionsFlow(config_entry)


class ListoOptionsFlow(OptionsFlow):
    """Show the API access code and offer a regenerate switch."""

    def __init__(self, config_entry=None) -> None:
        # Newer HA injects OptionsFlow.config_entry; older versions get it
        # through the constructor — support both.
        self._entry = config_entry

    async def async_step_init(self, user_input=None):
        entry = getattr(self, "config_entry", None) or self._entry
        token = entry.data.get(CONF_API_TOKEN, "")
        if user_input is not None:
            if user_input.get("regenerate"):
                token = _new_token()
                self.hass.config_entries.async_update_entry(
                    entry, data={**entry.data, CONF_API_TOKEN: token}
                )
            return self.async_create_entry(data={})
        return self.async_show_form(
            step_id="init",
            data_schema=vol.Schema(
                {vol.Optional("regenerate", default=False): BooleanSelector()}
            ),
            description_placeholders={"token": token},
        )
