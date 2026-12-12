"""Setup, entities and updates from the stream."""

from __future__ import annotations

from homeassistant.config_entries import ConfigEntryState
from homeassistant.const import STATE_UNAVAILABLE, STATE_UNKNOWN
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er, issue_registry as ir

from custom_components.jaedrive.api import JaeDriveAuthError
from custom_components.jaedrive.const import DOMAIN, ISSUE_SUBSCRIPTION

from .conftest import SUBSCRIPTION, VEHICLE_ID


async def _setup(hass: HomeAssistant, entry) -> None:
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()


async def test_entities_created(hass: HomeAssistant, config_entry, mock_api) -> None:
    await _setup(hass, config_entry)
    assert config_entry.state is ConfigEntryState.LOADED

    assert hass.states.get("sensor.jaedrive_odometer").state == "12345"
    assert hass.states.get("sensor.jaedrive_battery").state == "61.2"
    assert hass.states.get("sensor.jaedrive_fuel_range").state == "420"
    # 19.5 km/l = 5.13 L/100 km
    consumption = hass.states.get("sensor.jaedrive_last_trip_consumption")
    assert float(consumption.state) == 5.13
    assert consumption.attributes["km_per_liter"] == 19.5
    tracker = hass.states.get("device_tracker.jaedrive_park")
    assert tracker.attributes["latitude"] == 45.46
    assert tracker.attributes["address"] == "Piazza Duomo, Milano"
    assert hass.states.get("binary_sensor.jaedrive_subscription_problem").state == "off"
    # A value this car does not have: no entity.
    assert hass.states.get("sensor.jaedrive_ev_range") is None
    assert hass.states.get("sensor.jaedrive_live_tracking") is None


async def test_stream_updates(hass: HomeAssistant, config_entry, mock_api, stream, vehicle) -> None:
    await _setup(hass, config_entry)

    vehicle["odometerKm"] = 12400
    vehicle["lastTrip"] = {**vehicle["lastTrip"], "id": "trip-2", "km": 55.0}
    stream.push("vehicle", {"vehicle": vehicle})
    stream.push("trip_ended", {"vehicleId": VEHICLE_ID, "trip": vehicle["lastTrip"]})
    await hass.async_block_till_done()

    assert hass.states.get("sensor.jaedrive_odometer").state == "12400"
    event = hass.states.get("event.jaedrive_trip")
    assert event.attributes["event_type"] == "trip_ended"
    assert event.attributes["km"] == 55.0


async def test_subscription_expired(hass: HomeAssistant, config_entry, mock_api, stream) -> None:
    await _setup(hass, config_entry)

    stream.push("subscription", {**SUBSCRIPTION, "active": False, "reason": "expired"})
    await hass.async_block_till_done()

    assert hass.states.get("sensor.jaedrive_odometer").state == STATE_UNAVAILABLE
    assert hass.states.get("binary_sensor.jaedrive_subscription_problem").state == "on"
    assert ir.async_get(hass).async_get_issue(DOMAIN, ISSUE_SUBSCRIPTION) is not None

    stream.push("subscription", SUBSCRIPTION)
    await hass.async_block_till_done()
    assert hass.states.get("sensor.jaedrive_odometer").state == "12345"
    assert ir.async_get(hass).async_get_issue(DOMAIN, ISSUE_SUBSCRIPTION) is None


async def test_revoked_starts_reauth(hass: HomeAssistant, config_entry, mock_api, stream) -> None:
    await _setup(hass, config_entry)
    stream.push("revoked", {})
    await hass.async_block_till_done()
    flows = hass.config_entries.flow.async_progress_by_handler(DOMAIN)
    assert any(f["context"]["source"] == "reauth" for f in flows)


async def test_auth_error_on_setup(hass: HomeAssistant, config_entry, mock_api) -> None:
    mock_api.get_state.side_effect = JaeDriveAuthError("nope")
    config_entry.add_to_hass(hass)
    await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()
    assert config_entry.state is ConfigEntryState.SETUP_ERROR
    flows = hass.config_entries.flow.async_progress_by_handler(DOMAIN)
    assert any(f["context"]["source"] == "reauth" for f in flows)


async def test_entity_ids_do_not_depend_on_language(hass: HomeAssistant, config_entry, mock_api) -> None:
    # In Italian HA would derive "sensor.jaecoo_test_contachilometri": the YAML dashboard would break.
    hass.config.language = "it"
    await _setup(hass, config_entry)
    assert hass.states.get("sensor.jaedrive_odometer").state == "12345"
    assert hass.states.get("sensor.jaedrive_odometer").attributes["friendly_name"] == "Jaecoo test Contachilometri"
    assert hass.states.get("sensor.jaedrive_subscription_expires") is not None


