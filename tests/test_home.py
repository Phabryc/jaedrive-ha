"""Home in the car: exposed entities to the cloud, commands from the car."""

from __future__ import annotations

from datetime import timedelta
from unittest.mock import patch

import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry, async_fire_time_changed, async_mock_service

from homeassistant.config_entries import SOURCE_REAUTH
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.util import dt as dt_util

from custom_components.jaedrive.api import JaeDriveScopeMissing
from custom_components.jaedrive.const import CONF_EXPOSED, CONF_SCOPES, DOMAIN, MAX_EXPOSED, SCOPE_HOME
from custom_components.jaedrive.home import service_for

SCOPES_HOME = ["vehicles:read", "location:read", SCOPE_HOME]


def _entry(config_entry: MockConfigEntry, scopes: list[str], exposed: list[str]) -> MockConfigEntry:
    return MockConfigEntry(
        domain=DOMAIN,
        title=config_entry.title,
        unique_id=config_entry.unique_id,
        data={**config_entry.data, CONF_SCOPES: scopes},
        options={CONF_EXPOSED: exposed},
    )


async def _setup(hass: HomeAssistant, entry: MockConfigEntry) -> None:
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()


def _flush(hass: HomeAssistant, seconds: float = 6) -> None:
    async_fire_time_changed(hass, dt_util.utcnow() + timedelta(seconds=seconds))


@pytest.fixture
def home_states(hass: HomeAssistant) -> None:
    hass.states.async_set("light.garage", "off", {"friendly_name": "Garage light"})
    hass.states.async_set("sensor.power", "120", {"friendly_name": "Power", "unit_of_measurement": "W", "device_class": "power", "secret": "x"})
    hass.states.async_set("cover.gate", "closed", {"friendly_name": "Gate"})
    hass.states.async_set("script.open_gate", "off", {"friendly_name": "Open gate"})


def test_service_table() -> None:
    assert service_for("light.garage", "toggle") == ("light", "toggle")
    assert service_for("input_boolean.away", "turn_on") == ("input_boolean", "turn_on")
    assert service_for("script.open_gate", "press") == ("script", "turn_on")
    assert service_for("scene.evening", "press") == ("scene", "turn_on")
    assert service_for("input_button.ring", "press") == ("input_button", "press")
    assert service_for("cover.gate", "open") == ("cover", "open_cover")
    assert service_for("cover.gate", "close") == ("cover", "close_cover")
    assert service_for("cover.gate", "stop") == ("cover", "stop_cover")
    for op in ("turn_on", "turn_off", "toggle", "press"):
        assert service_for("cover.gate", op) is None
    assert service_for("light.garage", "open") is None
    # Never from the car: locks, alarms, sensors.
    for eid in ("lock.door", "alarm_control_panel.home", "sensor.power"):
        for op in ("turn_on", "turn_off", "toggle", "press", "open", "close", "stop"):
            assert service_for(eid, op) is None
    assert service_for("light.garage", "press") is None


async def test_sends_exposed_list_at_start(hass: HomeAssistant, config_entry, mock_api, home_states) -> None:
    entry = _entry(config_entry, SCOPES_HOME, ["light.garage", "sensor.power", "sensor.missing"])
    await _setup(hass, entry)
    mock_api.put_entities.assert_awaited_once()
    sent = mock_api.put_entities.await_args.args[0]
    assert [e["entityId"] for e in sent] == ["light.garage", "sensor.power", "sensor.missing"]
    power = sent[1]
    # Only the listed fields: no free attributes.
    assert set(power) == {"entityId", "name", "deviceClass", "state", "unit", "changedAt"}
    assert power["name"] == "Power"
    assert power["unit"] == "W"
    assert power["deviceClass"] == "power"
    assert sent[2]["state"] == "unavailable"


async def test_empty_list_is_sent_too(hass: HomeAssistant, config_entry, mock_api) -> None:
    """Nothing exposed any more: the cloud must drop what was there."""
    await _setup(hass, _entry(config_entry, SCOPES_HOME, []))
    mock_api.put_entities.assert_awaited_once_with([])


