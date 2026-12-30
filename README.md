<p align="center">
  <img src="https://raw.githubusercontent.com/Phabryc/jaedrive-ha/main/custom_components/jaedrive/brand/logo.png" alt="JaeDrive" height="96">
</p>

# JaeDrive for Home Assistant

[English setup and usage guide](docs/guide.md) · [Guida in italiano](docs/guida-it.md) · [License and notices](#license-and-notices)

Brings the data of your car recorded by [JaeDrive](https://jaedrive.com) into Home Assistant:
odometer, service, battery, fuel, ranges, last parking spot, last trip, Trip A/B and statistics of
the last 30 days. Updates are pushed by the cloud: no ports to open at home.

**Read only for the car**: the car cannot be controlled from Home Assistant. The other way round
works: with **Home in the car** (below) the entities you choose become buttons and automation
actions in the JaeDrive car app, and with **Messages in the car** you can show a text on the car screen.

**Requirements**
- Home Assistant 2026.11 or later.
- A JaeDrive account with an **active cloud subscription**: the integration is free, but the car
  data reaches the cloud only with the subscription. If it expires the link stays and the entities
  become "unavailable"; everything restarts by itself when it is renewed.

## Installation

1. In Home Assistant, go to **Settings → Marketplace** and search for **JaeDrive**. If it is
   missing, use **Add from link** with `https://github.com/Phabryc/jaedrive-ha` and connect GitHub
   if prompted.
2. Install **JaeDrive** and restart Home Assistant.
3. **Settings → Devices & services → Add integration → JaeDrive**.
4. Open the link that appears, sign in to JaeDrive and select **Allow**. Parking location and live
   location have separate permissions. The Home Assistant window completes by itself.

To disconnect, open [Settings → Integrations](https://jaedrive.com/settings/integrations) on
the JaeDrive website and select **Disconnect** next to the instance.

## Dashboard

**Settings → Dashboards → Add dashboard → JaeDrive** (under "Custom"). That's all: the dashboard
builds itself from the JaeDrive entities, one view per car, and updates together with the
integration. It only shows what your car has: the electric data on plug-in hybrids and EVs, the map
only if you shared the location.

To change it, open the dashboard, pencil → three dots → **Take control**: it becomes a normal
dashboard you can edit, but from then on it no longer updates by itself.

## Cards

The cards are in the card picker of every dashboard (search "JaeDrive"), nothing to install:

| Card | Shows |
|---|---|
| `custom:jaedrive-car-card` | battery, fuel and ranges, odometer, service, last update, subscription warning |
| `custom:jaedrive-last-trip-card` | route, distance, duration, average speed, consumption, fuel, electric share; on plug-ins also kWh, battery, peak power and regeneration |
| `custom:jaedrive-trips-card` | Trip A and Trip B side by side, with their custom names if set |
| `custom:jaedrive-stats-card` | distance, trips, consumption and electric share of the last 30 days |
| `custom:jaedrive-parking-card` | address, parked since and map (with the location permission) |
| `custom:jaedrive-live-card` | current or last reported position, fix time and recent route (with the live location permission) |

All six cards have a visual editor in Home Assistant. Choose a vehicle and, from version 0.7.3, a custom title. Both fields are optional. The equivalent YAML is:

```yaml
type: custom:jaedrive-last-trip-card
device_id: 0123456789abcdef  # optional
title: Latest commute      # optional
```

Texts follow the language of Home Assistant (English and Italian; other languages fall back to
English). Tap a value to open its history.

A dashboard made only of built-in cards, to copy and change by hand, is in
[`dashboards/jaedrive.yaml`](dashboards/jaedrive.yaml).

### Live tracking

Enable Live Tracking in the JaeDrive app. For an existing link, open **Settings → Devices & services →
JaeDrive → Reconfigure** and tick **Live vehicle location and recent route** on the JaeDrive website.
The JaeDrive dashboard adds the card automatically once live location is shared.

The route is drawn on Home Assistant's own map, with the same style, theme and controls as the parking
card; if that map cannot be loaded, the card falls back to a simpler built-in map.
The card shows when the last fix was taken, even if the car has gone offline. If you also shared parking
location, a more recent parking fix takes precedence. Home Assistant Recorder excludes the live coordinates.

## Entities

One device per car, plus a "JaeDrive" device for the subscription.

| Entity | Notes |
|---|---|
| Odometer, electric / hybrid distance | long-term statistics |
| Distance to service, service date | |
| Battery, fuel level, ranges | if the car exposes them |
| Parking (`device_tracker`), parked since | only with the location permission |
| Latest live fix (`sensor`) | recent route in the `points` attribute, only with the live location permission |
| Last trip: start, destination, end time, distance, consumption, fuel, average speed, duration, electric share | as the trip detail cards on the website |
| Last trip, plug-in only: electric/hybrid km, kWh, kWh/100 km, battery at start/end, peak power and regeneration, recovered energy | |
| Running Trip A and Trip B: distance, consumption, fuel, since (+ electric km and kWh on plug-ins) | the manual counter not reset yet; its label is in the `label` attribute |
| Distance, consumption, electric share of the last 30 days | |
| Last trip, running Trip A/B, and last 30 days cost | Fuel and electricity costs in the currency saved by JaeDrive. Trip sensors include unit prices when available. The 30-day total counts automatic trips and reports partial coverage. |
| Trip (`event`) | `trip_ended` at the end of every trip, for automations |
| Cloud subscription, subscription expiry | diagnostic |

Costs use the vehicle data and prices already synced to JaeDrive Cloud. If the car goes offline, Home Assistant receives new costs after the next sync. A cost without enough price data is shown as unknown.

Entity ids are fixed and the same in every Home Assistant language: `sensor.jaedrive_<key>`
(e.g. `sensor.jaedrive_odometer`, `device_tracker.jaedrive_park`, `event.jaedrive_trip`) and
`binary_sensor.jaedrive_subscription_problem` / `sensor.jaedrive_subscription_expires` for the
account. With more cars the second one gets `_2` at the end (`sensor.jaedrive_odometer_2`). Names
are translated.

Trip A/B: the cloud recognizes the slot from the default label "Trip A"/"Trip B"; if you renamed it
in the app, A is the counter that has been running for longer.

Units follow your JaeDrive profile, the same as the car app and the website: change them in the app
(Settings) or on the website (Settings → App preferences) and Home Assistant follows. Consumption is
shown in km/L, L/100 km, mpg or gal/100 mi (imperial gallon, as in the app); distances and speeds in
km or miles. A unit you pick by hand in the entity settings stays until the profile changes.

Odometer, battery, service date and "data updated" are always there (empty until the car sends
them), fuel and range on every car except EVs. Other entities the car has no data for are not
created.

## Home in the car

The entities you choose show up in the JaeDrive app in the car, with their current state: Deck
buttons (a "Garage light" button that shows whether it is on) and automation actions (open the gate
when you get home). Nothing is exposed until you pick it.

1. **Settings → Devices & services → JaeDrive → Configure** (the gear).
2. Pick up to 50 entities and save.
3. A link authorized before version 0.5.0 lacks the new permission: Home Assistant asks you to
   authorize it again (**Reconfigure**), with "Home in the car" ticked on the JaeDrive page.

| Domain | In the car |
|---|---|
| `light`, `switch`, `input_boolean`, `fan` | on / off |
| `script`, `scene`, `button`, `input_button` | run |
| `cover` (garage, gate, shutters) | open / close / stop |
| `sensor`, `binary_sensor` | value shown on the button |
| `lock`, `alarm_control_panel` | state only, never controlled |

Locks and alarms cannot be operated from the car. For extra checks (open the gate only if the alarm
is off), write a script in Home Assistant and expose the script instead of the cover.

What leaves Home Assistant: entity id, name, domain, device class, state, unit and last change, no
other attribute. States are sent only while a car is listening (the app connects only with the
car on and an exposed entity in use), at most one every 5 seconds per entity. Commands come down the
same connection Home Assistant already keeps open with the cloud: no ports to open, and the Home
Assistant address and tokens never leave the house. If the house is not reachable, the car greys the
buttons out and refuses the command at once; it is never queued.

## Messages in the car

From version 0.9.0 each car can get a **Message** entity (`notify.jaedrive_message`), to show a text on
the car screen from an automation:

```yaml
action: notify.send_message
target:
  entity_id: notify.jaedrive_message
data:
  title: Home
  message: "The washing machine is done"
```

It is text only: nothing on the car can be controlled. It is off until you turn it on in two places:

1. **Settings → Devices & services → JaeDrive → Reconfigure**, ticking **Messages in the car** on the
   JaeDrive page. The entity appears after this.
2. In the car app (1.5.0 B8 or later), **Settings → Alerts → Messages from Home Assistant**. There you can also choose to
   see them only when stationary.

Texts are cut to 160 characters and titles to 40, with at most 5 messages per minute for each car. If the
car is off or without network, the message waits about 2 minutes and is then discarded, so do not use it for
anything important. The cloud keeps the text in memory for that time only and never stores it.

## License and notices

Copyright © 2026 JaeDrive. This integration is available under the [MIT License](LICENSE), which provides the software as-is without warranty.

JaeDrive maintains this independent community integration. References to Home Assistant and vehicle brands identify compatible products. [Home Assistant trademark information](https://contributors.home-assistant.io/brand/name-and-logo/).

Vehicle data reflects the latest sync available to Home Assistant. Review the entities and scripts you expose before using **Home in the car**. [JaeDrive Privacy Policy](https://jaedrive.com/legal/privacy).

The bundled Leaflet library retains its [BSD 2-Clause license and copyright notices](custom_components/jaedrive/frontend/vendor/leaflet.LICENSE). Map data attribution goes to [OpenStreetMap contributors](https://www.openstreetmap.org/copyright).

## Publishing (notes for maintainers)

- Every version is a **GitHub release** (a tag is not enough) with the `version` of
  `manifest.json` equal to the tag.
- The `hacs/action` and `hassfest` checks run in `.github/workflows/validate.yml`.
- The code lives in the JaeDrive monorepo under `integrations/home-assistant/`.
