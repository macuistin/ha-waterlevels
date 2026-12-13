<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="custom_components/water_levels/brand/dark_logo.png">
    <img src="custom_components/water_levels/brand/logo.png" alt="Water Levels" height="96">
  </picture>
</p>

# Water Levels for Home Assistant

[![HACS][hacs-badge]](https://github.com/hacs/integration)
![Installs][analytics-badge]
[![Release][release-badge]](https://github.com/macuistin/ha-waterlevels/releases)
[![Commit activity][commits-badge]](https://github.com/macuistin/ha-waterlevels/commits/main)
[![Licence][licence-badge]](LICENSE)

[hacs-badge]: https://img.shields.io/badge/HACS-Default-41BDF5.svg
[analytics-badge]: https://img.shields.io/badge/dynamic/json?color=41BDF5&logo=home-assistant&label=integration%20usage&suffix=%20installs&cacheSeconds=15600&url=https://analytics.home-assistant.io/custom_integrations.json&query=$.water_levels.total
[release-badge]: https://img.shields.io/github/v/release/macuistin/ha-waterlevels
[commits-badge]: https://img.shields.io/github/commit-activity/y/macuistin/ha-waterlevels
[licence-badge]: https://img.shields.io/github/license/macuistin/ha-waterlevels

A custom Home Assistant integration that pulls real-time river gauge data from [waterlevel.ie](https://waterlevel.ie), operated by the Irish Office of Public Works (OPW), from the [Environment Agency](https://environment.data.gov.uk/flood-monitoring/doc/reference) for England, from [SEPA](https://timeseriesdoc.sepa.org.uk/) for Scotland, from [PEGELONLINE](https://www.pegelonline.wsv.de/) of the German federal waterways authority (WSV) for Germany, from [IMGW-PIB](https://danepubliczne.imgw.pl/) for Poland, from [Environment and Climate Change Canada](https://api.weather.gc.ca/) for Canada, from [Hub'Eau (Eaufrance)](https://hubeau.eaufrance.fr/) for France, from [USGS](https://waterdata.usgs.gov/) for the United States, from [ČHMÚ](https://www.chmi.cz/) for Czechia, and from the [Administration de la gestion de l'eau](https://eau.gouvernement.lu/) for Luxembourg.

> **Unofficial.** This is a community-built integration. It is not made, endorsed or supported by waterlevel.ie, the Office of Public Works, the Environment Agency, SEPA, the WSV (PEGELONLINE), IMGW-PIB, Environment and Climate Change Canada or Hub'Eau (Eaufrance), USGS, NOAA, ČHMÚ or the Administration de la gestion de l'eau; it only reads the open data they publish. Report problems with the integration on this repository's [issue tracker](https://github.com/macuistin/ha-waterlevels/issues), not to them.

Each gauge station becomes a **device** in Home Assistant with all its sensors, flood alerts, and threshold controls grouped underneath.

> [!WARNING]
> **This is not a flood warning service.** Readings can be late, missing or wrong, and the flood stages here come from thresholds you set (or ones suggested from past data), not from any official assessment. For flood warnings, check [floodinfo.ie](https://www.floodinfo.ie/) and [Met Éireann warnings](https://www.met.ie/warnings) in Ireland, [GOV.UK check for flooding](https://check-for-flooding.service.gov.uk/) in England, [SEPA flood warnings](https://www.sepa.org.uk/environment/water/flooding/) in Scotland, your state's flood centre (listed at [hochwasserzentralen.de](https://www.hochwasserzentralen.de/)) in Germany or [IMGW-PIB's hydrological warnings](https://hydro.imgw.pl/) in Poland, [Environment Canada weather alerts](https://weather.gc.ca/warnings/index_e.html) and your province's flood forecasting service in Canada, [Vigicrues](https://www.vigicrues.gouv.fr/) in France, [the National Weather Service](https://www.weather.gov/) in the United States, [ČHMÚ's flood warnings](https://hydro.chmi.cz/hpps/) in Czechia, [inondations.lu](https://www.inondations.lu/) in Luxembourg, and follow advice from your local authority.

## Use cases

- Get a phone notification when the river near your home, farm or business passes a level you choose.
- Check whether a river is safe to paddle, fish or walk beside before you set off.
- Chart river levels next to rainfall from a weather integration to see how fast a catchment responds.
- Show gauges on a map card, or watch a remote gauge's battery and signal.

---

## Features

- Browse and add any of the ~500+ Irish river gauge stations, any Environment Agency river gauge in England, any SEPA river gauge in Scotland, any PEGELONLINE gauge in Germany, any IMGW-PIB gauge in Poland, or any Environment and Climate Change Canada river gauge in Canada
- Find stations near your home (or any location), search by river (Barrow, Shannon, Boyne, etc.) then pick a station, or enter a station number directly
- Auto-detects which sensors are available for each station
- Sensors poll every 15 minutes (matching the gauge update frequency), reading one shared OPW latest-readings file for all your stations to keep requests to waterlevel.ie low
- Add as many stations as you like — each becomes its own device
- No YAML configuration required

---

## Entities

### Sensors

| Sensor | Unit | Description |
|---|---|---|
| Water Level | m | Live staff gauge level (relative to station datum), updated every 15 min |
| Backup Water Level | m | Reading from the station's second level sensor, where it has one |
| Water Level OD | m | Ordnance datum level — absolute height above Malin Head or Poolbeg sea level |
| Temperature | °C | Sensor housing temperature. May read high in warm weather; not true water temperature. Disabled by default |
| Battery Voltage | V | Gauge battery level — useful for alerting on low charge. Diagnostic, disabled by default |
| Signal Strength | dBm | Gauge's mobile signal. Diagnostic, disabled by default |
| Daily Mean Water Level | m | Rolling daily mean from the OPW summary CSV |
| Daily Min Water Level | m | Rolling daily minimum |
| Daily Max Water Level | m | Rolling daily maximum |
| Station Information | — | Diagnostic: where the default thresholds came from (`alarm_levels`, `stage_scale`, `gauge_marks`, `history` or `fallback`), with the station's details, alarm levels and default levels as attributes |
| Flood Stage | — | Current flood stage: `normal`, `watch`, `alert`, or `serious` |
| Water Level Trend | m/h | How fast the level is rising (positive) or falling (negative), fitted over the last 3 hours of readings |
| Discharge | m³/s | River flow, from [OPW Hydro-Data](https://waterlevel.ie/hydro-data/). Only at stations where the OPW still reports flow |
| Flow Percentile | % | Where the current discharge sits in the station's flow record: 50 is the median, 90 means the river is flowing more than it does on 90% of days. See [Flow percentile](#flow-percentile). Only at stations with a flow record |
| Water Temperature | °C | The water's temperature. Germany, England and Poland, at gauges that measure it |
| Air Temperature | °C | England and Germany, at stations with an air probe. Disabled by default |
| Oxygen | mg/L | Dissolved oxygen. Germany, at gauges that measure it |
| pH | — | Acidity of the water. Germany, at gauges that measure it |
| Conductivity, Turbidity | µS/cm, FNU | Germany, at gauges that measure them. Disabled by default |
| Water Speed | m/s | How fast the water flows past the gauge. Germany, at a few gauges. Disabled by default |
| Clearance Height | m | Height under a bridge or lock above the water, for shipping. Germany, at a few gauges. Disabled by default |
| Downstream Water Level | m | A second level below a weir or lock, where an England station measures one |
| Groundwater Level, Stored Volume | m, m³ | Germany, at the few gauges that publish them. Disabled by default |
| Rainfall | mm | Rain in the last 15 minutes where a rain gauge sits at the station: England and Scotland. Disabled by default |
| Wind Speed, Wind Direction | m/s, ° | At England and German stations that have a wind sensor. Disabled by default |
| Humidity, Visibility | %, m | Germany, at a few coastal gauges. Disabled by default |
| Significant Wave Height, Maximum Wave Height, Wave Period | m, m, s | Germany, at a coastal wave gauge. Disabled by default |
| Backup Temperature, Backup Battery Voltage | °C, V | Ireland, from a station's back-up logger, where it has one. Disabled by default |
| Salinity | psu | Ireland, at a tidal station that measures it |
| Ice Cover | % | How much of the surface IMGW's observer reports as ice, in tenths. Poland. Disabled by default |
| Submerged, Floating and Emergent Vegetation Cover | % | How much of the river bed, surface and bank edge plants cover, from IMGW's observation code (none, about a third, about two thirds or full). Poland. Disabled by default |
| Last Reading | — | Time of the station's newest reading from any sensor |
| Data Age | min | Minutes since that reading. Diagnostic |

Not all sensors are present at every station. The integration probes the API on setup and only creates entities for sensors that actually return data. To turn on a disabled sensor, open it from the device page and enable it in its settings.

Live sensors carry these attributes: `last_reported` (the time of the reading), `week_min` and `week_max` (the range over the last 7 days, on Water Level), and `trend` (`rising`, `steady` or `falling` against the reading from about two hours earlier, on Water Level). Water levels can be shown in other length units from each entity's settings.

### Binary Sensor

| Entity | Description |
|---|---|
| Flood Alert | `On` when the flood stage reaches watch or above (you can choose the stage in the station's options). Use this to trigger automations or notifications |
| Data Stale | `On` when the station has sent nothing for 3 hours. Diagnostic; stays available during an outage so you can alert on it |

### Number Entities (Flood Thresholds)

Each station has three adjustable threshold entities that control when the flood stage changes:

| Entity | Suggested from the station's history | Fallback default | Description |
|---|---|---|---|
| Watch Level | Daily mean exceeded on 5% of days | 1.50 m | River rising — worth monitoring |
| Alert Level | Exceeded on 1% of days | 2.50 m | Significant rise — prepare |
| Serious Level | Exceeded on 0.1% of days | 3.50 m | Major flooding in progress |

Every gauge measures from its own datum, so one set of defaults can't fit every station. When you add a station, the integration reads its full daily record from [OPW Hydro-Data](https://waterlevel.ie/hydro-data/) once, lines it up with the live readings, and suggests thresholds in the same units as Water Level. Each threshold entity shows its `suggested_value` attribute, and Flood Stage shows the station's `typical_level_m` (median daily mean) and `record_daily_mean_m`. Stations with less than a year of Hydro-Data history, or whose history can't be lined up with the live readings, keep the fallback defaults, which come from OPW flood relief scheme data for the River Barrow.

Why 5%, 1% and 0.1%: on a typical record that means Watch is reached on about 18 days a year, which is often enough to notice a wet spell without crying wolf; Alert on about 4 days a year, the river's highest flows of most years; and Serious roughly once every three years, which most records show only in genuine floods. These are statistics, not OPW flood warnings, and they come from daily means, so short peaks run higher than the record suggests. Check them against what you know of the river.

Thresholds you've set yourself are never changed by a suggestion. They persist across restarts, and you can adjust them from the device page in **Settings → Devices & Services** or use them in dashboards as interactive controls.

### Station details and alarm levels

OPW Hydro-Data also publishes a metadata file and a set of reference levels for each station. When you add a station, the integration reads them once and shows them as attributes on Flood Stage:

| Attribute | Description |
|---|---|
| `status` | The station's status in Hydro-Data, such as `Active` |
| `catchment` | The catchment the station is in |
| `catchment_area_km2` | The area draining to the station, in km² |
| `river_basin_district` | The river basin district |
| `station_class` | What the station measures, such as `Level & Flow` |
| `median_annual_maximum_m` | The median of the station's yearly highest levels, a typical big flood |
| `highest_annual_maximum_m` | The highest yearly maximum on record |

Hydro-Data gives its levels on an absolute datum, so the two levels are shifted onto the staff gauge, the same way as the threshold suggestions, and are in the same units as Water Level. They are left out if the station's readings can't be lined up. Fields Hydro-Data leaves empty are left out too. These are statistics from the OPW's record, not flood warnings.

### Flow percentile

OPW Hydro-Data publishes the flows each station exceeds 1, 5, 10, 25, 50, 75, 80, 90, 95 and 99% of the time. When you add a station with Discharge, the integration reads them once and uses them to turn each new Discharge reading into a percentile, so you can see at a glance whether the river is low, normal or high for that station. A reading equal to a published flow gives that flow's percentile (the flow exceeded 50% of the time is 50), and a reading between two of them is placed between their percentiles on a logarithmic scale. A flow above the highest or below the lowest published one shows 99 or 1, because nothing is guessed beyond the record. The sensor has these attributes, all in m³/s: `median_flow_m3s`, `exceeded_5_percent_flow_m3s` and `exceeded_95_percent_flow_m3s`, and `last_reported` and `stale` from the discharge it uses. There is no Flow Percentile at a station that has no Discharge or whose flow record OPW hasn't published. If the lookup fails when the station is added, it is tried again the next time Home Assistant starts.

### Default thresholds from alarm levels

You shouldn't have to research your river's flood levels. OPW publishes alarm levels for most stations, and the integration uses them as the starting Watch, Alert and Serious thresholds, shifted onto the staff gauge like the other levels:

| Threshold | Default |
|---|---|
| Watch | The level exceeded 1% of the time (about bankfull) |
| Alert | The median of the station's yearly highest levels, a typical big flood |
| Serious | The highest yearly maximum on record |

OPW does not publish levels named alert or warning, so this mapping is the integration's own choice. At Graiguenamanagh on the Barrow it gives about 1.40, 1.47 and 2.52 m, where OPW's notes put bankfull at 1.4 m and the record flow at 2.52 m. A threshold you set yourself always wins. A station needs all three alarm levels to use them; otherwise it uses the suggestions from its daily record (see Number Entities), and failing that the fallback values. The **Station Information** diagnostic sensor shows which: its state is `alarm_levels`, `history` or `fallback`, and its attributes hold the station details, the alarm levels and the `default_watch_level_m`, `default_alert_level_m` and `default_serious_level_m`. Existing stations keep the thresholds they already have. These are statistics, not flood warnings.

### Map Support

All entities expose `latitude` and `longitude` as state attributes. Stations appear automatically on Home Assistant map cards without any extra configuration.

---

## Supported stations

**Ireland.** Any gauge station published on [waterlevel.ie](https://waterlevel.ie/hydro-data/), which covers the OPW's hydrometric network across Ireland (about 500 stations). Stations show the sensors listed above where the gauge has them; most have a water level, and many also report temperature, battery and signal. A few have a back-up logger or a salinity probe. Stations run by other bodies (for example the EPA or local authorities) are only included where waterlevel.ie publishes them.

**England.** Any river gauge in the Environment Agency's [real-time flood-monitoring API](https://environment.data.gov.uk/flood-monitoring/doc/reference) that reports a river level (stage), including tidal gauges. Each is a device of its own type (manufacturer Environment Agency, model River gauge station), with the same entity names as an Irish station. It has Water Level, Water Level Trend, Flood Stage, Flood Alert, the three threshold numbers, Station Information, Last Reading, Data Age and Data Stale, and Discharge where the gauge measures flow. It also gets Downstream Water Level, Rainfall, Wind Speed, Wind Direction, Water Temperature and Air Temperature where the station has those measures, read from the same shared feed. It has no Water Level OD, Daily Mean/Min/Max, Temperature, Battery Voltage, Signal Strength or Flow Percentile. England's flood thresholds start from the station's own stage scale, as below. 

**Scotland.** Any river gauge in [SEPA's time series service](https://timeseriesdoc.sepa.org.uk/) that reports a river level. Each is a device of type River gauge station (manufacturer SEPA) with the same entities as an England station: Water Level, Water Level Trend, Flood Stage, Flood Alert, the three threshold numbers, Station Information, Last Reading, Data Age, Data Stale, and Discharge where SEPA derives a flow for the gauge. A station with a rain gauge also gets Rainfall. Levels are metres above Ordnance Datum. **Wales** is not supported. Natural Resources Wales's river levels API needs a per-user key from its developer portal and its endpoints aren't public, so it is left out for now.

**Germany.** Any gauge on the federal waterways in [PEGELONLINE](https://www.pegelonline.wsv.de/webservice/ueberblick) that reports a water level in centimetres. These are the rivers, canals and coasts the WSV runs for shipping; state-run gauges on smaller rivers are not in PEGELONLINE. Each is a device of type River gauge station (manufacturer WSV (PEGELONLINE)) with the same entities as an England station: Water Level, Water Level Trend, Flood Stage, Flood Alert, the three threshold numbers, Station Information, Last Reading, Data Age, Data Stale, and Discharge where the gauge measures flow. It also gets every other measurement PEGELONLINE publishes for the gauge in a known unit: Water Temperature (about one gauge in five when this was written), Air Temperature, Oxygen, pH, Conductivity, Turbidity, Water Speed, Clearance Height, Wind Speed, Wind Direction, Humidity, Visibility, Groundwater Level, Stored Volume and the wave sensors (most of these at a handful of gauges), read in the same request as the level. Levels are metres above the gauge's own zero.

**Poland.** Any gauge in the [public hydrological data](https://danepubliczne.imgw.pl/) of the Institute of Meteorology and Water Management (IMGW-PIB) that reports a water level. Each is a device of type River gauge station (manufacturer IMGW-PIB) with the same entities as an England station, and Discharge where IMGW publishes a flow for the gauge. It also gets Water Temperature where IMGW publishes one (about one gauge in eight when this was written), and Ice Cover and the three Vegetation Cover sensors where a gauge has an observation. Levels are metres above the gauge's own zero. IMGW publishes in centimetres, and the integration converts to metres like every other country.

**Canada.** Any river gauge in Environment and Climate Change Canada's real-time [hydrometric data](https://api.weather.gc.ca/collections/hydrometric-realtime) (about 2,100 stations, run with the provinces and territories) that has reported a water level in the last few hours. Each is a device of type River gauge station (manufacturer Environment and Climate Change Canada) with the same entities as a Scottish station, and Discharge where the gauge reports flow. Levels are metres on the station's own datum, so they can't be compared between stations. Canada is not part of **Search all countries**, which covers Ireland, England, Scotland, Germany and Poland.

**France.** Any in-service river gauge in [Hub'Eau's hydrometry API](https://hubeau.eaufrance.fr/page/api-hydrometrie), which publishes the Vigicrues network's real-time readings. Add them from **Other countries**. Each is a device under a France device, with Water Level, Water Level Trend, Flood Stage, Flood Alert, the three threshold numbers, Station Information, Last Reading, Data Age and Data Stale, and Discharge where the gauge measures flow. Hub'Eau publishes no flood thresholds, so the flood entities stay unknown until you set your own. Levels are on each gauge's own zero.

**United States.** Any stream gauge in [USGS's real-time water data](https://api.waterdata.usgs.gov/) that reports a gage height or discharge, added from **Other countries**. Each is a device under a United States device, with the same entities as a French station. Heights and flows are converted from feet and cubic feet per second. Where [NOAA's National Water Prediction Service](https://water.noaa.gov/) has a gauge on the same USGS site with flood stages, the flood thresholds start from them: the first three of its action, minor, moderate and major stages that the gauge defines become Watch, Alert and Serious, and all four show on Station Information. Without NOAA stages the flood entities stay unknown until you set your own. USGS data are provisional.

**Czechia.** Any river gauge in [ČHMÚ's open hydrology data](https://opendata.chmi.cz/hydrology/now/), added from **Other countries**. Each is a device under a Czechia device, with the same entities as a French station. Levels are converted from centimetres. ČHMÚ's flood activity degrees 1, 2 and 3 become the starting Watch, Alert and Serious levels where the station has all three. The files change every 10 minutes at most, and ČHMÚ asks for no excessive downloading, so Czech stations update every 30 minutes and can't go faster.

**Luxembourg.** The river gauges in the [Administration de la gestion de l'eau's measured water levels](https://data.public.lu/en/datasets/niveau-deau/), added from **Other countries**. Each is a device under a Luxembourg device, with Water Level, Water Level Trend, Flood Stage, Flood Alert, the three threshold numbers, Station Information, Last Reading, Data Age and Data Stale. The file's times are Luxembourg local time and are converted. The levels file publishes no flood thresholds, so the flood entities stay unknown until you set your own. A gauge is left out of the search where the geoportail's station layer gives no position for it.

### Coastal and tidal stations

Some stations measure the sea, not a river: Irish stations named as ports, piers, quays or docks, such as Youghal Quay or Limerick Dock, and English gauges that report a tidal level. They work like any other station, but the level rises and falls with the tide twice a day.

- Water Level Trend shows the tide turning, not a river rising or falling.
- Flood thresholds on a tidal station describe the sea, not a river. Irish tidal stations usually have OPW alarm levels and a long daily record, so their thresholds start from those, not from the fixed fallback, and England's start from the station's stage scale. They are statistics, not tide or surge warnings: check them, and set your own for the height at which you want to be told.
- A station that reports a Water Level OD gives the level above Ordnance Datum, which is a fixed reference you can compare between stations.

---

## Installation

### Via HACS (recommended)

1. In Home Assistant, open **HACS** and search for "Water Levels".
2. Open it and select **Download**.
3. Restart Home Assistant.

On Home Assistant 2026.11 and later you can also find it in the Home Assistant Marketplace.

### Via HACS as a custom repository

Use this if the integration doesn't appear in the HACS search.

1. In Home Assistant, open **HACS → Integrations**
2. Click the three-dot menu → **Custom repositories**
3. Add `https://github.com/macuistin/ha-waterlevels` as an **Integration**
4. Search for "Water Levels" and install it
5. Restart Home Assistant

### Manual

1. Download or clone this repository
2. Copy the `custom_components/water_levels/` folder into your HA `config/custom_components/` directory
3. Restart Home Assistant

---

## Configuration

After installation and restart:

1. Go to **Settings → Devices & Services → Add Integration**
2. Search for **Water Levels**
3. Choose the country: **Ireland**, **England**, **Scotland**, **Germany**, **Poland**, **Canada**, **Other countries** or **Search all countries**
   - **Ireland**: choose how to find the station:
     - **Find stations near a location**: starts at your home location; drag the pin or change the radius, then pick from the stations in that area, closest first
     - **Browse by river**: pick a river, then a station on it. Stations you've already added are left out of the list.
     - **Enter a station number**: type the number (e.g. `14029`) or paste the station's page address from waterlevel.ie (e.g. `https://waterlevel.ie/0000014029/`)
   - **England**: the same pin and radius, then pick from the Environment Agency river gauges in that area, closest first
   - **Scotland**: the same, with SEPA's river gauges
   - **Germany**: the same, with PEGELONLINE's gauges (the search reaches up to 100 km)
   - **Poland**: the same, with IMGW-PIB's gauges
   - **Canada**: the same, with Environment and Climate Change Canada's river gauges. Only stations that have reported a level in the last few hours can be added
   - **Other countries**: pick the country and read who publishes its data and under what licence. Then use the same pin and radius and tick one or more stations. All of a country's stations sit under one entry for that country, and its stations' devices sit under the country's device. To add another station later, use **Add station** on that country's entry. Each country entry has one set of options, which apply to all its stations
   - **Search all countries**: the same pin and radius, searching Ireland, England, Scotland, Germany, Poland and every other country except Canada together, so a search near a border finds stations on both sides. The list is closest first and each station shows its country
4. The integration detects available sensors and creates a device

To add more stations, repeat from step 1. Each Irish, English or Scottish station is a separate integration entry and device. A station in another country is added to that country's entry.

| Setup field | What to enter |
|---|---|
| Country | One of the other countries, which keep all their stations under one entry |
| Location | The area to search for stations. Starts at your home location with a 15 km radius |
| River | The river or catchment the gauge is on, as waterlevel.ie lists it |
| Station | A gauge on that river, or in that area. Stations you've already added are left out |
| Stations | One or more gauges in that area, for another country's entry. Stations you've already added are left out |
| Station number or address | The number from the station's waterlevel.ie page (`14029`, or `0000014029`), or the page's address |

The flood thresholds are set on the device page after setup. Each station also has options, under **Settings → Devices & Services → Water Levels → Configure**:

| Option | Default | What it does |
|---|---|---|
| Update interval | 15 min (30 min for Scotland) | How often the station reads new data. 15 minutes is the shortest allowed for Irish, English, German and Polish stations, as the OPW and Environment Agency ask and as the German and Polish gauges report; Scottish stations can't go below 30 minutes, because of SEPA's daily allowance |
| Mark data as stale after | 3 h | How long without a reading before Data Stale turns on and each reading's `stale` attribute becomes `true` |
| Turn Flood Alert on from | Watch | The lowest flood stage that turns Flood Alert on: Watch, Alert or Serious |
| Check the station for new sensors | off | Looks up the station's sensors again and adds any new ones, for example after the OPW adds a temperature probe. Irish stations only |

Saving the options reloads the station.

Find station numbers and rivers at [waterlevel.ie/group/list](https://waterlevel.ie/group/list/).

---

## How the data is updated

**England.** Every 15 minutes, the integration reads the Environment Agency's latest-readings feed, which holds the newest reading of every measure on every station. It is downloaded at most once every 15 minutes and shared by all your England stations, as the API asks, rather than one request per station. Each station also reads its last few hours of Water Level to work out the trend, and uses whichever reading is newer. Flood thresholds start from the stage scale the Environment Agency publishes for the station, read once when it is added: Watch and Alert sit halfway and four fifths of the way from the top of the station's typical range to its highest recent level, and Serious is that highest recent level. They are starting points; set your own on the device page. A station with no stage scale has no default thresholds, so Flood Stage and Flood Alert show unknown until you set them. Water levels are on the station's own datum, so the figures are not comparable between stations. Outages and stale readings behave as below.

**Scotland.** Every 30 minutes (not 15, because of SEPA's daily allowance), each station reads its last 3 hours of Water Level (and Discharge, where it has it) from SEPA's time series service in one request, uses the newest reading and works out the trend from the rest. SEPA publishes no alarm levels, so flood thresholds start from the station's own record: the levels its daily mean exceeds 5%, 1% and 0.1% of the time become Watch, Alert and Serious. They are read once, from the station's whole daily record, and kept; if that fails it is tried again next time Home Assistant starts. A station with less than a year of history has no default thresholds, so Flood Stage and Flood Alert show unknown until you set them. SEPA limits anonymous access by IP address to a daily allowance of 5,000 credits; each update costs about one, so a station uses about 50 a day, but many stations or other users of the same address could use it up. The setup step for Scottish stations says so. Readings are then kept as stale, as below.

**Germany.** Every 15 minutes, each station reads its newest Water Level and Discharge from PEGELONLINE in one request, and its last 3 hours of Water Level in another to work out the trend; it uses whichever Water Level is newer. PEGELONLINE reports in centimetres, which the integration converts to metres. Flood thresholds start from the gauge's navigation marks, read once when the station is added: Watch is Marke I (where high water starts to affect shipping), Serious is Marke II or the highest navigable level (where shipping stops), whichever is higher, and Alert is halfway between. They are starting points, not flood warnings; set your own on the device page. Few gauges have the marks (58 of 669 when this was written), so most have no default thresholds and Flood Stage and Flood Alert show unknown until you set them. PEGELONLINE states no request limit. Outages and stale readings behave as below.

**Poland.** Every 15 minutes, each station reads its newest Water Level and Discharge from IMGW-PIB in one small request. IMGW publishes the newest reading only, so the trend is worked out from the readings seen since Home Assistant started, and shows unknown until there are enough of them (IMGW updates most gauges about hourly). IMGW's timestamps carry no time zone and are read as UTC, which matches their age in the winter data checked; if a gauge's readings look an hour or two old in summer, report it. Flood thresholds start from IMGW's warning level (Watch) and alarm level (Alert), read once when the station is added. IMGW has no third level, so Serious has no default. About two thirds of gauges publish both (599 of 890 when this was written); the others have no default thresholds, and Flood Stage and Flood Alert show unknown until you set them. Outages and stale readings behave as below.

**Canada.** Every 15 minutes, each station reads its last few hours of Water Level (and Discharge, where it reports flow) from Environment and Climate Change Canada's real-time hydrometric API in one request, uses the newest reading and works out the trend from the rest. The gauges report about every 5 to 15 minutes, and the API publishes no rate limit, so 15 minutes keeps requests low. The service publishes no alarm levels, so flood thresholds start from the station's own record, as for Scotland: the levels its daily mean exceeds 5%, 1% and 0.1% of the time become Watch, Alert and Serious. They are read once, from up to the last 10,000 daily means, and kept. A station with less than a year of history has no default thresholds, so Flood Stage and Flood Alert show unknown until you set them. Real-time data is provisional and can be revised later, and a gauge may be out of service for ice or maintenance, in which case readings are kept as stale, as below.

**Ireland.** Every 15 minutes, the integration reads OPW's latest-readings file, which holds the newest reading of every sensor on every station. It is downloaded at most once every 15 minutes and shared by all your stations, so adding more stations doesn't add more of these downloads. For Water Level, each station also reads its last 7 days to work out `week_min` and `week_max`, and uses whichever reading is newer. A sensor missing from the shared file falls back to that station's readings for today, then for the last 7 days. The daily mean, min and max come from the station's summary file, which waterlevel.ie updates once a day, so they describe yesterday; it is re-read at most once an hour. Discharge is read from the station's OPW Hydro-Data week of flow readings at each update, and Flow Percentile is worked out from it with the station's flow percentiles, which are read once when the station is set up. Coordinates come from the waterlevel.ie station map when the station is added. The station's Hydro-Data history, used to suggest thresholds, is read once when the station is added; if that fails it is tried again next time Home Assistant starts.

The flood stage and Flood Alert are worked out in Home Assistant from the latest Water Level and your thresholds; changing a threshold updates them straight away without a download.

If waterlevel.ie can't be reached or a gauge stops reporting, the sensors keep showing their last reading, however long the outage. Each one has a `last_reported` attribute (when that reading was taken) and a `stale` attribute, and Last Reading and Data Age show the same for the station. Once the station has sent nothing for 3 hours (an option, see Configuration), Data Stale turns on and `stale` becomes `true`; the values stay until a new reading arrives. Flood Stage and Flood Alert also carry `last_reported` and `stale` from the water level they use, so an automation can ignore an old reading. Entities are only unavailable if the station has never been read. The integration logs the outage once and logs again when it recovers. If only the water level is missing, Flood Stage and Flood Alert show unknown rather than "normal". A station that has sent no reading for 30 days raises a repair issue in **Settings → System → Repairs** suggesting you remove it, as it has most likely been decommissioned. The issue clears itself if the station reports again.

---

## Dashboard example

A history graph of the water level with its three thresholds shows at a glance how close the river is to each stage. Replace `graiguenamanagh` with your station's entity names:

```yaml
type: vertical-stack
cards:
  - type: history-graph
    title: Graiguenamanagh
    hours_to_show: 72
    entities:
      - entity: sensor.graiguenamanagh_water_level
        name: Level
      - entity: number.graiguenamanagh_watch_level
        name: Watch
      - entity: number.graiguenamanagh_alert_level
        name: Alert
      - entity: number.graiguenamanagh_serious_level
        name: Serious
  - type: glance
    entities:
      - entity: sensor.graiguenamanagh_flood_stage
        name: Stage
      - entity: sensor.graiguenamanagh_water_level_trend
        name: Trend
      - entity: sensor.graiguenamanagh_last_reading
        name: Updated
        format: relative
```

---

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

---

## Automation examples

Notify when the river reaches the alert stage:

```yaml
automation:
  - alias: River at alert level
    triggers:
      - trigger: state
        entity_id: sensor.graiguenamanagh_flood_stage
        to: ["alert", "serious"]
    actions:
      - action: notify.mobile_app_my_phone
        data:
          title: River level
          message: >
            {{ state_attr(trigger.entity_id, 'friendly_name') }} is
            {{ trigger.to_state.state }}
            ({{ states('sensor.graiguenamanagh_water_level') }} m).
```

Notify when the river is rising quickly past the watch level:

```yaml
automation:
  - alias: River rising above watch level
    triggers:
      - trigger: state
        entity_id: binary_sensor.graiguenamanagh_flood_alert
        to: "on"
    conditions:
      - condition: state
        entity_id: sensor.graiguenamanagh_water_level
        attribute: trend
        state: rising
    actions:
      - action: notify.notify
        data:
          message: The river is above its watch level and still rising.
```

Warn when a gauge has stopped reporting:

```yaml
automation:
  - alias: Gauge offline
    triggers:
      - trigger: state
        entity_id: binary_sensor.graiguenamanagh_data_stale
        to: "on"
    actions:
      - action: notify.notify
        data:
          message: The Graiguenamanagh gauge has not reported for 3 hours.
```

---

## Known limitations

- Levels are relative to each station's own datum, so 2 m at one station says nothing about 2 m at another. Use Water Level OD to compare stations (Irish stations only).
- Scotland stations have no Flow Percentile or daily summaries. SEPA's anonymous access has a daily allowance, shared by everything on your IP address, and SEPA has not said whether regular polling is welcome, so Scottish stations update every 30 minutes; if you hit the limit, the sensors keep their last readings and flag them stale.
- German and Polish stations have no Flow Percentile, daily summary sensors, battery or signal sensors. Home Assistant's own IMGW-PIB integration also has a hydrological alert entity, which this one doesn't. Use it beside this one if you want that. Few German gauges, and about a third of Polish ones, have default thresholds.
- Each source gets every measurement its API publishes in a unit this integration knows. A few the sources publish are left out because they say nothing about the unit or meaning: PEGELONLINE's flow direction (unit `MGN`), and a handful of OPW sensors on one or two stations (rainfall intensity, total dissolved solids, a second temperature and some retired probes) whose units waterlevel.ie doesn't publish. Environment and Climate Change Canada publishes only level and discharge. Ask for one on the [issue tracker](https://github.com/macuistin/ha-waterlevels/issues) if you need it.
- Ice and vegetation cover come from IMGW's observers, who record them now and then, not every hour. Ice Cover shows unknown when its observation is over 2 days old and the vegetation covers when theirs is over 30 days old. The ice code is read as tenths of the surface, as Home Assistant's own IMGW-PIB integration does; IMGW's own legend has not been checked.
- England stations have no Flow Percentile, daily summary sensors, battery or signal sensors, because the Environment Agency doesn't publish them in the real-time API. The service is in beta, comes with no guarantee and must not be used where safety depends on it.
- Suggested thresholds come from daily means and the station's own record, and stations with less than a year of history fall back to defaults from one River Barrow station. Check them before relying on Flood Alert.
- Temperature (Ireland) is the gauge housing's temperature, not the water's. Water Temperature (England, Germany and Poland) is the water's.
- Gauges report every 15 minutes, and readings can arrive late or be revised by the OPW, so the latest value can be up to about half an hour old.
- The river and station lists during setup are read from waterlevel.ie's web pages. If the site's layout changes, browsing by river can fail; adding by station number still works.
- Each station with a Water Level still downloads its own week of readings every 15 minutes (plus its summary hourly). The latest readings themselves are shared across all stations.

---

## Troubleshooting

**Values look frozen.** The station has sent no reading for a while, or waterlevel.ie can't be reached, so the sensors show the last reading. Data Stale, Last Reading, Data Age and each sensor's `last_reported` attribute show how old it is. Check [the station's page](https://waterlevel.ie/hydro-data/) in a browser. The values update on their own at the next successful update. A station that had already stopped reporting when you added it still sets up this way, showing its last reading with Data Stale on.

**"Could not load the river list".** waterlevel.ie's river pages didn't load. Try again later, or choose **Enter a station number** instead.

**"No sensor data found for that station".** The number doesn't match a station that publishes data. Copy the address from the station's page on waterlevel.ie and paste it in.

**Flood Stage is wrong for my river.** The thresholds are set per station on the device page. Compare them with the `suggested_value` attribute, and set what matches your stretch of river.

**Temperature, Battery Voltage or Signal Strength is missing.** They're disabled by default. Enable them from the device page.

**Something else.** Download diagnostics from **Settings → Devices & Services → Water Levels → ⋮ → Download diagnostics**, turn on debug logging from the same menu, reproduce the problem, and attach both to an [issue](https://github.com/macuistin/ha-waterlevels/issues).

---

## Removing the integration

1. Go to **Settings → Devices & Services → Water Levels**.
2. For each station, open the **⋮** menu and choose **Delete**. This removes the station's device and entities.
3. To remove the code as well, uninstall **Water Levels** in HACS (or delete `config/custom_components/water_levels/` for a manual install), then restart Home Assistant.

---

## Data & Attribution

Every reading comes from a public service run by someone else. This integration is not made, endorsed or supported by any of them, and it does not use their logos. Each provider has its own licence and rules, summarised here. Check the linked terms before relying on them, because providers can change them.

| Country | Provider | Licence | Account or key | Attribution asked | Request limits | Use limits |
| --- | --- | --- | --- | --- | --- | --- |
| Ireland | waterlevel.ie (OPW) | CC BY 4.0 | None | Yes | Poll no more than every 15 minutes | None stated beyond the API terms |
| England | Environment Agency | Open Government Licence v3.0 | None | Yes | One shared latest-readings call every 15 minutes | Beta service, no guarantee of availability, not for safety-critical use |
| Scotland | SEPA | Open Government Licence | None | Yes (copyright line) | 5,000 credits a day per IP address without a key | Unvalidated data |
| Germany | PEGELONLINE (WSV) | Data licence Germany, Zero, version 2.0 | None | No | None published | None. Only about the last 31 days are served |
| Poland | IMGW-PIB | IMGW terms of use | None | Yes, on every entity, and a note that the data is processed | None published | Free to use for any purpose under the terms |
| Canada | Environment and Climate Change Canada | ECCC Data Services End-use Licence v2.1.1 | None | Yes | None published | Real-time data is provisional and may be revised |

None of these need an account or key today, so there is nothing to sign up for. **Wales** is not supported: Natural Resources Wales needs a per-user key and does not publish a public endpoint.

### Ireland

Data provided by [waterlevel.ie](https://waterlevel.ie), operated by the [Office of Public Works (OPW)](https://www.opw.ie), Ireland. Licensed under [Creative Commons Attribution 4.0 (CC BY 4.0)](https://creativecommons.org/licenses/by/4.0/).

Suggested attribution: *Contains Irish Public Sector Information licensed under a Creative Commons Attribution 4.0 International (CC BY 4.0) licence (source http://waterlevel.ie — provided by the Office of Public Works.)*

Please do not poll more frequently than every 15 minutes, which is what this integration does. See [waterlevel.ie/page/api](https://waterlevel.ie/page/api/) for the full API terms.

### England

This uses Environment Agency flood and river level data from the real-time data API (Beta). © Environment Agency copyright and/or database right. Licensed under the [Open Government Licence v3.0](https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/).

The API asks clients to read the latest-readings feed once every 15 minutes rather than crawl every station, which is what this integration does. It is a beta service with no guarantee of availability, and not for safety-critical use. See the [API reference](https://environment.data.gov.uk/flood-monitoring/doc/reference).

### Scotland

Contains SEPA data © Scottish Environment Protection Agency and database right. Licensed under the [Open Government Licence](https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/).

SEPA gives anonymous access a daily allowance of 5,000 credits per IP address, so stations update every 30 minutes. Many stations, or other users of the same address, can use it up. The data is not validated. See [SEPA's time series API terms](https://timeseriesdoc.sepa.org.uk/api-documentation/before-you-start/what-controls-there-are-on-access).

### Germany

Data from PEGELONLINE, provided by the Wasserstraßen- und Schifffahrtsverwaltung des Bundes (WSV). Licensed under the [Data licence Germany, Zero, version 2.0](https://www.govdata.de/dl-de/zero-2-0), which needs no attribution. See [PEGELONLINE's terms of use](https://www.pegelonline.wsv.de/gast/nutzungsbedingungen). Levels are converted from centimetres to metres.

### Poland

Źródłem pochodzenia danych jest Instytut Meteorologii i Gospodarki Wodnej – Państwowy Instytut Badawczy. (The source of the data is the Institute of Meteorology and Water Management – National Research Institute.)

IMGW's terms ask for this sentence wherever its data is shown, so every Polish entity carries it, and for a note when the data is processed. The integration processes it: it converts levels from centimetres to metres, and works out the trend and the flood stage itself. See [IMGW-PIB's public data terms](https://danepubliczne.imgw.pl/).

### Canada

Data Source: Environment and Climate Change Canada. Real-time hydrometric data is used under the [ECCC Data Services End-use Licence](https://eccc-msc.github.io/open-data/licence/readme_en/), which allows worldwide, royalty-free use and asks for that attribution. The data is provisional and unverified.

The service publishes no rate limit, so stations update every 15 minutes to keep requests low.

**France.** Source: Hub'Eau, Eaufrance and the Vigicrues flood forecasting service. Licensed under the [Licence Ouverte 2.0](https://www.etalab.gouv.fr/licence-ouverte-open-licence/). Hub'Eau updates its data every few minutes. This integration reads one request for all your French stations every 15 minutes.

**United States.** Credit: U.S. Geological Survey. Licence: Public domain (US government work). USGS-authored data are in the public domain, and the [National Weather Service](https://www.weather.gov/disclaimer) says its information is too, as long as it is not presented as official or as endorsed by NOAA. USGS data are provisional and subject to revision. This integration reads one request for all your US stations every 15 minutes.

**Czechia.** Source: Czech Hydrometeorological Institute (ČHMÚ). Licence: CC BY 4.0 and ČHMÚ's terms of use, which ask for credit to ČHMÚ, not changing the meaning of the data, no suggestion of ČHMÚ's endorsement or use of its logos, no excessive automated downloading, and no use of the data to issue warnings. This integration shows readings for information only and is not a warning service. See ČHMÚ's [terms of use](https://www.chmi.cz/files/portal/docs/hydro/denni_data/Podminky_uziti.pdf).

**Luxembourg.** Source: Administration de la gestion de l'eau, Luxembourg (data.public.lu). Licence: CC0. Readings are indicative, as the Luxembourg flood portal [inondations.lu](https://www.inondations.lu/) says.

---

## Changes

What each release changed is in [CHANGELOG.md](CHANGELOG.md).

---

## Contributing

Issues and PRs welcome. Do you know a river or water level data source we don't cover yet? [Suggest a data source](https://github.com/macuistin/ha-waterlevels/issues/new?template=new-data-source.yml), or [request a feature](https://github.com/macuistin/ha-waterlevels/issues/new?template=feature-request.yml). Other reports go on the [issue tracker](https://github.com/macuistin/ha-waterlevels/issues).

Run the same checks as CI before opening a PR:

```bash
pip install -r requirements_test.txt
ruff check . && ruff format --check .
mypy
pytest --cov
```

The repository holds the Platinum tier of the Home Assistant quality scale and meets the HACS
standard. [CLAUDE.md](CLAUDE.md) lists the rules each change keeps, and
[quality_scale.yaml](custom_components/water_levels/quality_scale.yaml) says how each rule is met.
More on the project is in the [docs folder](docs/README.md).

CI also runs [hassfest](https://developers.home-assistant.io/blog/2020/04/16/hassfest/) and the [HACS action](https://hacs.xyz/docs/publish/action/), and runs the tests against the minimum Home Assistant version in `hacs.json` as well as the latest release.

## Support the project

The integration is free and works the same without this. If it is useful to you, you can support its development through [Buy Me a Coffee](https://buymeacoffee.com/macuistin).

[![Buy Me a Coffee](https://cdn.buymeacoffee.com/buttons/v2/default-yellow.png)](https://buymeacoffee.com/macuistin)
