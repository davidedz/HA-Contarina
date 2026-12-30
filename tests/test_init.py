"""Tests for the setup, the sensors and the config flow."""

from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import pytest
from homeassistant.config_entries import SOURCE_USER, ConfigEntryState
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers import issue_registry as ir
from homeassistant.setup import async_setup_component
from pytest_homeassistant_custom_component.common import (
    MockConfigEntry,
    async_fire_time_changed,
)

from custom_components.contarina.api import BASE_URL
from custom_components.contarina.const import DOMAIN

ROME = ZoneInfo("Europe/Rome")
COMUNI = [
    {
        "comune": "Treviso",
        "cancellato": 0,
        "zone": [
            {"id": "3", "zona": "centro storico"},
            {"id": "2", "zona": "fuori mura"},
        ],
    },
    {"comune": "Arcade", "cancellato": 0, "zone": [{"id": "4", "zona": ""}]},
    {"comune": "Arcade", "cancellato": 0, "zone": [{"id": "4", "zona": ""}]},
    {"comune": "Crespano", "cancellato": 1, "zone": [{"id": "9", "zona": ""}]},
    {"comune": "Paderno", "cancellato": 0, "zone": []},
]


def _day(day, types, zone=4, cancelled=0):
    return {
        "ecocalendario_id": zone,
        "giorno": int(day.timestamp()),
        "cancellato": cancelled,
        "svuotamenti": types,
    }


# Across the switch to daylight saving time (2027-03-28).
CALENDAR = [
    _day(datetime(2027, 3, 30, tzinfo=ROME), "1"),
    _day(datetime(2027, 3, 27, tzinfo=ROME), "4,3"),
    _day(datetime(2027, 3, 28, tzinfo=ROME), ""),
    _day(datetime(2027, 3, 29, tzinfo=ROME), "5", cancelled=1),
    _day(datetime(2027, 3, 29, tzinfo=ROME), "2", zone=3),
    _day(datetime(2027, 6, 1, tzinfo=ROME), "2"),
]


@pytest.fixture(autouse=True)
async def _environment(hass, enable_custom_integrations, freezer):
    await hass.config.async_set_time_zone("Europe/Rome")
    freezer.move_to(datetime(2027, 3, 26, 11, 0, tzinfo=ROME))


@pytest.fixture
def api(aioclient_mock):
    aioclient_mock.get(f"{BASE_URL}/comuni", json=COMUNI)
    aioclient_mock.get(f"{BASE_URL}/ecocalendari", json=CALENDAR)
    return aioclient_mock


async def _add_entry(hass, **options):
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Arcade",
        unique_id="4",
        data={"zone_id": "4"},
        options=options,
    )
    entry.add_to_hass(hass)
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry


def _state(hass, key):
    entity_id = er.async_get(hass).async_get_entity_id(
        "sensor", DOMAIN, f"contarina_{key}_4"
    )
    return hass.states.get(entity_id)


async def _move_to(hass, freezer, *args):
    freezer.move_to(datetime(*args, tzinfo=ROME) + timedelta(milliseconds=600))
    async_fire_time_changed(hass)
    await hass.async_block_till_done()


async def test_user_flow(hass, api):
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_USER}
    )
    assert result["type"] is FlowResultType.FORM
    selector = next(
        v for k, v in result["data_schema"].schema.items() if k == "zone_id"
    )
    assert [o["label"] for o in selector.config["options"]] == [
        "Arcade",
        "Treviso - centro storico",
        "Treviso - fuori mura",
    ]
    user_input = {
        "zone_id": "4",
        "reminder_start": "18:00:00",
        "reminder_end": "07:00:00",
    }
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], user_input
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == "Arcade"
    assert result["data"] == {"zone_id": "4"}
    assert result["options"] == {
        "reminder_start": "18:00:00",
        "reminder_end": "07:00:00",
    }

    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_USER}
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], user_input
    )
    assert result["reason"] == "already_configured"


async def test_user_flow_offline(hass, aioclient_mock):
    aioclient_mock.get(f"{BASE_URL}/comuni", exc=TimeoutError)
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_USER}
    )
    assert result["reason"] == "cannot_connect"


