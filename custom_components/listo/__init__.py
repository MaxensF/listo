"""Listo — shared household grocery list, 100% hosted on Home Assistant."""

from __future__ import annotations

import logging
import secrets

from homeassistant.components import frontend, persistent_notification
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.storage import Store

from .const import CONF_API_TOKEN, DOMAIN, STORAGE_KEY, STORAGE_VERSION
from .data import ListoData
from .http import async_register_views

_LOGGER = logging.getLogger(__name__)

PLATFORMS = ["todo"]

PANEL_URL = "/api/listo/app/index.html"


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Set up storage, HTTP views, the todo entity and the sidebar panel."""
    # Entries created before the access code became mandatory get one
    # generated now; the admin reads it in the integration options.
    if not entry.data.get(CONF_API_TOKEN):
        token = secrets.token_urlsafe(32)
        hass.config_entries.async_update_entry(
            entry, data={**entry.data, CONF_API_TOKEN: token}
        )
        persistent_notification.async_create(
            hass,
            f"Listo generated an API access code: **{token}**\n\n"
            "Enter it in the app under ⚙ → API access code on each device. "
            "You can view or regenerate it anytime under "
            "Settings → Listo → Configure.",
            title="Listo access code",
            notification_id=f"{DOMAIN}_api_token",
        )

    store = Store(hass, STORAGE_VERSION, STORAGE_KEY)
    data = ListoData(hass, store)
    await data.async_load()

    hass.data.setdefault(DOMAIN, {})
    hass.data[DOMAIN]["data"] = data
    hass.data[DOMAIN]["token"] = entry.data.get(CONF_API_TOKEN) or None

    async_register_views(hass)
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    _register_panel(hass)
    # Reload on entry.data changes (access code regenerated in options).
    entry.async_on_unload(entry.add_update_listener(_async_update_listener))
    return True


async def _async_update_listener(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Reload the entry so the API picks up a regenerated access code."""
    await hass.config_entries.async_reload(entry.entry_id)


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Unload the todo platform and remove the sidebar panel."""
    unload_ok = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unload_ok:
        try:
            frontend.async_remove_panel(hass, DOMAIN)
        except Exception:  # noqa: BLE001 - panel removal is best-effort
            pass
        hass.data.get(DOMAIN, {}).pop("data", None)
        hass.data.get(DOMAIN, {}).pop("token", None)
    return unload_ok


def _register_panel(hass: HomeAssistant) -> None:
    """Add the « Listo » iframe panel to the HA sidebar (best effort)."""
    try:
        frontend.async_register_built_in_panel(
            hass,
            component_name="iframe",
            sidebar_title="Listo",
            sidebar_icon="mdi:cart-outline",
            frontend_url_path=DOMAIN,
            config={"url": PANEL_URL},
            require_admin=False,
        )
    except Exception:  # noqa: BLE001 - older HA versions may differ
        _LOGGER.warning("Could not register the Listo panel")
