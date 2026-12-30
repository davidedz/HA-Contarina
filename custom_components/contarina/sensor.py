"""Sensors of the Contarina integration."""

from __future__ import annotations

from datetime import date, timedelta
from typing import TYPE_CHECKING, Any

import voluptuous as vol
from homeassistant.components.sensor import (
    PLATFORM_SCHEMA as SENSOR_PLATFORM_SCHEMA,
)
from homeassistant.components.sensor import SensorDeviceClass, SensorEntity
from homeassistant.config_entries import SOURCE_IMPORT
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.exceptions import PlatformNotReady
from homeassistant.helpers import issue_registry as ir
from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity
from homeassistant.util import dt as dt_util

from .const import CONF_ZONE_ID, DOMAIN, WASTE_LABELS
from .coordinator import ContarinaConfigEntry, ContarinaCoordinator

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant
    from homeassistant.helpers.entity_platform import AddEntitiesCallback
    from homeassistant.helpers.typing import ConfigType, DiscoveryInfoType

# How many days ahead are listed in the attributes of the calendar sensor.
UPCOMING_DAYS = 31

# Deprecated: only used to import the YAML configuration.
PLATFORM_SCHEMA = SENSOR_PLATFORM_SCHEMA.extend(
    {vol.Required(CONF_ZONE_ID): vol.Coerce(int)}, extra=vol.ALLOW_EXTRA
)


async def async_setup_platform(
    hass: HomeAssistant,
    config: ConfigType,
    async_add_entities: AddEntitiesCallback,  # noqa: ARG001
    discovery_info: DiscoveryInfoType | None = None,  # noqa: ARG001
) -> None:
    """Import the deprecated YAML configuration."""
    zone_id = str(config[CONF_ZONE_ID])
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_IMPORT}, data={CONF_ZONE_ID: zone_id}
    )
    if result["type"] is FlowResultType.ABORT and result["reason"] == "cannot_connect":
        msg = "Contarina is unreachable, the YAML import will be retried"
        raise PlatformNotReady(msg)

    invalid = (
        result["type"] is FlowResultType.ABORT and result["reason"] == "invalid_zone"
    )
    ir.async_create_issue(
        hass,
        DOMAIN,
        f"deprecated_yaml_{zone_id}",
        is_fixable=False,
        severity=ir.IssueSeverity.ERROR if invalid else ir.IssueSeverity.WARNING,
        translation_key="invalid_yaml_zone" if invalid else "deprecated_yaml",
        translation_placeholders={"zone_id": zone_id},
    )


async def async_setup_entry(
    hass: HomeAssistant,  # noqa: ARG001
    entry: ContarinaConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up the sensors of a zone."""
    async_add_entities(
        [ReminderSensor(entry.runtime_data), UpcomingSensor(entry.runtime_data)]
    )


class ContarinaSensor(CoordinatorEntity[ContarinaCoordinator], SensorEntity):
    """Base class of the Contarina sensors."""

    _attr_has_entity_name = True

    def __init__(self, coordinator: ContarinaCoordinator) -> None:
        """Initialize the sensor."""
        super().__init__(coordinator)
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, coordinator.zone_id)},
            name=f"Contarina {coordinator.name}",
            manufacturer="Contarina S.p.A.",
            entry_type=DeviceEntryType.SERVICE,
        )


class ReminderSensor(ContarinaSensor):
    """The collection to prepare now; empty when there is nothing to do."""

    _attr_translation_key = "reminder"

    def __init__(self, coordinator: ContarinaCoordinator) -> None:
        """Initialize the sensor."""
        super().__init__(coordinator)
        # Same id of the old YAML sensor, so that its entity is preserved.
        self._attr_unique_id = (
            f"contarina_svuotamento_di_oggi_{self.coordinator.zone_id}"
        )

    @property
    def native_value(self) -> str:
        """Return the names of the waste types to prepare."""
        reminder = self.coordinator.active_reminder()
        return ",".join(WASTE_LABELS[t] for t in reminder[1]) if reminder else ""

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Return the details of the collection."""
        attributes: dict[str, Any] = {
            "Date": "",
            "Zone ID": self.coordinator.zone_id,
            "active": False,
            "types": [],
        }
        if reminder := self.coordinator.active_reminder():
            day, types = reminder
            attributes |= {
                "Date": day.isoformat(),
                "active": True,
                "types": types,
                "days": (day - dt_util.now().date()).days,
                "until": self.coordinator.reminder_window(day)[1].isoformat(),
            }
        return attributes


class UpcomingSensor(ContarinaSensor):
    """The date of the next collection, with the calendar in the attributes."""

    _attr_translation_key = "upcoming"
    _attr_device_class = SensorDeviceClass.DATE
    _unrecorded_attributes = frozenset({"upcoming", "next_by_type"})

    def __init__(self, coordinator: ContarinaCoordinator) -> None:
        """Initialize the sensor."""
        super().__init__(coordinator)
        self._attr_unique_id = f"contarina_prossima_raccolta_{coordinator.zone_id}"

    @property
    def native_value(self) -> date | None:
        """Return the date of the next collection."""
        return next(iter(self.coordinator.upcoming()), None)

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Return the next collections and the next date of each waste type."""
        today = dt_util.now().date()
        upcoming = []
        next_by_type: dict[str, dict[str, Any]] = {}
        for day, types in self.coordinator.upcoming().items():
            when = {"date": day.isoformat(), "days": (day - today).days}
            if day <= today + timedelta(days=UPCOMING_DAYS):
                upcoming.append({**when, "types": types})
            for waste_type in types:
                next_by_type.setdefault(waste_type, when)
        return {"upcoming": upcoming, "next_by_type": next_by_type}
