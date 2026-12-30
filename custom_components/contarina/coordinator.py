"""Data coordinator for the Contarina integration."""

from __future__ import annotations

import logging
from datetime import date, datetime, time, timedelta
from typing import TYPE_CHECKING

from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.event import async_track_time_change
from homeassistant.helpers.storage import Store
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.util import dt as dt_util

from .api import Calendar, ContarinaApiError, async_get_calendar
from .const import (
    CONF_REMINDER_END,
    CONF_REMINDER_START,
    CONF_ZONE_ID,
    DEFAULT_REMINDER_END,
    DEFAULT_REMINDER_START,
    DOMAIN,
)

if TYPE_CHECKING:
    from homeassistant.config_entries import ConfigEntry
    from homeassistant.core import HomeAssistant

_LOGGER = logging.getLogger(__name__)

UPDATE_INTERVAL = timedelta(hours=24)
RETRY_INTERVAL = timedelta(hours=1)

type ContarinaConfigEntry = ConfigEntry[ContarinaCoordinator]


def get_store(hass: HomeAssistant, entry_id: str) -> Store[dict[str, list[str]]]:
    """Return the store holding the last calendar downloaded for an entry."""
    return Store(hass, 1, f"{DOMAIN}.{entry_id}")


class ContarinaCoordinator(DataUpdateCoordinator[Calendar]):
    """Download the calendar and answer questions about it."""

    def __init__(self, hass: HomeAssistant, entry: ContarinaConfigEntry) -> None:
        """Initialize the coordinator."""
        super().__init__(
            hass, _LOGGER, name=entry.title, update_interval=UPDATE_INTERVAL
        )
        self.zone_id: str = entry.data[CONF_ZONE_ID]
        self.reminder_start = time.fromisoformat(
            entry.options.get(CONF_REMINDER_START, DEFAULT_REMINDER_START)
        )
        self.reminder_end = time.fromisoformat(
            entry.options.get(CONF_REMINDER_END, DEFAULT_REMINDER_END)
        )
        self._store = get_store(hass, entry.entry_id)

    async def _async_update_data(self) -> Calendar:
        """Download the calendar, falling back to the last one saved."""
        today = dt_util.now().date()
        saved = {
            day: types
            for key, types in (await self._store.async_load() or {}).items()
            if (day := date.fromisoformat(key)) >= today
        }
        tz = await dt_util.async_get_time_zone("Europe/Rome")
        try:
            calendar = await async_get_calendar(
                async_get_clientsession(self.hass), self.zone_id, tz
            )
        except ContarinaApiError as err:
            self.update_interval = RETRY_INTERVAL
            if not saved:
                raise UpdateFailed(str(err)) from err
            _LOGGER.warning("%s; using the last saved calendar", err)
            return saved

        self.update_interval = UPDATE_INTERVAL
        await self._store.async_save(
            {day.isoformat(): types for day, types in calendar.items()}
        )
        return calendar

    def async_schedule_state_changes(self) -> None:
        """Refresh the entities when the reminder or the day changes."""

        async def _refresh_entities(_now: datetime) -> None:
            self.async_update_listeners()

        times = {time(0), self.reminder_start, self.reminder_end}
        for at in times:
            self.config_entry.async_on_unload(
                async_track_time_change(
                    self.hass, _refresh_entities, at.hour, at.minute, at.second
                )
            )

    def reminder_window(self, day: date) -> tuple[datetime, datetime]:
        """Return when the reminder for a collection day starts and ends."""
        tz = dt_util.get_default_time_zone()
        return (
            datetime.combine(day - timedelta(days=1), self.reminder_start, tz),
            datetime.combine(day, self.reminder_end, tz),
        )

    def upcoming(self) -> Calendar:
        """Return the collections whose reminder has not ended yet."""
        now = dt_util.now()
        return {
            day: types
            for day, types in self.data.items()
            if now < self.reminder_window(day)[1]
        }

    def active_reminder(self) -> tuple[date, list[str]] | None:
        """Return the collection to prepare right now, if any."""
        day, types = next(iter(self.upcoming().items()), (None, []))
        if day is None or dt_util.now() < self.reminder_window(day)[0]:
            return None
        return day, types