async def test_reminder_window(hass, api, freezer):
    await _add_entry(hass)
    assert _state(hass, "svuotamento_di_oggi").state == ""

    await _move_to(hass, freezer, 2027, 3, 26, 12)
    state = _state(hass, "svuotamento_di_oggi")
    assert state.state == "VPL,Umido"
    assert state.attributes["Date"] == "2027-03-27"
    assert state.attributes["types"] == ["vpl", "umido"]
    assert state.attributes["active"] is True
    assert state.attributes["days"] == 1
    assert state.attributes["until"] == "2027-03-27T08:00:00+01:00"

    await _move_to(hass, freezer, 2027, 3, 27, 0)
    assert _state(hass, "svuotamento_di_oggi").attributes["days"] == 0

    await _move_to(hass, freezer, 2027, 3, 27, 8)
    state = _state(hass, "svuotamento_di_oggi")
    assert state.state == ""
    assert state.attributes["active"] is False


async def test_upcoming(hass, api, freezer):
    await _add_entry(hass)
    state = _state(hass, "prossima_raccolta")
    assert state.state == "2027-03-27"
    assert state.attributes["upcoming"] == [
        {"date": "2027-03-27", "days": 1, "types": ["vpl", "umido"]},
        {"date": "2027-03-30", "days": 4, "types": ["secco"]},
    ]
    assert state.attributes["next_by_type"] == {
        "vpl": {"date": "2027-03-27", "days": 1},
        "umido": {"date": "2027-03-27", "days": 1},
        "secco": {"date": "2027-03-30", "days": 4},
        "vegetale": {"date": "2027-06-01", "days": 67},
    }
    await _move_to(hass, freezer, 2027, 3, 27, 8)
    assert _state(hass, "prossima_raccolta").state == "2027-03-30"


async def test_options(hass, api, freezer):
    entry = await _add_entry(hass)
    result = await hass.config_entries.options.async_init(entry.entry_id)
    result = await hass.config_entries.options.async_configure(
        result["flow_id"],
        {"reminder_start": "10:30:00", "reminder_end": "09:00:00"},
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    assert _state(hass, "svuotamento_di_oggi").state == "VPL,Umido"
    await _move_to(hass, freezer, 2027, 3, 27, 8)
    assert _state(hass, "svuotamento_di_oggi").state == "VPL,Umido"
    await _move_to(hass, freezer, 2027, 3, 27, 9)
    assert _state(hass, "svuotamento_di_oggi").state == ""


async def test_offline(hass, api):
    entry = await _add_entry(hass)
    api.clear_requests()
    api.get(f"{BASE_URL}/ecocalendari", status=500)
    await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    assert _state(hass, "prossima_raccolta").state == "2027-03-27"

    await hass.config_entries.async_remove(entry.entry_id)
    await hass.async_block_till_done()
    entry = await _add_entry(hass)
    assert entry.state is ConfigEntryState.SETUP_RETRY


async def _setup_yaml(hass, zone_id):
    config = {
        "sensor": {
            "platform": DOMAIN,
            "zone_id": zone_id,
            "name": "Svuotamenti",
            "api_url": "https://example.com",
        }
    }
    assert await async_setup_component(hass, "sensor", config)
    await hass.async_block_till_done()


async def test_yaml_import(hass, api):
    # Entity registered by version 1.
    er.async_get(hass).async_get_or_create(
        "sensor",
        DOMAIN,
        "contarina_svuotamento_di_oggi_4",
        suggested_object_id="svuotamento_di_oggi",
    )
    await _setup_yaml(hass, 4)
    [entry] = hass.config_entries.async_entries(DOMAIN)
    assert entry.title == "Arcade"
    assert ir.async_get(hass).async_get_issue(DOMAIN, "deprecated_yaml_4")
    assert hass.states.get("sensor.svuotamento_di_oggi").attributes["Zone ID"] == "4"


async def test_yaml_import_invalid_zone(hass, api):
    await _setup_yaml(hass, 99)
    assert not hass.config_entries.async_entries(DOMAIN)
    issue = ir.async_get(hass).async_get_issue(DOMAIN, "deprecated_yaml_99")
    assert issue.translation_key == "invalid_yaml_zone"
