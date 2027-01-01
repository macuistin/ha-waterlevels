# Dashboard cards

The integration brings its own dashboard cards. There is nothing else to install: Home Assistant lists them with its other cards as soon as you have a station.

> **Unofficial.** The cards are part of this community integration and are not made or endorsed by any of the bodies that publish the readings. Their stages come from levels you set, or ones suggested from past data. They are not flood warnings.

| Card | Use it for |
| --- | --- |
| **Water Levels: river** | One station as a picture |
| **Water Levels: list of rivers** | Several stations, a line each |
| **Water Levels: river** badge | One station's level in the row at the top of a dashboard |

## Add a card

1. Open the dashboard and select the pencil at the top right to edit it.
2. Select the **+** in a section, or **Add card** in other kinds of view.
3. Select the **By card** tab. The search under **By entity** finds sensors, not these cards.
4. Search for "Water Levels" and pick a card.
5. Choose the station, or the stations for a list. For a river card, pick a **Size** too. The preview changes as you do.
6. Select **Save**, then **Done**.

![The By card tab with the two Water Levels cards, with made-up rivers](images/add-card.png)

You can also start from the station: under **By entity**, pick its **Water Level** sensor, and the river card is further down the suggestions.

To change a card later, edit the dashboard and select the card's own pencil or **Edit**. A river card can also be [resized](#resize-a-river-card) there.

## River card

One station as a picture. The river's surface is its level over the last 24 hours, up to a staff gauge with your Watch, Alert, Serious and Low Water levels on it.

![River cards in all their sizes, with made-up rivers](images/river-card-sizes.png)

The place in the picture is like the country the station is in: its hills, what stands on the horizon and a bird of its rivers. Large countries have several, by where the station is. Where there is no drawing yet, as in Belgium, the cards draw a plain river with a heron. The drawings are part of the integration, so they are fetched from your own Home Assistant.

What the picture tells you:

- **The big number** is the newest level, with an arrow and a word for where it is heading.
- **The coloured label** is the stage: Watch, Alert, Serious or Low water. There is none while the river is at a normal level.
- **A warning sign before the name** means that an [official warning](official-warnings.md) is in force there. The full gauge has its words, translated where it is in another language, its issuer and a link to the issuer's page.
- **The marks on the staff** are your levels: yellow for Watch, orange for Alert, red for Serious and blue for Low Water. Change them in the full gauge or on the station's device page.
- **The line of the water** is the last 24 hours, with the newest at the right.
- **The clock** is the time of the reading, not the time the card was drawn.

| Setting | YAML | What it does |
| --- | --- | --- |
| Station | `device` | The station's device. Required |
| Name to show | `name` | A name to use instead of the station's own |
| Size | `grid_options` | The columns and rows of the card. The **Layout** tab changes the same setting |

```yaml
type: custom:water-levels-river-card
device: 0123456789abcdef0123456789abcdef
name: River at the bridge
grid_options:
  columns: 6
  rows: 7
```

- **Light.** The sky follows the sun at the gauge, so it is dark there when it is night there.
- **Old readings.** When a gauge has stopped reporting, the card keeps the last level, loses its colours and says "Old reading", with the time of that reading.
- **Flow.** A station that publishes only its flow shows the flow, with no staff gauge. Water temperature and flow are shown beside the level where the station has those sensors and they are enabled.
- **Units and language.** Values are in the unit you chose for the Water Level sensor, and the words are in your Home Assistant language where the integration has it, or else in English.

### Resize a river card

A river card can be any size, from a mini tile to one that fills a wall tablet, and you can change it whenever you like:

1. Open the dashboard and select the pencil to edit it.
2. Select the card's own pencil or **Edit**.
3. Under **Size**, pick one of the nine pictures. Each shows how much of a section the card takes, and the preview changes at once.
4. Select **Save**, then **Done**.

![The settings of a river card with its nine sizes, with a made-up river](images/card-size.png)

For any other size, open the **Layout** tab and drag the sliders: the top one sets the width and the side one the height. The card draws what fits. This tab is there only in a sections view.

![The Layout tab of a river card, with a slider for its width and one for its height](images/card-layout.png)

Other kinds of view decide the width themselves. There a size only sets the height, and a mini or a square is as wide as the column.

Each size suits something else:

| Size | Columns × rows | What it shows | Good for |
| --- | --- | --- | --- |
| Mini | 3 × 1 | Name, level, trend and the stage's colour | Four rivers side by side on a phone |
| Square | 3 × 2 | The same, over the water of the last 24 hours | A row of rivers at a glance |
| Line | 12 × 1 | Name, stage or trend, the last 24 hours and the level | A river among your other cards |
| Strip | 12 × 2 | A low picture with the staff | A header above other cards |
| Small | 6 × 4 | The river and its staff | Two rivers side by side |
| Standard | 12 × 4 | The same, with water temperature and flow | One river |
| Tall | 6 × 7 | The staff with your levels by name | Comparing two rivers |
| Large | 12 × 8 | The picture, how far your next level is, and a chart | The river you watch most |
| Wall | Full × 10 | Large figures that you can read across a room | A tablet on the wall |

