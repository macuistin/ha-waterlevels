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


## Automation examples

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
