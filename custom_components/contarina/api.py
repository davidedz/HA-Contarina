"""Client for the public Contarina API."""

from __future__ import annotations

import logging
from datetime import date, datetime
from typing import TYPE_CHECKING, Any

import aiohttp

from .const import WASTE_TYPES

if TYPE_CHECKING:
    from datetime import tzinfo

_LOGGER = logging.getLogger(__name__)

BASE_URL = "https://contarina.it/ajax/moduli/appbugfix/api.test"
# The calendar endpoint always returns every zone (a couple of MB).
TIMEOUT = aiohttp.ClientTimeout(total=60)

type Calendar = dict[date, list[str]]


class ContarinaApiError(Exception):
    """Raised when the API is unreachable or returns unexpected data."""


async def _async_get(session: aiohttp.ClientSession, endpoint: str) -> list[Any]:
    """Fetch an endpoint that is expected to return a JSON list."""
    try:
        async with session.get(f"{BASE_URL}/{endpoint}", timeout=TIMEOUT) as response:
            response.raise_for_status()
            data = await response.json(content_type=None)
    except (aiohttp.ClientError, TimeoutError, ValueError) as err:
        msg = f"Error requesting {endpoint}: {err!r}"
        raise ContarinaApiError(msg) from err
    if not isinstance(data, list):
        msg = f"Unexpected response from {endpoint}"
        raise ContarinaApiError(msg)
    return data


async def async_get_zones(session: aiohttp.ClientSession) -> dict[str, str]:
    """Return the available zones as {zone id: name}, sorted by name."""
    zones: dict[str, str] = {}
    try:
        for comune in await _async_get(session, "comuni"):
            if comune["cancellato"]:
                continue
            for zone in comune["zone"]:
                name = comune["comune"]
                if zone["zona"]:
                    name = f"{name} - {zone['zona']}"
                zones[str(zone["id"])] = name
    except (KeyError, TypeError) as err:
        msg = "Unexpected format of the zone list"
        raise ContarinaApiError(msg) from err
    if not zones:
        msg = "The zone list is empty"
        raise ContarinaApiError(msg)
    return dict(sorted(zones.items(), key=lambda item: item[1].casefold()))


async def async_get_calendar(
    session: aiohttp.ClientSession, zone_id: str, tz: tzinfo
) -> Calendar:
    """Return the collections of a zone; days without collections are omitted."""
    calendar: Calendar = {}
    try:
        for item in await _async_get(session, "ecocalendari"):
            if (
                str(item["ecocalendario_id"]) != zone_id
                or item["cancellato"]
                or not item["svuotamenti"]
            ):
                continue
            # "giorno" is midnight, Italian time, of the collection day.
            day = datetime.fromtimestamp(int(item["giorno"]), tz).date()
            types = []
            for code in item["svuotamenti"].split(","):
                if waste_type := WASTE_TYPES.get(code.strip()):
                    types.append(waste_type)
                else:
                    _LOGGER.warning("Unknown collection code %s on %s", code, day)
            if types:
                calendar[day] = types
    except (KeyError, TypeError, ValueError, AttributeError) as err:
        msg = "Unexpected format of the calendar"
        raise ContarinaApiError(msg) from err
    if not calendar:
        msg = f"No collections found for zone {zone_id}"
        raise ContarinaApiError(msg)
    return dict(sorted(calendar.items()))
