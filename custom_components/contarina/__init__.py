"""The Contarina integration."""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING

from homeassistant.components.frontend import add_extra_js_url
from homeassistant.components.http import StaticPathConfig
from homeassistant.const import Platform
from homeassistant.helpers import config_validation as cv
from homeassistant.loader import async_get_integration

from .const import DOMAIN
from .coordinator import ContarinaConfigEntry, ContarinaCoordinator, get_store

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant
    from homeassistant.helpers.typing import ConfigType

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)
PLATFORMS = [Platform.SENSOR]
CARDS_URL = f"/{DOMAIN}/contarina-cards.js"


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:  # noqa: ARG001
    """Serve the dashboard cards and load them in the frontend."""
    integration = await async_get_integration(hass, DOMAIN)
    cards_path = Path(__file__).parent / "frontend" / "contarina-cards.js"
    await hass.http.async_register_static_paths(
        [StaticPathConfig(CARDS_URL, str(cards_path), cache_headers=False)]
    )
    add_extra_js_url(hass, f"{CARDS_URL}?v={integration.version}")
    return True


async def async_setup_entry(hass: HomeAssistant, entry: ContarinaConfigEntry) -> bool:
    """Set up a zone."""
    coordinator = ContarinaCoordinator(hass, entry)
    await coordinator.async_config_entry_first_refresh()
    entry.runtime_data = coordinator

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    coordinator.async_schedule_state_changes()
    entry.async_on_unload(entry.add_update_listener(_async_reload_entry))
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ContarinaConfigEntry) -> bool:
    """Unload a zone."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)


async def async_remove_entry(hass: HomeAssistant, entry: ContarinaConfigEntry) -> None:
    """Delete the saved calendar of a removed zone."""
    await get_store(hass, entry.entry_id).async_remove()


async def _async_reload_entry(hass: HomeAssistant, entry: ContarinaConfigEntry) -> None:
    """Apply the new options."""
    await hass.config_entries.async_reload(entry.entry_id)