async def test_second_vehicle_gets_suffix(hass: HomeAssistant, config_entry, mock_api, vehicle) -> None:
    other = {**vehicle, "id": "veh-2", "name": "Omoda test", "odometerKm": 500}
    mock_api.get_state.return_value = {"subscription": dict(SUBSCRIPTION), "vehicles": [vehicle, other]}
    await _setup(hass, config_entry)
    assert hass.states.get("sensor.jaedrive_odometer").state == "12345"
    assert hass.states.get("sensor.jaedrive_odometer_2").state == "500"


async def test_migrates_entity_ids_from_0_1_0(hass: HomeAssistant, config_entry, mock_api) -> None:
    # 0.1.0 put the car name in the id: they are renamed at startup, ids changed by hand are not.
    config_entry.add_to_hass(hass)
    registry = er.async_get(hass)
    registry.async_get_or_create(
        "sensor", DOMAIN, f"{VEHICLE_ID}_odometer", config_entry=config_entry,
        suggested_object_id="jaedrive_jaecoo_test_odometer",
    )
    registry.async_get_or_create(
        "sensor", DOMAIN, f"{VEHICLE_ID}_battery", config_entry=config_entry,
        suggested_object_id="batteria_auto",
    )
    assert await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()
    assert registry.async_get_entity_id("sensor", DOMAIN, f"{VEHICLE_ID}_odometer") == "sensor.jaedrive_odometer"
    assert registry.async_get_entity_id("sensor", DOMAIN, f"{VEHICLE_ID}_battery") == "sensor.batteria_auto"
    assert hass.states.get("sensor.jaedrive_odometer").state == "12345"


async def test_last_trip_details_and_manual_trips(hass: HomeAssistant, config_entry, mock_api) -> None:
    await _setup(hass, config_entry)
    assert hass.states.get("sensor.jaedrive_last_trip_start").state == "Home"
    assert hass.states.get("sensor.jaedrive_last_trip_end").state == "Office"
    assert hass.states.get("sensor.jaedrive_last_trip_duration").state == "30"
    assert float(hass.states.get("sensor.jaedrive_last_trip_avg_speed").state) == 56.2
    assert float(hass.states.get("sensor.jaedrive_last_trip_ev_share").state) == 42.0
    # Full hybrid: no plug-in sensors.
    assert hass.states.get("sensor.jaedrive_last_trip_energy") is None
    trip_a = hass.states.get("sensor.jaedrive_trip_a_distance")
    assert float(trip_a.state) == 812.4
    assert trip_a.attributes["label"] == "Trip A"
    assert float(hass.states.get("sensor.jaedrive_trip_a_consumption").state) == 5.08
    # Trip B reset or never started: it exists but has no value.
    assert hass.states.get("sensor.jaedrive_trip_b_distance").state == "unknown"


async def test_live_position_and_custom_labels_update(hass: HomeAssistant, config_entry, mock_api, stream, vehicle) -> None:
    vehicle.update(live=None, tripLabels={"a": "Lavoro", "b": "Spesa"})
    await _setup(hass, config_entry)
    live_id = "sensor.jaedrive_live_tracking"
    assert hass.states.get(live_id).state == STATE_UNKNOWN
    assert hass.states.get("sensor.jaedrive_trip_a_distance").attributes["label"] == "Lavoro"
    assert hass.states.get("sensor.jaedrive_trip_b_distance").attributes["label"] == "Spesa"

    points = [{"t": 1797080000000, "lat": 45.46, "lon": 9.19}]
    stream.push("live", {"vehicleId": VEHICLE_ID, "live": {"running": True, "intervalSec": 2, "points": points}})
    await hass.async_block_till_done()
    live = hass.states.get(live_id)
    assert live.state != STATE_UNKNOWN
    assert live.attributes["points"] == points

    stream.push("vehicle", {"vehicle": {k: v for k, v in vehicle.items() if k != "live"}})
    await hass.async_block_till_done()
    assert hass.states.get(live_id).attributes["points"] == points

    stream.push("state", {"subscription": SUBSCRIPTION, "vehicles": [{**vehicle, "live": None}]})
    await hass.async_block_till_done()
    assert hass.states.get(live_id).state == STATE_UNKNOWN