async def test_no_scope_nothing_sent(hass: HomeAssistant, config_entry, mock_api, home_states) -> None:
    await _setup(hass, _entry(config_entry, ["vehicles:read"], []))
    mock_api.put_entities.assert_not_awaited()
    assert not hass.config_entries.flow.async_progress_by_handler(DOMAIN)


async def test_no_scope_with_entities_asks_permission(hass: HomeAssistant, config_entry, mock_api, home_states) -> None:
    await _setup(hass, _entry(config_entry, ["vehicles:read"], ["light.garage"]))
    mock_api.put_entities.assert_not_awaited()
    flows = hass.config_entries.flow.async_progress_by_handler(DOMAIN)
    assert [f["context"]["source"] for f in flows] == [SOURCE_REAUTH]


async def test_scope_refused_by_cloud_asks_permission(hass: HomeAssistant, config_entry, mock_api, home_states) -> None:
    mock_api.put_entities.side_effect = JaeDriveScopeMissing("no")
    await _setup(hass, _entry(config_entry, SCOPES_HOME, ["light.garage"]))
    flows = hass.config_entries.flow.async_progress_by_handler(DOMAIN)
    assert [f["context"]["source"] for f in flows] == [SOURCE_REAUTH]


async def test_states_only_while_a_car_listens(hass: HomeAssistant, config_entry, mock_api, stream, home_states) -> None:
    await _setup(hass, _entry(config_entry, SCOPES_HOME, ["light.garage", "sensor.power"]))
    mock_api.put_entities.reset_mock()

    # No car: changes stay in the house.
    hass.states.async_set("light.garage", "on", {"friendly_name": "Garage light"})
    await hass.async_block_till_done()
    _flush(hass)
    await hass.async_block_till_done()
    mock_api.patch_entities.assert_not_awaited()

    # A car connects: the whole list again, with fresh states.
    stream.push("home_watch", {"active": True})
    await hass.async_block_till_done()
    mock_api.put_entities.assert_awaited_once()
    assert mock_api.put_entities.await_args.args[0][0]["state"] == "on"

    # Then only the changes, batched; within 5 s of the last send the last value wins.
    _flush(hass, 10)
    await hass.async_block_till_done()
    hass.states.async_set("sensor.power", "130", {"friendly_name": "Power", "unit_of_measurement": "W"})
    with patch("custom_components.jaedrive.home.time.monotonic", return_value=10**9):
        await hass.async_block_till_done()
        _flush(hass, 12)
        await hass.async_block_till_done()
    mock_api.patch_entities.assert_awaited_once()
    batch = mock_api.patch_entities.await_args.args[0]
    assert [(e["entityId"], e["state"]) for e in batch] == [("sensor.power", "130")]

    # The car goes away: nothing more.
    mock_api.patch_entities.reset_mock()
    stream.push("home_watch", {"active": False})
    await hass.async_block_till_done()
    hass.states.async_set("sensor.power", "140", {"friendly_name": "Power", "unit_of_measurement": "W"})
    with patch("custom_components.jaedrive.home.time.monotonic", return_value=10**9 + 100):
        await hass.async_block_till_done()
        _flush(hass, 30)
        await hass.async_block_till_done()
    mock_api.patch_entities.assert_not_awaited()


async def test_throttle_keeps_last_value(hass: HomeAssistant, config_entry, mock_api, stream, home_states) -> None:
    await _setup(hass, _entry(config_entry, SCOPES_HOME, ["sensor.power"]))
    stream.push("home_watch", {"active": True})
    await hass.async_block_till_done()
    # Just sent with the full list: changes within 5 s wait, and only the last one goes.
    hass.states.async_set("sensor.power", "131", {"unit_of_measurement": "W"})
    hass.states.async_set("sensor.power", "132", {"unit_of_measurement": "W"})
    await hass.async_block_till_done()
    _flush(hass, 1.5)
    await hass.async_block_till_done()
    mock_api.patch_entities.assert_not_awaited()
    with patch("custom_components.jaedrive.home.time.monotonic", return_value=10**9):
        _flush(hass, 20)
        await hass.async_block_till_done()
    mock_api.patch_entities.assert_awaited_once()
    assert [e["state"] for e in mock_api.patch_entities.await_args.args[0]] == ["132"]


