"""Config flow for the Contarina integration."""

from __future__ import annotations

from typing import Any

import voluptuous as vol
from homeassistant.config_entries import (
    ConfigEntry,
    ConfigFlow,
    ConfigFlowResult,
    OptionsFlow,
)
from homeassistant.core import callback
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.selector import (
    SelectOptionDict,
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
    TimeSelector,
)

from .api import ContarinaApiError, async_get_zones
from .const import (
    CONF_REMINDER_END,
    CONF_REMINDER_START,
    CONF_ZONE_ID,
    DEFAULT_REMINDER_END,
    DEFAULT_REMINDER_START,
    DOMAIN,
)


def _reminder_schema(options: dict[str, Any]) -> dict[vol.Marker, Any]:
    """Return the fields that configure the reminder."""
    return {
        vol.Required(
            CONF_REMINDER_START,
            default=options.get(CONF_REMINDER_START, DEFAULT_REMINDER_START),
        ): TimeSelector(),
        vol.Required(
            CONF_REMINDER_END,
            default=options.get(CONF_REMINDER_END, DEFAULT_REMINDER_END),
        ): TimeSelector(),
    }


class ContarinaConfigFlow(ConfigFlow, domain=DOMAIN):
    """Let the user choose the municipality to monitor."""

    VERSION = 1

    def __init__(self) -> None:
        """Initialize the flow."""
        self._zones: dict[str, str] = {}

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> OptionsFlow:
        """Return the options flow."""
        return ContarinaOptionsFlow(config_entry)

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Choose the municipality and the reminder times."""
        if not self._zones:
            try:
                self._zones = await async_get_zones(async_get_clientsession(self.hass))
            except ContarinaApiError:
                return self.async_abort(reason="cannot_connect")

        if user_input is not None:
            return await self._async_create_zone(
                user_input.pop(CONF_ZONE_ID), user_input
            )

        return self.async_show_form(
            step_id="user",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_ZONE_ID): SelectSelector(
                        SelectSelectorConfig(
                            options=[
                                SelectOptionDict(value=zone_id, label=name)
                                for zone_id, name in self._zones.items()
                            ],
                            mode=SelectSelectorMode.DROPDOWN,
                        )
                    ),
                    **_reminder_schema({}),
                }
            ),
        )

    async def async_step_import(self, import_data: dict[str, Any]) -> ConfigFlowResult:
        """Import the deprecated YAML configuration."""
        zone_id = str(import_data[CONF_ZONE_ID])
        # Checked first, so that later restarts do not need the network.
        await self.async_set_unique_id(zone_id)
        self._abort_if_unique_id_configured()
        try:
            self._zones = await async_get_zones(async_get_clientsession(self.hass))
        except ContarinaApiError:
            return self.async_abort(reason="cannot_connect")
        if zone_id not in self._zones:
            return self.async_abort(reason="invalid_zone")
        return await self._async_create_zone(zone_id, {})

    async def _async_create_zone(
        self, zone_id: str, options: dict[str, Any]
    ) -> ConfigFlowResult:
        """Create the entry of a zone."""
        await self.async_set_unique_id(zone_id)
        self._abort_if_unique_id_configured()
        return self.async_create_entry(
            title=self._zones[zone_id],
            data={CONF_ZONE_ID: zone_id},
            options=options,
        )


class ContarinaOptionsFlow(OptionsFlow):
    """Change the reminder times."""

    def __init__(self, entry: ConfigEntry) -> None:
        """Initialize the flow."""
        self._entry = entry

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Choose the reminder times."""
        if user_input is not None:
            return self.async_create_entry(data=user_input)
        return self.async_show_form(
            step_id="init",
            data_schema=vol.Schema(_reminder_schema(dict(self._entry.options))),
        )