Where text is wider than its place, as with your phone's large text setting, the card makes it smaller.

## List of rivers

Several stations on one card, a line each: a bar in the colour of the stage, the trend, the last 24 hours and the level.

![A list card with five made-up rivers](images/list-card.png)

Tap a line to open that station's full gauge.

| Setting | YAML | What it does |
| --- | --- | --- |
| Title | `title` | A heading over the list. Optional |
| Stations | `devices` | The stations' devices, in the order you want them. Leave it out to list every station by name |

```yaml
type: custom:water-levels-list-card
title: My rivers
devices:
  - 0123456789abcdef0123456789abcdef
  - fedcba9876543210fedcba9876543210
```

## Badge

The smallest of all, for the row at the top of a dashboard: a river's name and level, with its trend in the colour of its stage. A clock instead of an arrow means an old reading.

![Six badges with made-up rivers](images/badges.png)

1. Open the dashboard and select the pencil to edit it.
2. Select **+ Add badge** at the top of the view.
3. Select the **By badge** tab, search for "Water Levels" and pick the badge.
4. Choose the station and select **Save**.

```yaml
type: custom:water-levels-badge
device: 0123456789abcdef0123456789abcdef
name: River at the bridge
```

## The full gauge

Tap a river card, a badge or a line of the list, and the full gauge opens over the dashboard. Close it with the cross, the Escape key or your phone's back button.

![The full gauge of a made-up river, with its staff, chart, facts and levels](images/full-gauge.png)

- **All stations.** The list at the top right shows every station you have, with its last 24 hours. Tap one to see its full gauge. The back button takes you back from the list to the gauge. Admins also see a gear, which opens the integration's page to add or remove stations.
- **Replay.** Press play, or drag the slider, to see the last 24 hours again: the water moves, and the sky is that of the time. The temperature, flow, other sensors and distances to your levels are those of the time too. A sensor with nothing recorded then shows a dash.
- **Chart.** 24 hours, 7 days or 30 days, with your levels and the typical level as lines. The 30 days are hourly means from Home Assistant's long-term statistics. So is the time before you added the station, which it has [from the first day](entities.md#the-days-before-you-added-a-station).
- **Facts.** How far the river is from your next level and from its typical level, then the station's other sensors. Tap one to open it in Home Assistant's own dialog. Close that, and you are back in the full gauge where you left it.
- **Your levels.** Tap a level to change it. A level that isn't set shows a dash.
- **ⓘ.** Whose readings these are, and a link to the station's own page where it has one.

![Every station with its last 24 hours, opened from the full gauge, with made-up rivers](images/gauge-stations.png)

The water stops moving after half a minute, and does not move at all if your device asks for less motion.

## Add a station

Admins have an **Add a station** button under the list of stations.

- **Map.** A pin for each station near your home. A tick marks one you have. Move the map and tap **Search this area** to see the stations there.
- **List.** The same stations as the pins, rivers first, then the closest to home.
- **Search.** Type a river's or a place's name. It looks in the countries shown under the box, which you can change.
- **Adding.** Tap **+**, or tap a pin and then **Add station**. **Undo** takes it off again. **Open** shows the gauge of a station you have. For one you have just added it says **Adding…** until the readings have come, and back returns you to the same place on the map.
- **Room.** The count shows how many stations are kept up to date. When it is full, remove one first.

The map's pictures are OpenStreetMap's, fetched by your Home Assistant, so your browser asks nothing of anyone else. An older Home Assistant that serves no map tiles shows the list and the search without a map.

## If your resources are in YAML

Home Assistant normally keeps the list of dashboard resources itself, and the integration adds its cards there. If you use `resource_mode: yaml`, or `mode: yaml` on older versions, add this line to your `lovelace` configuration and restart:

```yaml
resources:
  - url: /water_levels/card/latest/water-levels-cards.js
    type: module
```

## After an update

Restart Home Assistant after you update the integration. A dashboard that is open somewhere, such as in the companion app, then loads its page again by itself and shows the new cards. It waits while you are editing the dashboard. With resources in YAML, reload the page yourself.

## If a card doesn't show

- If a card still looks old after an update and a restart, close the companion app fully and open it again, or reload the page in a browser. Updates from version 2.0.0b3 or earlier always need this once.
- "Custom element doesn't exist" after an update usually means that the browser still holds the old page. Reload it, or in the companion app use **Settings → Companion app → Debugging → Reset frontend cache**.
- The past of a river comes from Home Assistant's recorder, which keeps ten days unless you change it. A station you have just added has a level surface until there are readings to draw, and so does one that you exclude from the recorder.
