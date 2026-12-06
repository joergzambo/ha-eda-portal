"""EDA-Portal Energiegemeinschaft für Home Assistant (inoffiziell, nur lesend)."""

from __future__ import annotations

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_EMAIL, CONF_PASSWORD, Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .api import EdaClient
from .coordinator import EdaCoordinator

PLATFORMS = [Platform.SENSOR, Platform.SELECT, Platform.BUTTON, Platform.IMAGE]

type EdaConfigEntry = ConfigEntry[EdaCoordinator]


async def async_setup_entry(hass: HomeAssistant, entry: EdaConfigEntry) -> bool:
    """Eintrag einrichten."""
    client = EdaClient(async_get_clientsession(hass), entry.data[CONF_EMAIL], entry.data[CONF_PASSWORD])
    coordinator = EdaCoordinator(hass, entry, client)
    await coordinator.async_config_entry_first_refresh()
    entry.runtime_data = coordinator
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    entry.async_on_unload(entry.add_update_listener(_async_reload))
    return True


async def async_unload_entry(hass: HomeAssistant, entry: EdaConfigEntry) -> bool:
    """Eintrag entfernen."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)


async def _async_reload(hass: HomeAssistant, entry: EdaConfigEntry) -> None:
    await hass.config_entries.async_reload(entry.entry_id)
