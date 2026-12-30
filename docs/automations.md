# Dashboards and automations

Examples to copy. Replace `myriver` with your own station's entity names.

## Dashboard example

The integration comes with cards of its own: [Dashboard cards](dashboard-cards.md) shows how to add one. The example below uses only Home Assistant's built-in cards.

A history graph of the water level with its three thresholds shows at a glance how close the river is to each stage. Replace `myriver` with your station's entity names:

```yaml
type: vertical-stack
cards:
  - type: history-graph
    title: My river
    hours_to_show: 72
    entities:
      - entity: sensor.myriver_water_level
        name: Level
      - entity: number.myriver_watch_level
        name: Watch
      - entity: number.myriver_alert_level
        name: Alert
      - entity: number.myriver_serious_level
        name: Serious
  - type: glance
    entities:
      - entity: sensor.myriver_flood_stage
        name: Stage
      - entity: sensor.myriver_water_level_trend
        name: Trend
      - entity: sensor.myriver_last_reading
        name: Updated
        format: relative
```


## Flood warning automation

The included blueprint runs your actions, such as a phone notification, when a station's flood stage rises to the level you choose. It can also run them when the river is rising faster than a rate you set.

[![Open your Home Assistant instance and show the blueprint import dialog with this blueprint pre-filled.](https://my.home-assistant.io/badges/blueprint_import.svg)](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https%3A%2F%2Fgithub.com%2Fmacuistin%2Fha-waterlevels%2Fblob%2Fmain%2Fblueprints%2Fautomation%2Fwater_levels%2Friver_rising.yaml)

Or import it manually from `https://github.com/macuistin/ha-waterlevels/blob/main/blueprints/automation/water_levels/river_rising.yaml` under **Settings → Automations & Scenes → Blueprints → Import Blueprint**. In your actions you can use `{{ station }}`, `{{ stage }}` and `{{ reason }}`, for example:

```yaml
action: notify.mobile_app_your_phone
data:
  title: "{{ station }}"
  message: "River warning: {{ reason }}"
```


## Triggers of a station

With Home Assistant 2026.10 or later, a new automation can start from what a river does. Under **Settings → Automations & scenes → Create automation → Add trigger**, search for one of these. Then choose a station, several, or a whole area.

| Trigger | Runs when |
| --- | --- |
| **River reached a flood stage** | The river comes up to Watch, Alert or Serious, or past it |
| **River fell below a flood stage** | The river goes back down below that stage |
| **River is rising fast** | The river rises faster than a rate, in metres an hour |
| **Official warning issued** | An official warning comes into force at the station |
| **Official warning ended** | No official warning is in force there any more |
| **Water became low** | The river goes down to your low water level |
| **Station went quiet** | The station has sent no reading for a while |

**For at least** waits until it has lasted that long. With several stations, **Trigger when** says whether each of them runs the automation, only the first, or only once all of them got there.

A trigger never runs because Home Assistant started, or because a reading came back. The flood stages follow the levels you set, and are not official warnings. **Water became low** needs a level in **Low Water Level**.

```yaml
automation:
  - alias: River at alert level
    triggers:
      - trigger: water_levels.flood_stage_reached
        target:
          entity_id: sensor.myriver_flood_stage
        options:
          stage: alert
          for: "00:15:00"
    actions:
      - action: notify.notify
        data:
          message: The river has been at its alert level for 15 minutes.
```

## Automation examples

These work in every version of Home Assistant that the integration supports.

Notify when the river reaches the alert stage:

```yaml
automation:
  - alias: River at alert level
    triggers:
      - trigger: state
        entity_id: sensor.myriver_flood_stage
        to: ["alert", "serious"]
    actions:
      - action: notify.mobile_app_my_phone
        data:
          title: River level
          message: >
            {{ state_attr(trigger.entity_id, 'friendly_name') }} is
            {{ trigger.to_state.state }}
            ({{ states('sensor.myriver_water_level') }} m).
```

Notify when the river is rising quickly past the watch level:

```yaml
automation:
  - alias: River rising above watch level
    triggers:
      - trigger: state
        entity_id: binary_sensor.myriver_flood_alert
        to: "on"
    conditions:
      - condition: state
        entity_id: sensor.myriver_water_level
        attribute: trend
        state: rising
    actions:
      - action: notify.notify
        data:
          message: The river is above its watch level and still rising.
```

For the warnings of the authorities, see [Official warnings](official-warnings.md#notify-me).

Warn when a gauge has stopped reporting:

```yaml
automation:
  - alias: Gauge offline
    triggers:
      - trigger: state
        entity_id: binary_sensor.myriver_data_stale
        to: "on"
    actions:
      - action: notify.notify
        data:
          message: The myriver gauge has not reported for 3 hours.
```