async def test_command_runs_service_and_reports(hass: HomeAssistant, config_entry, mock_api, stream, home_states) -> None:
    calls = async_mock_service(hass, "light", "toggle")
    script_calls = async_mock_service(hass, "script", "turn_on")
    cover_calls = async_mock_service(hass, "cover", "open_cover")
    await _setup(hass, _entry(config_entry, SCOPES_HOME, ["light.garage", "script.open_gate", "cover.gate"]))

    stream.push("command", {"id": "c1", "entityId": "light.garage", "op": "toggle"})
    await hass.async_block_till_done()
    assert [c.data["entity_id"] for c in calls] == ["light.garage"]
    mock_api.command_result.assert_awaited_with("c1", True, None)

    stream.push("command", {"id": "c2", "entityId": "script.open_gate", "op": "press"})
    await hass.async_block_till_done()
    assert [c.data["entity_id"] for c in script_calls] == ["script.open_gate"]
    mock_api.command_result.assert_awaited_with("c2", True, None)

    stream.push("command", {"id": "c3", "entityId": "cover.gate", "op": "open"})
    await hass.async_block_till_done()
    assert [c.data["entity_id"] for c in cover_calls] == ["cover.gate"]
    mock_api.command_result.assert_awaited_with("c3", True, None)


@pytest.mark.parametrize(
    ("entity_id", "op"),
    [
        ("cover.gate", "turn_on"),  # exposed, but covers only open, close and stop
        ("light.kitchen", "toggle"),  # not exposed
        ("light.garage", "press"),  # wrong op for the domain
    ],
)
async def test_command_refused(hass: HomeAssistant, config_entry, mock_api, stream, home_states, entity_id, op) -> None:
    calls = async_mock_service(hass, "light", "toggle")
    cover_calls = async_mock_service(hass, "cover", "turn_on")
    await _setup(hass, _entry(config_entry, SCOPES_HOME, ["light.garage", "cover.gate"]))
    stream.push("command", {"id": "c9", "entityId": entity_id, "op": op})
    await hass.async_block_till_done()
    assert not calls and not cover_calls
    mock_api.command_result.assert_awaited_once_with("c9", False, "not_allowed")


async def test_options_pick_entities(hass: HomeAssistant, config_entry, mock_api, home_states) -> None:
    entry = _entry(config_entry, SCOPES_HOME, [])
    await _setup(hass, entry)
    mock_api.put_entities.reset_mock()

    result = await hass.config_entries.options.async_init(entry.entry_id)
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "init"
    result = await hass.config_entries.options.async_configure(result["flow_id"], {CONF_EXPOSED: ["light.garage", "script.open_gate"]})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    assert entry.options[CONF_EXPOSED] == ["light.garage", "script.open_gate"]
    # Sent right away, without reloading the integration.
    mock_api.put_entities.assert_awaited_once()
    assert [e["entityId"] for e in mock_api.put_entities.await_args.args[0]] == ["light.garage", "script.open_gate"]
    assert mock_api.get_state.await_count == 1


async def test_options_too_many(hass: HomeAssistant, config_entry, mock_api) -> None:
    entry = _entry(config_entry, SCOPES_HOME, [])
    await _setup(hass, entry)
    many = [f"switch.s{i}" for i in range(MAX_EXPOSED + 1)]
    for eid in many:
        hass.states.async_set(eid, "off")
    result = await hass.config_entries.options.async_init(entry.entry_id)
    result = await hass.config_entries.options.async_configure(result["flow_id"], {CONF_EXPOSED: many})
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {CONF_EXPOSED: "too_many"}


async def test_options_without_scope_explain_permission(hass: HomeAssistant, config_entry, mock_api, home_states) -> None:
    entry = _entry(config_entry, ["vehicles:read"], [])
    await _setup(hass, entry)
    result = await hass.config_entries.options.async_init(entry.entry_id)
    assert result["step_id"] == "permission"
    result = await hass.config_entries.options.async_configure(result["flow_id"], {CONF_EXPOSED: ["light.garage"]})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    flows = hass.config_entries.flow.async_progress_by_handler(DOMAIN)
    assert [f["context"]["source"] for f in flows] == [SOURCE_REAUTH]
