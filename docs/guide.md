# JaeDrive for Home Assistant

[Italiano](guida-it.md)

## Requirements

- Home Assistant **2026.11 or later**, with an administrator account to install the integration.
- A JaeDrive account with Home Assistant access enabled, linked to the JaeDrive app in the car, and an **active cloud subscription** to receive vehicle data.
- Internet access for Home Assistant and cloud sync from the car. Home Assistant connects outbound to JaeDrive Cloud, so you can keep your router’s inbound ports closed.

## Install and link your account

1. In Home Assistant, open **Settings → Marketplace** and look for **JaeDrive**. If it is missing from the catalog, select **Add from link** and enter `https://github.com/Phabryc/jaedrive-ha`. Connect GitHub if prompted. [Home Assistant Marketplace documentation](https://www.home-assistant.io/integrations/marketplace/).
2. Install **JaeDrive** and restart Home Assistant.
3. Go to **Settings → Devices & services → Add integration** and select **JaeDrive**.
4. Keep the setup window open in Home Assistant and follow the link it displays. Sign in with the JaeDrive account you use in the car. If the site asks for a code, enter the one shown in Home Assistant.
5. Review the permissions, select **Allow** and return to Home Assistant. Setup completes automatically.
6. Open **Devices & services → JaeDrive**. You should see a device for each synced car and a JaeDrive device for subscription status. The linked instance and its permissions also appear on the JaeDrive website under [Settings → Integrations](https://jaedrive.com/settings/integrations).

## Choose permissions

| Permission | What it enables |
|---|---|
| Cars, mileage, battery, trips and statistics | Required. Gives Home Assistant read-only access to vehicle data. |
| Last parking location | Optional. Adds a device tracker and a parking map. |
| Live vehicle location and recent route | Optional. Feeds the Live Tracking card when tracking is also enabled in the car app. |
| Home in the car | Optional. Makes selected Home Assistant entities available as Deck buttons and JaeDrive automation actions. |
| Messages in the car | Optional, off by default. Lets Home Assistant show text messages on the car screen. |

To change permissions, go to **Settings → Devices & services → JaeDrive → ⋮ → Reconfigure** in Home Assistant, then authorize again on the JaeDrive website.

## Create the JaeDrive dashboard

1. In Home Assistant, go to **Settings → Dashboards → Add dashboard**.
2. Select **JaeDrive** under the custom dashboards, save and open it. You can add it to the sidebar during setup.
3. The dashboard builds a view per car and selects cards based on the data and permissions available for each. For example, features that require a location permission are omitted until it is granted.

To edit the layout, open the dashboard, select the pencil and then **⋮ → Take control**. Entity values still update and the layout becomes manual. Create another JaeDrive dashboard if you want an automatically generated layout again. [Managing dashboards in Home Assistant](https://www.home-assistant.io/dashboards/dashboards/).

![JaeDrive dashboard in Home Assistant with status, parking, trips and statistics](images/dashboard.jpg)

*Automatically generated dashboard in a test instance with sample vehicle data.*

### Dashboard with built-in cards

Create a blank dashboard, open it and go to **Edit dashboard → ⋮ → Raw configuration editor**. Paste the contents of [`dashboards/jaedrive.yaml`](../dashboards/jaedrive.yaml). Replace the IDs with the ones for your car and remove any missing entities. For example, remove the fuel entries from both tiles and graphs for an electric car. Remove the **Parking** section if you chose to keep parking location private.

## Add individual cards

Open an editable dashboard, select the pencil, choose **Add card** and search for **JaeDrive**. The integration loads the cards. In the visual editor, use **Vehicle** to select a car and **Card title** to set a custom heading. The preview updates as you make changes. Leave these fields empty to use the first available vehicle and the default heading.

![Last Trip card editor with vehicle and title fields and a live preview](images/card-editor.jpg)

*The Last Trip card editor in Home Assistant with a sample vehicle selected.*

| YAML type | Shows |
|---|---|
| `custom:jaedrive-car-card` | Battery, fuel, ranges, mileage, service, last update and subscription status. |
| `custom:jaedrive-last-trip-card` | Last trip with departure and destination, time, distance, average speed and available consumption figures. Plug-ins also show energy and regeneration data when available. |
| `custom:jaedrive-trips-card` | Manual Trip A and Trip B counters, with their names from the car app. |
| `custom:jaedrive-stats-card` | Distance, trip count, consumption and electric share available for the last 30 days. |
| `custom:jaedrive-parking-card` | Last address, parking time and map, with parking permission. |
| `custom:jaedrive-live-card` | Latest reported position and its timestamp, plus the recent route, with live location permission. |

To add a single card as YAML, select **Manual** in the card picker and paste, for example:

```yaml
type: custom:jaedrive-last-trip-card
title: Latest commute
```

For multiple cars, select the vehicle in the visual editor. When working in YAML, use the `device_id` the editor generates for that car.

The optional title field is available starting with JaeDrive 0.7.3. [License and notices](../README.md#license-and-notices).

## Use entities and automations

- **Entities.** Open your car’s device under **Settings → Devices & services → JaeDrive** for its actual entity IDs. Examples use the default IDs. Home Assistant may add a suffix such as `_2` for another car.
- **History and trips.** Open an entity to see its history. Data and costs depend on what the car has synced. Costs also require the relevant fuel or electricity prices. Units follow your JaeDrive profile preferences.
- **Live Tracking.** Enable it in the JaeDrive app and grant live location when authorizing Home Assistant. When the car goes offline, check the timestamp. The card can still show the last reported position, or a more recent parking fix if you shared it.

To try an automation, create one under **Settings → Automations & scenes** and paste this example into its YAML editor. Replace `event.jaedrive_trip` with the event entity ID for your car. The next recorded trip produces a persistent notification in Home Assistant.

```yaml
alias: JaeDrive - Trip ended
triggers:
  - trigger: event.received
    target:
      entity_id: event.jaedrive_trip
    options:
      event_type:
        - trip_ended
actions:
  - action: persistent_notification.create
    data:
      title: JaeDrive
      message: "JaeDrive recorded the end of a trip."
mode: single
```

### Home in the car

1. Grant **Home in the car** when authorizing the integration. You can also add it through **Reconfigure**.
2. In Home Assistant, go to **Devices & services → JaeDrive → Configure** and select up to 50 entities.
3. In the JaeDrive car app, select the **Home** category when setting up a Deck button, or choose a Home action in the automation editor.

Lights and switches can be turned on or off. Buttons, scenes and scripts can run. Covers (garage, gate, shutters) can be opened, closed and stopped. Sensors, locks and alarms show their state. If Home Assistant is unreachable, commands expire immediately.

### Messages in the car

1. Grant **Messages in the car** through **Reconfigure** (it is off by default). A **Message** entity appears for each car.
2. In the JaeDrive car app (1.5.0 B8 or later), turn on **Settings → Alerts → Messages from Home Assistant**. **Only when stationary** holds a message until the car stops.
3. Send a text from an automation:

```yaml
action: notify.send_message
target:
  entity_id: notify.jaedrive_message
data:
  title: Home
  message: "The washing machine is done"
```

Text only, up to 160 characters, at most 5 messages per minute for each car. If the car is off or offline the message is discarded after about 2 minutes.

## Troubleshooting

| Symptom | What to check |
|---|---|
| The approval link expired or the account is different | Start setup or reconfiguration again from Home Assistant and sign in with the JaeDrive account already linked to the car. |
| The JaeDrive website says the integration is unavailable | Check that Home Assistant access is enabled for your JaeDrive account. |
| The integration is linked but the sensors have no data | Check the cloud subscription and make sure the car has completed a cloud sync in JaeDrive. |
| Cards are missing or “Custom element doesn't exist” appears | Verify that JaeDrive is installed, restart Home Assistant and refresh the browser. |
| The location is missing | Check the relevant parking or live permission. For live location, check the app setting and wait for the first fix. |
| The link has been revoked | Open the reauthentication prompt in Home Assistant and authorize the account again. To revoke access yourself, use **Disconnect** next to the instance in [Settings → Integrations](https://jaedrive.com/settings/integrations). |

When opening a [GitHub issue](https://github.com/Phabryc/jaedrive-ha/issues), include your Home Assistant and JaeDrive integration versions, steps to reproduce and relevant errors from **Settings → System → Logs**. Remove codes, addresses and coordinates before sharing logs.