async def test_cost_sensors_update_after_first_synced_prices(hass: HomeAssistant, config_entry, mock_api, stream, vehicle) -> None:
    await _setup(hass, config_entry)
    assert hass.states.get("sensor.jaedrive_last_trip_cost").state == "unknown"

    trip_cost = {
        "total": 5.2, "currency": "EUR", "fuel": 4, "elec": 1.2,
        "priceFuel": 2, "priceKwh": 0.3, "estimated": "kwh", "partial": False,
    }
    vehicle["lastTrip"] = {**vehicle["lastTrip"], "cost": trip_cost}
    vehicle["tripA"] = {**vehicle["tripA"], "cost": {**trip_cost, "total": 12}}
    vehicle["stats30d"] = {**vehicle["stats30d"], "cost": {
        "total": 50, "currency": "EUR", "partial": True, "excludedTrips": 2,
    }}
    stream.push("vehicle", {"vehicle": vehicle})
    await hass.async_block_till_done()

    last = hass.states.get("sensor.jaedrive_last_trip_cost")
    assert float(last.state) == 5.2
    assert last.attributes["unit_of_measurement"] == "EUR"
    assert last.attributes["electricity_cost"] == 1.2
    assert last.attributes["price_per_kwh"] == 0.3
    assert last.attributes["estimated_price"] == "kwh"
    assert float(hass.states.get("sensor.jaedrive_trip_a_cost").state) == 12
    assert hass.states.get("sensor.jaedrive_trip_b_cost").state == "unknown"
    month = hass.states.get("sensor.jaedrive_cost_30d")
    assert float(month.state) == 50
    assert month.attributes["partial"] is True
    assert month.attributes["excluded_trips"] == 2

    stream.push("vehicle", {"vehicle": {**vehicle, "tripA": None}})
    await hass.async_block_till_done()
    assert hass.states.get("sensor.jaedrive_trip_a_cost").state == "unknown"


async def test_units_from_profile(hass: HomeAssistant, config_entry, mock_api, stream, vehicle) -> None:
    """Consumption and distance units follow the JaeDrive profile."""
    await _setup(hass, config_entry)
    # No units in the profile yet: L/100 km and km as before.
    consumption = hass.states.get("sensor.jaedrive_last_trip_consumption")
    assert consumption.attributes["unit_of_measurement"] == "L/100 km"
    assert hass.states.get("sensor.jaedrive_odometer").attributes["unit_of_measurement"] == "km"

    stream.push("state", {"subscription": SUBSCRIPTION, "units": {"distance": "km", "consumption": "ratio"}, "vehicles": [vehicle]})
    await hass.async_block_till_done()
    consumption = hass.states.get("sensor.jaedrive_last_trip_consumption")
    assert float(consumption.state) == 19.5
    assert consumption.attributes["unit_of_measurement"] == "km/L"
    # km the first time: nothing written in the registry.
    reg = er.async_get(hass).async_get("sensor.jaedrive_odometer")
    assert "unit_of_measurement" not in reg.options.get("sensor", {})

    stream.push("state", {"subscription": SUBSCRIPTION, "units": {"distance": "mi", "consumption": "ratio"}, "vehicles": [vehicle]})
    await hass.async_block_till_done()
    consumption = hass.states.get("sensor.jaedrive_last_trip_consumption")
    # 19.5 km/l = 55.08 mpg (imperial gallon)
    assert float(consumption.state) == 55.08
    assert consumption.attributes["unit_of_measurement"] == "mpg"
    odometer = hass.states.get("sensor.jaedrive_odometer")
    assert odometer.attributes["unit_of_measurement"] == "mi"
    assert round(float(odometer.state)) == 7671
    assert hass.states.get("sensor.jaedrive_last_trip_avg_speed").attributes["unit_of_measurement"] == "mph"

    stream.push("state", {"subscription": SUBSCRIPTION, "units": {"distance": "km", "consumption": "l100"}, "vehicles": [vehicle]})
    await hass.async_block_till_done()
    assert hass.states.get("sensor.jaedrive_odometer").attributes["unit_of_measurement"] == "km"
    consumption = hass.states.get("sensor.jaedrive_last_trip_consumption")
    assert float(consumption.state) == 5.13
    assert consumption.attributes["unit_of_measurement"] == "L/100 km"

    # Miles for distances, but consumption fixed to litres (fuel unit of the profile).
    stream.push(
        "state",
        {"subscription": SUBSCRIPTION, "units": {"distance": "mi", "consumption": "l100", "fuel": "km"}, "vehicles": [vehicle]},
    )
    await hass.async_block_till_done()
    assert hass.states.get("sensor.jaedrive_odometer").attributes["unit_of_measurement"] == "mi"
    consumption = hass.states.get("sensor.jaedrive_last_trip_consumption")
    assert float(consumption.state) == 5.13
    assert consumption.attributes["unit_of_measurement"] == "L/100 km"
