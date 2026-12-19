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

A custom Home Assistant integration that pulls real-time river gauge data from [waterlevel.ie](https://waterlevel.ie), operated by the Irish Office of Public Works (OPW), from the [Environment Agency](https://environment.data.gov.uk/flood-monitoring/doc/reference) for England, from [SEPA](https://timeseriesdoc.sepa.org.uk/) for Scotland, from [PEGELONLINE](https://www.pegelonline.wsv.de/) of the German federal waterways authority (WSV) for Germany, from [IMGW-PIB](https://danepubliczne.imgw.pl/) for Poland, from [Environment and Climate Change Canada](https://api.weather.gc.ca/) for Canada, from [Hub'Eau (Eaufrance)](https://hubeau.eaufrance.fr/) for France, from [USGS](https://waterdata.usgs.gov/) for the United States, from [ČHMÚ](https://www.chmi.cz/) for Czechia, from the [Administration de la gestion de l'eau](https://eau.gouvernement.lu/) for Luxembourg, from the [Lietuvos hidrometeorologijos tarnyba](https://www.meteo.lt/) (the Lithuanian Hydrometeorological Service, LHMT) for Lithuania, and from the [Suomen ympäristökeskus](https://www.syke.fi/en) (the Finnish Environment Institute, SYKE) for Finland, and from [Rijkswaterstaat](https://www.rijkswaterstaat.nl/en) for the Netherlands, and from [SMHI](https://www.smhi.se/en) (the Swedish Meteorological and Hydrological Institute) for Sweden, and from the [Federal Office for the Environment FOEN](https://www.bafu.admin.ch/bafu/en/home.html) for Switzerland, and from [Danmarks Miljøportal](https://vandah.miljoeportal.dk/) (the Danish Environmental Portal, VanDa) for Denmark, and from the [Norwegian Water Resources and Energy Directorate (NVE)](https://www.nve.no/english/) for Norway, and from [Natural Resources Wales](https://naturalresources.wales/) for Wales, and from [Waterinfo.be](https://waterinfo.vlaanderen.be/) (the Flemish water managers, with the Flanders Environment Agency, VMM) for Flanders, and from the [Service public de Wallonie (SPW)](https://hydrometrie.wallonie.be/) for Wallonia, and from the [Slovenian Environment Agency (ARSO)](https://www.arso.gov.si/en/) for Slovenia, and from [ARPA Lombardia](https://www.arpalombardia.it/) (the Lombardy regional environmental protection agency) for Lombardy in Italy, and from [IDEAM](https://www.ideam.gov.co/) (the Colombian Institute of Hydrology, Meteorology and Environmental Studies) for Colombia.

> **Unofficial.** This is a community-built integration. It is not made, endorsed or supported by waterlevel.ie, the Office of Public Works, the Environment Agency, SEPA, the WSV (PEGELONLINE), IMGW-PIB, Environment and Climate Change Canada or Hub'Eau (Eaufrance), USGS, NOAA, ČHMÚ, the Administration de la gestion de l'eau, the Lithuanian Hydrometeorological Service, SYKE, Rijkswaterstaat, SMHI, the Federal Office for the Environment FOEN, Danmarks Miljøportal, NVE, Natural Resources Wales, Waterinfo.be, the Service public de Wallonie, the Slovenian Environment Agency ARPA Lombardia or IDEAM; it only reads the open data they publish. Report problems with the integration on this repository's [issue tracker](https://github.com/macuistin/ha-waterlevels/issues), not to them.

Each gauge station becomes a **device** in Home Assistant with all its sensors, flood alerts, and threshold controls grouped underneath.

> [!WARNING]
> **This is not a flood warning service.** Readings can be late, missing or wrong, and the flood stages here come from thresholds you set (or ones suggested from past data), not from any official assessment. For flood warnings, use your country's official service (linked under [Supported stations](#supported-stations)) and follow advice from your local authority.

## Use cases

- Get a phone notification when the river near your home, farm or business passes a level you choose.
- Check whether a river is safe to paddle, fish or walk beside before you set off.
- Chart river levels next to rainfall from a weather integration to see how fast a catchment responds.
- Show gauges on a map card, or watch a remote gauge's battery and signal.

---

## Features

- Add river gauges from 23 countries and regions: Ireland, England, Scotland, Wales, Germany, Poland, Canada, France, the United States, Czechia, Luxembourg, Lithuania, Finland, the Netherlands, Sweden, Switzerland, Denmark, Norway, Flanders, Wallonia, Slovenia, Lombardy (Italy) and Colombia. See [Supported stations](#supported-stations) for what each one offers. Norway and Wales need your own free API key
- Find stations near your home (or any location), search by river (Barrow, Shannon, Boyne, etc.) then pick a station, or enter a station number directly
- Auto-detects which sensors are available for each station
- Sensors poll every 15 minutes (matching the gauge update frequency), reading one shared OPW latest-readings file for all your stations to keep requests to waterlevel.ie low
- Add as many stations as you like — each becomes its own device
- No YAML configuration required
- Setup and entity names in English, Irish, Welsh, German, Polish, French, Spanish, Italian, Dutch, Czech and Swedish (all but English are machine-drafted and need review by a fluent speaker)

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
| Station Information | — | Diagnostic: where the default thresholds came from (`alarm_levels`, `stage_scale`, `gauge_marks`, `flood_stages`, `flood_degrees`, `history` or `fallback`), with the station's details, alarm levels and default levels as attributes |
| Flood Stage | — | Current flood stage: `normal`, `watch`, `alert`, or `serious` |
| Water Level Trend | m/h | How fast the level is rising (positive) or falling (negative), fitted over the last 3 hours of readings |
| Discharge | m³/s | River flow. Ireland's comes from [OPW Hydro-Data](https://waterlevel.ie/hydro-data/), only at stations where the OPW still reports flow. Other countries publish it at the gauges that measure it; each country's section under [Supported stations](#supported-stations) says which |
| Flow Percentile | % | Where the current discharge sits in the station's flow record: 50 is the median, 90 means the river is flowing more than it does on 90% of days. See [Flow percentile](#flow-percentile). Only at stations with a flow record |
| Water Temperature | °C | The water's temperature, at gauges that measure it: Germany, England, Poland, the United States, Czechia, Lithuania, the Netherlands, Switzerland, Norway, Flanders and Slovenia |
| Air Temperature | °C | England and Germany, at stations with an air probe. Disabled by default |
| Oxygen | mg/L | Dissolved oxygen. Germany, the United States, Switzerland and Flanders, at gauges that measure it |
| pH | — | Acidity of the water. Germany, the United States, Switzerland and Flanders, at gauges that measure it |
| Conductivity, Turbidity | µS/cm, FNU | Conductivity: Germany, the United States, Switzerland and Flanders. Turbidity: Germany and the United States. At gauges that measure them. Disabled by default |
| Water Speed | m/s | How fast the water flows past the gauge. Germany and Flanders, at a few gauges. Disabled by default |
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

Every gauge measures from its own datum, so one set of defaults can't fit every station. When you add a station, the integration reads its full daily record from [OPW Hydro-Data](https://waterlevel.ie/hydro-data/) once, lines it up with the live readings, and suggests thresholds in the same units as Water Level. Each threshold entity shows its `suggested_value` attribute, and Flood Stage shows the station's `typical_level_m` (median daily mean) and `record_daily_mean_m`. Stations with less than a year of Hydro-Data history, or whose history can't be lined up with the live readings, have no thresholds, so Flood Stage is unknown until you set your own.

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

### Levels from other countries

Several countries publish reference levels for their gauges, such as Flanders, Wallonia, Slovenia, Poland, German navigation marks and NOAA's flood stages in the United States. They are shown as attributes on Station Information, in metres on the same scale as Water Level, and the ones a country maps to Watch, Alert and Serious are its default thresholds. Each country's section under [Supported stations](#supported-stations) says which levels it uses.

### Default thresholds from alarm levels

You shouldn't have to research your river's flood levels. OPW publishes alarm levels for most stations, and the integration uses them as the starting Watch, Alert and Serious thresholds, shifted onto the staff gauge like the other levels:

| Threshold | Default |
|---|---|
| Watch | The level exceeded 1% of the time (about bankfull) |
| Alert | The median of the station's yearly highest levels, a typical big flood |
| Serious | The highest yearly maximum on record |

OPW does not publish levels named alert or warning, so this mapping is the integration's own choice. At Graiguenamanagh on the Barrow it gives about 1.40, 1.47 and 2.52 m, where OPW's notes put bankfull at 1.4 m and the record flow at 2.52 m. A threshold you set yourself always wins. A station needs all three alarm levels to use them; otherwise it uses the suggestions from its daily record (see Number Entities), and failing that none (Flood Stage is unknown until you set your own). The **Station Information** diagnostic sensor shows which: its state is `alarm_levels`, `history` or `fallback`, and its attributes hold the station details, the alarm levels and the `default_watch_level_m`, `default_alert_level_m` and `default_serious_level_m`. Existing stations keep the thresholds they already have. These are statistics, not flood warnings.

### Map Support

All entities expose `latitude` and `longitude` as state attributes. Stations appear automatically on Home Assistant map cards without any extra configuration.

---

## Supported stations

| Country | Source | Stations | Updates | Default thresholds from | Official flood warnings |
| --- | --- | --- | --- | --- | --- |
| [Ireland](#ireland) | [waterlevel.ie](https://waterlevel.ie), OPW | About 500 | 15 min | OPW alarm levels, else the station's record | [floodinfo.ie](https://www.floodinfo.ie/), [Met Éireann](https://www.met.ie/warnings) |
| [England](#england) | [Environment Agency](https://environment.data.gov.uk/flood-monitoring/doc/reference) | River and tidal gauges | 15 min | The station's stage scale | [GOV.UK](https://check-for-flooding.service.gov.uk/) |
| [Scotland](#scotland) | [SEPA](https://timeseriesdoc.sepa.org.uk/) | River gauges | 30 min | The station's record | [SEPA](https://www.sepa.org.uk/environment/water/flooding/) |
| [Germany](#germany) | [PEGELONLINE](https://www.pegelonline.wsv.de/webservice/ueberblick), WSV | Federal waterways | 15 min | Navigation marks (few gauges) | [Your state's flood centre](https://www.hochwasserzentralen.de/) |
| [Poland](#poland) | [IMGW-PIB](https://danepubliczne.imgw.pl/) | Gauges with a level | 15 min | IMGW warning and alarm levels (two thirds of gauges) | [IMGW-PIB](https://hydro.imgw.pl/) |
| [Canada](#canada) | [Environment and Climate Change Canada](https://api.weather.gc.ca/collections/hydrometric-realtime) | About 2,100 | 15 min | The station's record | [Weather alerts](https://weather.gc.ca/warnings/index_e.html), your province |
| [France](#france) | [Hub'Eau (Eaufrance)](https://hubeau.eaufrance.fr/page/api-hydrometrie) | Vigicrues network | 15 min | None published | [Vigicrues](https://www.vigicrues.gouv.fr/) |
| [United States](#united-states) | [USGS](https://api.waterdata.usgs.gov/), flood stages from [NOAA](https://water.noaa.gov/) | Stream gauges | 15 min | NOAA flood stages, where the gauge has them | [National Weather Service](https://www.weather.gov/) |
| [Czechia](#czechia) | [ČHMÚ](https://opendata.chmi.cz/hydrology/now/) | River gauges | 30 min | None: no flood alerts for Czechia (ČHMÚ's terms) | [ČHMÚ](https://hydro.chmi.cz/hpps/) |
| [Luxembourg](#luxembourg) | [Administration de la gestion de l'eau](https://data.public.lu/en/datasets/niveau-deau/) | River gauges with a position | 15 min | None published | [inondations.lu](https://www.inondations.lu/) |
| [Lithuania](#lithuania) | [LHMT](https://api.meteo.lt/), Lietuvos hidrometeorologijos tarnyba | About 100 river gauges | 30 min | None published | [LHMT](https://www.meteo.lt/) |
| [Finland](#finland) | [SYKE](https://www.syke.fi/en), Suomen ympäristökeskus | About 1,270 gauges in use (levels, mostly of lakes, and flows) | 3 h (one value a day) | None published | [SYKE](https://www.vesi.fi/) |
| [Netherlands](#netherlands) | [Rijkswaterstaat](https://www.rijkswaterstaat.nl/en), WaterWebservices | About 900 locations (rivers, canals, lakes and the coast) | 15 min | None published | [Rijkswaterstaat](https://waterinfo.rws.nl/) |
| [Sweden](#sweden) | [SMHI](https://opendata.smhi.se/apidocs/hydroobs/) | About 265 stations with a discharge | 15 min | None published | [SMHI](https://www.smhi.se/en/weather/warnings) |
| [Switzerland](#switzerland) | [FOEN](https://www.hydrodaten.admin.ch/en/), through the unofficial [Existenz](https://api.existenz.ch/) API | Federal gauges that report a level or flow | 15 min | None published | [hydrodaten.admin.ch](https://www.hydrodaten.admin.ch/en/) |
| [Denmark](#denmark) | [Danmarks Miljøportal](https://vandah.miljoeportal.dk/), VanDa | About 1,200 river, lake and coastal gauges | 15 min | None published | [Danmarks Miljøportal](https://vandah.miljoeportal.dk/) |
| [Norway](#norway) | [NVE](https://hydapi.nve.no/UserDocumentation/), HydAPI (needs your own free API key) | River gauges with a level or discharge | 30 min (hourly values) | None published | [Sildre](https://sildre.nve.no/) |
| [Wales](#wales) | [Natural Resources Wales](https://api-portal.naturalresources.wales/) (needs your own free API key) | River gauges with a level | 15 min | None published | [Rivers and seas](https://rivers-and-seas.naturalresources.wales/) |
| [Flanders](#flanders) | [Waterinfo.be](https://waterinfo.vlaanderen.be/), the KiWIS download service | About 1,000 gauges with a level | 15 min | Alarm levels where published | [Waterinfo.be](https://waterinfo.vlaanderen.be/) |
| [Wallonia](#wallonia) | [SPW](https://hydrometrie.wallonie.be/), hydrometry portal | About 190 gauges with a level | 10 min data, read every 15 min | Alarm thresholds where published | [Hydrométrie](https://hydrometrie.wallonie.be/) |
| [Colombia](#colombia) | [IDEAM](https://www.ideam.gov.co/), raw river levels on the national open data portal | About 180 river gauges with a level | Data a day or two old, read every 3 hours | None published | [IDEAM](https://www.ideam.gov.co/) |
| [Lombardy](#lombardy) | [ARPA Lombardia](https://www.dati.lombardia.it/), the region's open data portal | About 80 river gauges with a level, a third also with a discharge | 10 min data, read every 15 min | None published | [dati.lombardia.it](https://www.dati.lombardia.it/) |
| [Slovenia](#slovenia) | [ARSO](https://www.arso.gov.si/en/), latest river data | About 190 gauges with a level or flow | 30 min | Flood levels where published | [ARSO](https://www.arso.gov.si/en/) |

Every station is a device of type River gauge station (manufacturer: its source) with Water Level, Water Level Trend, Flood Stage, Flood Alert, the three threshold numbers, Station Information, Last Reading, Data Age and Data Stale, plus Discharge where the gauge measures flow. Irish stations also have the extra sensors in the [sensor table](#sensors). Levels are in metres on each gauge's own datum unless a country says otherwise. Where the station's record gives no default thresholds, Flood Stage and Flood Alert show unknown until you set your own. Czech stations have no Flood Stage, Flood Alert or threshold numbers (see [Czechia](#czechia)). Outages and stale readings behave as in [How the data is updated](#how-the-data-is-updated).

### Ireland

- **Stations:** any gauge published on [waterlevel.ie](https://waterlevel.ie/hydro-data/), the OPW's network. Gauges run by other bodies (for example the EPA) are included only where waterlevel.ie publishes them. Most have a water level. Many also report temperature, battery and signal, and a few have a back-up logger or a salinity probe.
- **Updates:** every 15 minutes, from one OPW latest-readings file shared by all your stations. Each station also reads its last 7 days of level for `week_min`, `week_max` and the trend, and uses the newer reading. Daily mean, min and max come from a summary file that waterlevel.ie updates daily, so they describe yesterday. Discharge and Flow Percentile come from OPW Hydro-Data. Coordinates and the station's history, used to suggest thresholds, are read once when you add it.
- **Thresholds:** OPW's alarm levels, else suggestions from the station's daily record, else none, and Flood Stage is unknown until you set your own.
- **Limits:** each station downloads its own week of readings every 15 minutes. The river and station lists are read from waterlevel.ie's web pages, so browsing by river can fail if the site changes, but adding by station number still works. A few sensors on one or two stations (rainfall intensity, total dissolved solids, a second temperature, retired probes) are left out because waterlevel.ie doesn't publish their units.

### England

- **Stations:** any river gauge in the Environment Agency's real-time flood-monitoring API that reports a level, including tidal gauges. Also Downstream Water Level, Rainfall, Wind Speed, Wind Direction, Water Temperature, Air Temperature and Water Speed where the station measures them. No Water Level OD, daily summaries, battery, signal or Flow Percentile.
- **Updates:** every 15 minutes, from the latest-readings feed shared by all your England stations (fetched at most once every 15 minutes, as the API asks). Each station also reads its last few hours of level for the trend.
- **Thresholds:** from the station's published stage scale: Watch and Alert sit halfway and four fifths of the way from the top of its typical range to its highest recent level, and Serious is that highest level. Stations with no stage scale have none.
- **Limits:** the service is in beta, has no guarantee, and must not be used where safety depends on it.

### Scotland

- **Stations:** any river gauge in SEPA's time series service that reports a level, with Discharge where SEPA derives a flow and Rainfall at stations with a rain gauge. Levels are metres above Ordnance Datum. No Flow Percentile or daily summaries.
- **Updates:** every 30 minutes, one request per station for its last 3 hours of level.
- **Thresholds:** the levels the station's daily mean exceeds 5%, 1% and 0.1% of the time become Watch, Alert and Serious, read once from its whole record. Stations with under a year of history have none.
- **Limits:** SEPA allows anonymous access a daily allowance of 5,000 credits per IP address, shared by everything on that address. A station uses about 50 a day, so many stations could use it up. SEPA hasn't said whether regular polling is welcome, so 30 minutes is the minimum. If you hit the limit, sensors keep their last readings and flag them stale.

### Germany

- **Stations:** any gauge on the federal waterways in PEGELONLINE that reports a level (rivers, canals and coasts used for shipping, not state-run gauges on small rivers). Also every other measurement PEGELONLINE publishes in a known unit, most at only a handful of gauges: water and air temperature, oxygen, pH, conductivity, turbidity, water speed, clearance height, wind, humidity, visibility, groundwater level, stored volume and wave sensors. No Flow Percentile, daily summaries, battery or signal.
- **Updates:** every 15 minutes, one request for the newest level and discharge and another for 3 hours of levels (for the trend). PEGELONLINE reports centimetres, converted to metres.
- **Thresholds:** the gauge's navigation marks. Watch is Marke I, Serious is Marke II or the highest navigable level (whichever is higher), and Alert is halfway. Only 58 of 669 gauges have them, so most have none.
- **Limits:** no request limit is stated. PEGELONLINE's flow direction (unit `MGN`) is left out because its unit is unclear, and so is turbidity reported in NTU. Conductivity in mS/cm, water speed in cm/s and turbidity in FNU are converted. Home Assistant's own IMGW-PIB integration has a hydrological alert entity that this one doesn't; use it beside this one if you want that.

### Poland

- **Stations:** any IMGW-PIB gauge that reports a level, with Discharge where IMGW publishes a flow, Water Temperature at about one gauge in eight, and Ice Cover and three Vegetation Cover sensors where a gauge has an observation. No Flow Percentile, daily summaries, battery or signal.
- **Updates:** every 15 minutes, one small request per station. IMGW publishes only the newest reading, so the trend comes from readings seen since Home Assistant started and shows unknown until there are enough. IMGW publishes centimetres, which the integration converts to metres.
- **Thresholds:** IMGW's warning level (Watch) and alarm level (Alert). Serious has no default. About two thirds of gauges publish them (599 of 890).
- **Limits:** IMGW's timestamps have no time zone and are read as UTC, which matches the winter data checked, so report readings that look an hour or two old in summer. Ice and vegetation come from observers who record them now and then: Ice Cover shows unknown after 2 days and the vegetation covers after 30. The ice code is read as tenths of the surface, as Home Assistant's own integration does; IMGW's legend is unchecked. Home Assistant's own IMGW-PIB integration has a hydrological alert entity that this one doesn't.

### Canada

- **Stations:** any Environment and Climate Change Canada river gauge (about 2,100, run with the provinces and territories) that has reported a level in the last few hours, with Discharge where it reports flow. It publishes only level and discharge. Levels are metres on each station's own datum, so they can't be compared between stations.
- **Updates:** every 15 minutes, one request per station for its last few hours of readings. The API publishes no rate limit.
- **Thresholds:** as for Scotland, from up to the last 10,000 daily means. Stations with under a year of history have none.
- **Limits:** real-time data is provisional and can be revised later. A gauge may be out of service for ice or maintenance, so its readings are kept as stale.

### France

- **Stations:** any in-service river gauge in Hub'Eau's hydrometry API, which publishes the Vigicrues network's real-time readings, with Discharge where the gauge measures flow. Each station's device sits under a France device.
- **Updates:** every 15 minutes, one request for all your French stations.
- **Thresholds:** Hub'Eau publishes none, so Flood Stage and Flood Alert show unknown until you set your own.
- **Limits:** no request limit is published.

### United States

- **Stations:** any stream gauge in USGS's real-time water data that reports a gage height or discharge. Each station's device sits under a United States device. Heights and flows are converted from feet and cubic feet per second. Also Water Temperature, Air Temperature, Conductivity, Oxygen, pH and Turbidity at the sites that have a live sensor for them, read in the same request.
- **Updates:** every 15 minutes, one request for all your US stations.
- **Thresholds:** where NOAA's National Water Prediction Service has flood stages for the same USGS site, the first three of its action, minor, moderate and major stages that the gauge defines become Watch, Alert and Serious, and all four show on Station Information. Other gauges have none.
- **Limits:** USGS data are provisional and can be revised.

### Czechia

- **Stations:** any river gauge in ČHMÚ's open hydrology data. Each station's device sits under a Czechia device. Levels are converted from centimetres. Also Water Temperature at the stations that measure it (about two in five).
- **Updates:** every 30 minutes, one file per station. The files change every 10 minutes at most.
- **Thresholds:** none. The integration provides no flood alerts for Czechia, because ČHMÚ's terms don't allow using its data to issue warnings: there is no Flood Alert, Flood Stage or threshold entity, and the options have no alert stage. ČHMÚ's flood activity degrees 1, 2 and 3 show as attributes of Station Information, so your own automations or blueprints can use them with the Water Level.
- **Limits:** ČHMÚ asks for no excessive downloading, so 30 minutes is the minimum.

### Luxembourg

- **Stations:** the river gauges in the Administration de la gestion de l'eau's measured water levels. Each station's device sits under a Luxembourg device. A gauge is left out of the search where the geoportail's station layer gives no position for it.
- **Updates:** every 15 minutes, one levels file for all your Luxembourg stations. Its times are Luxembourg local time and are converted.
- **Thresholds:** the levels file publishes none, so Flood Stage and Flood Alert show unknown until you set your own.
- **Limits:** readings are indicative, as the Luxembourg flood portal says.

### Lithuania

- **Stations:** the river gauges in LHMT's hydrology API (about 100). Each station's device sits under a Lithuania device. Levels are converted from centimetres. Also Water Temperature, which LHMT leaves out while there is ice. A gauge whose name repeats on another water shows its water body in brackets.
- **Updates:** every 30 minutes, one request per station. The gauges report once an hour.
- **Thresholds:** LHMT publishes none, so Flood Stage and Flood Alert show unknown until you set your own.
- **Limits:** LHMT's daily discharge is published only as history, years behind, so there is no Discharge. LHMT allows 180 requests a minute from one address.

### Finland

- **Stations:** the places in SYKE's hydrology data that are in continuous use and measure a level (about 800, mostly lakes) or a discharge (about 460). SYKE's places measure one quantity each, so a discharge place is its own station, named with "(discharge)" after it, and has Discharge but no Water Level. Levels are converted from centimetres and stay on the gauge's own datum. Each station's device sits under a Finland device.
- **Updates:** SYKE publishes one value a day, so stations are read every 3 hours and a value counts as stale after 48 hours. Water Level Trend shows unknown, as one value a day is too few to give a trend. Change both under the options.
- **Thresholds:** SYKE publishes none, so Flood Stage and Flood Alert show unknown until you set your own.
- **Limits:** values SYKE flags as possibly erroneous are left out. Water temperature, ice thickness and the level on SYKE's national height system (N2000) are separate places or conversions and are left out. SYKE states no request limit.

### Netherlands

- **Stations:** the surface water locations in Rijkswaterstaat's catalogue that measure a water height or a discharge (about 900, including coastal and tidal ones). Each station's device sits under a Netherlands device. Heights are converted from centimetres and are metres on NAP (Amsterdam Ordnance Datum) at nearly every location; Station Information shows the datum. Also Discharge and Water Temperature where the location measures them. A location with only a discharge has no Water Level.
- **Updates:** every 15 minutes, one request per station. The service keeps many retired series for each location, so each reading is the newest valid one, and a location with no reading in 14 days can't be added.
- **Thresholds:** Rijkswaterstaat publishes none with the readings, so Flood Stage and Flood Alert show unknown until you set your own. On a tidal location the level rises and falls with the tide (see [Coastal and tidal stations](#coastal-and-tidal-stations)).
- **Limits:** the service gives only the newest reading, so Water Level Trend is worked out from the readings seen since Home Assistant started and shows unknown for the first hour. Rijkswaterstaat states no request limit. Its readings are unvalidated.

### Sweden

- **Stations:** the stations in service in SMHI's discharge observations (about 265). Each station's device sits under a Sweden device. A Swedish station has Discharge and no Water Level.
- **Updates:** every 15 minutes, one request per station. SMHI measures the discharge every 15 minutes.
- **Thresholds:** none, and there is no level, so Flood Stage and Flood Alert show unknown.
- **Limits:** SMHI's water levels are daily values for ten large lakes, in a datum that isn't comparable with other gauges, and its river temperature has no station in service, so neither is added. Discharge values can be revised after the fact.

### Switzerland

- **Stations:** the federal gauges in the FOEN's hydrological data, read through [Existenz](https://api.existenz.ch/), a free third-party service that mirrors it. A station has Water Level (metres, above the gauge's datum or sea level), Discharge, Water Temperature, Oxygen, pH and Conductivity where it measures them. Turbidity is left out because its unit is not a standard one.
- **Updates:** every 15 minutes, one shared request for every station.
- **Thresholds:** none published, so Flood Stage and Flood Alert show unknown until you set your own. The FOEN's danger levels are not in the data.
- **Limits:** Existenz is not run by the FOEN. It is free for non-commercial use, gives no availability guarantee and asks users to credit the FOEN. The FOEN's own terms of use apply to the data, and getting any licence the FOEN requires for your use is your responsibility. Water Level Trend is worked out from the readings seen since Home Assistant started.

### Denmark

- **Stations:** the rivers, lakes and coastal places in VanDa that have reported a water level or discharge in the last week (about 1,200). A station has Water Level, in metres on the gauge's own zero, Discharge where it measures flow (about 200), and Battery Voltage of its datalogger (a diagnostic sensor, disabled by default) where it reports one. Each station's device sits under a Denmark device. Groundwater wells are not included, and neither are VanDa's temperature, oxygen and conductivity series, which no station has reported lately.
- **Updates:** every 15 minutes, one request for each sensor of a station. Gauges report every 10 minutes to an hour.
- **Thresholds:** none published, so Flood Stage and Flood Alert show unknown until you set your own.
- **Limits:** VanDa's list is a large download (a few megabytes), so searching Denmark takes a moment. Levels are staff gauge readings from each gauge's own zero, not heights above sea level. The service states no request limit and gives no guarantee of availability. A station whose gauge stops reporting for a week can't be added.

### Norway

> **Not tested against the live service.** NVE's HydAPI needs a personal API key, and this country was written from NVE's published API description without one. The first people to use it may find a mismatch. Please report it on the [issue tracker](https://github.com/macuistin/ha-waterlevels/issues).

- **API key:** NVE gives the data only to users with their own free key. Create one at [hydapi.nve.no/Users](https://hydapi.nve.no/Users) with your email address, then paste it when you choose Norway. Home Assistant checks it, stores it in the Norway entry and sends it only to NVE. If NVE stops accepting it, Home Assistant asks for a new one. To change a working key, open the Norway entry's menu and choose **Reconfigure**. The key is hidden in downloaded diagnostics.
- **Stations:** the gauges in HydAPI that have reported a water level or discharge in the last week. A station has Water Level (metres, on the gauge's own zero), Discharge and Water Temperature where it measures them. Each station's device sits under a Norway device. Norway's other parameters (air temperature, groundwater, snow and more) are left out for now.
- **Updates:** every 30 minutes, one request per station for its hourly values.
- **Thresholds:** none are used, so Flood Stage and Flood Alert show unknown until you set your own.
- **Limits:** NVE gives each key a request limit and blocks a client that goes over it, but doesn't publish the number. Hourly values are means, so the level can be up to an hour old.

### Wales

> **Not tested against the live service.** Natural Resources Wales (NRW) gives its data only to users with a personal API key, and this country was written without one, from the field names another open Home Assistant integration reads. The first people to use it may find a mismatch. Please report it on the [issue tracker](https://github.com/macuistin/ha-waterlevels/issues).

- **API key:** sign up at the [NRW API portal](https://api-portal.naturalresources.wales/products), subscribe to "Open Data – River Levels, Rainfall and Sea Data API" and copy the key. Paste it when you choose Wales. Home Assistant checks it, stores it in the Wales entry and sends it only to NRW. If NRW stops accepting it, Home Assistant asks for a new one. To change a working key, open the Wales entry's menu and choose **Reconfigure**. The key is hidden in downloaded diagnostics.
- **Stations:** the river gauges in NRW's station list that have reported a level in the last week. A station has Water Level in metres on the gauge's own zero. Each station's device sits under a Wales device. NRW's rainfall and sea level readings, and England's gauges along the border, are not included.
- **Updates:** every 15 minutes, with one request for all the stations in the entry.
- **Thresholds:** none are published, so Flood Stage and Flood Alert show unknown until you set your own.
- **Limits:** NRW's readings are unvalidated, so they are not for uses that need quality-controlled data, and it may be kept for a year at most (this integration stores none). Each key has a call quota that NRW doesn't publish. If it is used up, the readings stop updating until it resets, and the last values stay.

### Flanders

- **Stations:** the gauges in Waterinfo.be's download service that have reported a level in the last week (about 1,000), from the Flemish Environment Agency (VMM) and the other Flemish water managers. A station has Water Level in metres above the Belgian TAW datum, and Discharge, Water Temperature, Water Speed, pH, Conductivity and Oxygen where it measures them. Where the level is taken upstream of a weir, the level downstream is its own sensor. Each station's device sits under a Flanders device. Gauges that measure only flow or rain are not included.
- **Updates:** every 15 minutes, one request for a station. Gauges report every 15 minutes.
- **Thresholds:** about a quarter of the gauges publish alarm levels. Watch is its pre-vigilance level (its vigilance level when it has no pre-vigilance one), Alert its pre-alarm level and Serious its alarm level. Most gauges publish only some of them, and Flood Stage works with the ones there are. Without any, Flood Stage and Flood Alert show unknown until you set your own.
- **Limits:** the download service states no request limit and gives no guarantee of availability. It is the service Waterinfo.be offers for downloading its data, not a documented API for Home Assistant. A gauge whose level stops reporting for a week can't be added.

### Wallonia

- **Stations:** the gauges on the SPW's hydrometry portal that have reported a level in the last week (about 190), from its open KiWIS service. A station has Water Level in metres on the gauge's own zero, Discharge at about four in five, Water Temperature at about 20, and Battery Voltage of its datalogger at about 20 (a diagnostic sensor, disabled by default). Each station's device sits under a Wallonia device. Rain gauges and gauges that report only flow are not included, and neither are the portal's air temperature series.
- **Updates:** every 15 minutes, one request for a station. Gauges report every 10 minutes.
- **Thresholds:** about 170 gauges publish alarm thresholds 1 to 3, which become Watch, Alert and Serious. A fourth, where a gauge has one, is shown on Station Information. Without any, Flood Stage and Flood Alert show unknown until you set your own.
- **Limits:** the portal states no request limit and gives no guarantee of availability. Its terms allow you to download the data but not to pass it on to anyone else, so this integration only reads it for your own Home Assistant. Station names are the portal's own, with no water body.

### Colombia

> **Data a day or two old.** IDEAM adds its automatic gauges' readings to the open data portal in a daily batch, so the newest value is usually one to two days old and not suited to flood warnings. Water Data Stale shows only after three days. Use IDEAM's own channels for anything urgent.

- **Stations:** the automatic river gauges in IDEAM's open data set of hourly river levels that have reported in the last week (about 180). A station has Water Level in metres above the gauge's own reference, and Water Level Trend. The department, municipality and hydrographic zone are on Station Information. Each station's device sits under a Colombia device.
- **Updates:** every 3 hours, one request for a station. The portal's times carry no time zone, so they are read as Colombian time (UTC-5).
- **Thresholds:** none are published, so Flood Stage and Flood Alert show unknown until you set your own.
- **Limits:** the readings are raw and not validated by IDEAM, and may hold errors from faulty sensors (readings below -50 m are dropped). IDEAM says they can't be used as legal evidence of a flood. The portal gives no guarantee of availability.

### Lombardy

- **Stations:** the river gauges in ARPA Lombardia's sensor list that are in service (about 80), from the region's open data portal. A station has Water Level in metres on the gauge's own zero (the portal gives centimetres), and Discharge at about a third of them. Each station's device sits under a Lombardy device. The province and the station's height above sea level are on Station Information. The portal's rain, snow, wind and temperature sensors, and sensors that are no longer in service, are not included. Lombardy is a region of Italy; no other Italian region is covered yet.
- **Updates:** every 15 minutes, with one request for all the stations in the entry. The sensors report every 10 minutes, and their values reach the portal about 45 minutes later.
- **Thresholds:** none are published, so Flood Stage and Flood Alert show unknown until you set your own.
- **Limits:** the readings are not validated by ARPA Lombardia, so they are not for uses that need quality-controlled data. The portal gives no guarantee of availability and may limit requests that come in too fast; one request every 15 minutes is well under that. A gauge that has not reported for a week can't be added.

### Slovenia

- **Stations:** the gauges in ARSO's latest river data that have reported a level or flow in the last week (about 190). A station has Water Level in metres on the gauge's own zero (ARSO gives centimetres), Discharge at most of them and Water Temperature at almost all. Each station's device sits under a Slovenia device. A station's flood flows and the height of its gauge zero above sea level are shown on Station Information.
- **Updates:** every 30 minutes, with one request for all the stations in the entry. ARSO refreshes its file every 30 minutes.
- **Thresholds:** about 24 gauges publish three flood levels, which become Watch, Alert and Serious. Without them, Flood Stage and Flood Alert show unknown until you set your own.
- **Limits:** ARSO gives each gauge's newest reading only, so Water Level Trend is worked out from the readings seen since Home Assistant started. The page that holds this file states no licence or request limit of its own (see [Data & Attribution](#data--attribution)). Wave height and direction, which one gauge reports, are not included.

### Coastal and tidal stations

Some stations measure the sea, not a river: Irish stations named as ports, piers, quays or docks, such as Youghal Quay or Limerick Dock, and English gauges that report a tidal level. They work like any other station, but the level rises and falls with the tide twice a day.

- Water Level Trend shows the tide turning, not a river rising or falling.
- Flood thresholds on a tidal station describe the sea, not a river. Irish tidal stations usually have OPW alarm levels and a long daily record, so their thresholds start from those, not from fixed values, and England's start from the station's stage scale. They are statistics, not tide or surge warnings: check them, and set your own for the height at which you want to be told.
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
3. Choose how to find stations:
   - **Find stations on the map**: starts at your home location; drag the pin or change the radius. The step shows a picture of the countries it can search, dark and named, and lists them in words. Every country the circle reaches is searched together, so a search near a border finds stations on both sides. The list is closest first and each station shows its country
   - **Choose a country**: pick the country and read who publishes its data and under what licence. Then use the same pin and radius and tick one or more stations. The map opens at your home location, or inside the country when your home is somewhere else. If the search finds nothing, the message names the nearest station and its distance, and the map moves there so you can search around it
     - **Ireland** also offers **Browse by river** (pick a river, then a station on it) and **Enter a station number**: type the number (e.g. `14029`) or paste the station's page address from waterlevel.ie (e.g. `https://waterlevel.ie/0000014029/`)
     - **Scotland** first explains SEPA's daily limit
     - **Norway** and **Wales** ask for your own API key after the licence step. A country that needs a key is left out of the map search until its entry exists
4. The integration detects available sensors and creates a device for each station

All of a country's stations sit under one entry for that country, and its stations' devices sit under the country's device. The first station you add in a country creates the country's entry. To add another station later, use **Add station** on that country's entry, or repeat from step 1. Each country entry has one set of options, which apply to all its stations.

Stations added before country entries, when each was an entry of its own, move under their country's entry the first time Home Assistant starts with this version. Their devices, entities, entity ids, history and thresholds are kept. If a station can't be moved it keeps working as it was, and a repair issue says how to move it.

| Setup field | What to enter |
|---|---|
| Country | The country to look in. Each keeps all its stations under one entry |
| Location | The area to search for stations. Starts at your home location with a 15 km radius. A country's search starts inside the country, with a 50 km radius, when your home is outside it |
| River | The river or catchment the gauge is on, as waterlevel.ie lists it |
| Station | A gauge on that river, or one found on the map. Stations you've already added are left out |
| Stations | One or more gauges in that area, for the country you chose. Stations you've already added are left out |
| API key | A personal key for a country whose publisher requires one (Norway and Wales). Home Assistant checks it before going on, and asks for a new one if the publisher stops accepting it. Change a working key with **Reconfigure** on the country's entry |
| Station number or address | The number from the station's waterlevel.ie page (`14029`, or `0000014029`), or the page's address |

The flood thresholds are set on the device page after setup. Each country also has options for its stations, under **Settings → Devices & Services → Water Levels → Configure**:

| Option | Default | What it does |
|---|---|---|
| Update interval | 15 min (30 min for Scotland, Czechia, Lithuania, Norway and Slovenia; 3 h for Finland and Colombia) | How often the station reads new data. 15 minutes is the shortest allowed, except where the publisher's limits or update rate set a longer one |
| Mark data as stale after | 3 h (48 h for Finland, which publishes one value a day; 72 h for Colombia, whose data is a day or two old) | How long without a reading before Data Stale turns on and each reading's `stale` attribute becomes `true` |
| Turn Flood Alert on from | Watch | The lowest flood stage that turns Flood Alert on: Watch, Alert or Serious |
| Check the station for new sensors | off | Looks up the sensors of every station in the entry again and adds any new ones, for example after the OPW adds a temperature probe. Ireland only |

Saving the options reloads the country's stations.

Find station numbers and rivers at [waterlevel.ie/group/list](https://waterlevel.ie/group/list/).

---

## How the data is updated

How each country is read, and how often, is under [Supported stations](#supported-stations).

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
- Each source gets every measurement its API publishes in a unit this integration knows. Each country's section under [Supported stations](#supported-stations) lists its limits and what is left out. Ask for a measurement on the [issue tracker](https://github.com/macuistin/ha-waterlevels/issues) if you need it.
- Suggested thresholds come from daily means and the station's own record, and stations with less than a year of history fall back to defaults from one River Barrow station. Check them before relying on Flood Alert.
- England's wind speed in knots and flow in megalitres a day, which a few stations report, are left out for now. Scotland's groundwater and tidal gauges, and USGS's nitrate, are not river sensors or have no sensor here, so they aren't added. France, Canada and Luxembourg publish only a level (and a flow, except Luxembourg).
- Temperature (Ireland) is the gauge housing's temperature, not the water's. Water Temperature (every country that has it, listed in the [sensor table](#sensors)) is the water's.
- Gauges report every 15 minutes, and readings can arrive late or be revised by the OPW, so the latest value can be up to about half an hour old.

---

## Troubleshooting

**Values look frozen.** The station has sent no reading for a while, or waterlevel.ie can't be reached, so the sensors show the last reading. Data Stale, Last Reading, Data Age and each sensor's `last_reported` attribute show how old it is. Check [the station's page](https://waterlevel.ie/hydro-data/) in a browser. The values update on their own at the next successful update. A station that had already stopped reporting when you added it still sets up this way, showing its last reading with Data Stale on.

**"Could not load the river list".** waterlevel.ie's river pages didn't load. Try again later, or choose **Enter a station number** instead.

**"No sensor data found for that station".** The number doesn't match a station that publishes data. Copy the address from the station's page on waterlevel.ie and paste it in.

**Flood Stage is wrong for my river.** The thresholds are set per station on the device page. Compare them with the `suggested_value` attribute, and set what matches your stretch of river.

**"Could not reach the country's data source" in Norway or Wales.** Home Assistant checked your key, but the publisher's service didn't answer the search. Try again later. If it keeps failing, turn on debug logging and look for "Failed to search" in the log, which holds the publisher's own error, and attach it to an [issue](https://github.com/macuistin/ha-waterlevels/issues). Norway and Wales have not been tested against the live services.

**Home Assistant asks for a new API key.** NVE (Norway) or NRW (Wales) stopped accepting your key, or it was revoked. Follow the prompt and paste a new one. To change a working key without waiting, use **Reconfigure** on the country's entry.

**Colombia's readings are a day or two old.** IDEAM adds its gauges' readings to its open data portal in a daily batch, so this is expected. Don't use Colombia for time-critical alerts.

**Temperature, Battery Voltage or Signal Strength is missing.** They're disabled by default. Enable them from the device page.

**Something else.** Download diagnostics from **Settings → Devices & Services → Water Levels → ⋮ → Download diagnostics**, turn on debug logging from the same menu, reproduce the problem, and attach both to an [issue](https://github.com/macuistin/ha-waterlevels/issues).

---

## Removing the integration

1. Go to **Settings → Devices & Services → Water Levels**.
2. For each station, open the **⋮** menu and choose **Delete**. This removes the station's device and entities.
3. To remove the code as well, uninstall **Water Levels** in HACS (or delete `config/custom_components/water_levels/` for a manual install), then restart Home Assistant.

---

## Data & Attribution

All readings come from public services run by others. This integration is unofficial, uses none of their logos, and none of them needs an account or key. Providers can change their terms, so check the links.

| Country and provider | Licence | Attribution | Limits |
| --- | --- | --- | --- |
| **Ireland**: [waterlevel.ie](https://waterlevel.ie), Office of Public Works | [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) | *Contains Irish Public Sector Information licensed under a Creative Commons Attribution 4.0 International (CC BY 4.0) licence (source http://waterlevel.ie — provided by the Office of Public Works.)* | Poll at most every 15 minutes. [API terms](https://waterlevel.ie/page/api/) |
| **England**: [Environment Agency](https://environment.data.gov.uk/flood-monitoring/doc/reference) | [Open Government Licence v3.0](https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/) | *This uses Environment Agency flood and river level data from the real-time data API (Beta).* © Environment Agency copyright and/or database right. | One shared call every 15 minutes. Beta, not for safety-critical use. |
| **Scotland**: [SEPA](https://timeseriesdoc.sepa.org.uk/) | [Open Government Licence v3.0](https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/) | *Contains SEPA data © Scottish Environment Protection Agency and database right.* | 5,000 credits a day per IP address, so updates every 30 minutes. Unvalidated data. [Terms](https://timeseriesdoc.sepa.org.uk/api-documentation/before-you-start/what-controls-there-are-on-access) |
| **Germany**: [PEGELONLINE](https://www.pegelonline.wsv.de/) (WSV) | [Data licence Germany, Zero, version 2.0](https://www.govdata.de/dl-de/zero-2-0) | None needed. | No limit published. About the last 31 days only. [Terms](https://www.pegelonline.wsv.de/gast/nutzungsbedingungen) |
| **Poland**: [IMGW-PIB](https://danepubliczne.imgw.pl/) | IMGW terms of use | *Źródłem pochodzenia danych jest Instytut Meteorologii i Gospodarki Wodnej – Państwowy Instytut Badawczy.* Shown on every Polish entity. | No limit published. The data is processed (units, trend, flood stage), as the terms ask us to say. |
| **Canada**: [Environment and Climate Change Canada](https://api.weather.gc.ca/) | [ECCC Data Services End-use Licence](https://eccc-msc.github.io/open-data/licence/readme_en/) | *Data Source: Environment and Climate Change Canada* | No limit published, so updates every 15 minutes. Data is provisional. |
| **France**: [Hub'Eau](https://hubeau.eaufrance.fr/) (Eaufrance, Vigicrues) | [Licence Ouverte 2.0](https://www.etalab.gouv.fr/licence-ouverte-open-licence/) | *Source: Hub'Eau, Eaufrance and the Vigicrues flood forecasting service.* | No limit published. One request for all French stations every 15 minutes. |
| **United States**: [USGS](https://waterdata.usgs.gov/), with flood stages from [NOAA](https://water.noaa.gov/) | Public domain (US government work) | *Credit: U.S. Geological Survey.* Never present the data as official or as endorsed by NOAA, as the [National Weather Service](https://www.weather.gov/disclaimer) asks. | One request for all US stations every 15 minutes. Data are provisional. |
| **Czechia**: [Czech Hydrometeorological Institute (ČHMÚ)](https://www.chmi.cz/) | CC BY 4.0 and ČHMÚ's terms of use ([PDF](https://www.chmi.cz/files/portal/docs/hydro/denni_data/Podminky_uziti.pdf)) | *Source: Czech Hydrometeorological Institute (ČHMÚ).* Don't change the data's meaning or suggest ČHMÚ's endorsement. | No excessive downloading, so updates every 30 minutes. Not to be used to issue warnings, so the integration provides no flood alerts for Czechia; the data stays available to your own automations and blueprints. |
| **Luxembourg**: [Administration de la gestion de l'eau](https://data.public.lu/en/datasets/niveau-deau/) | CC0 | *Source: Administration de la gestion de l'eau, Luxembourg (data.public.lu).* | No limit published. Readings are indicative, as [inondations.lu](https://www.inondations.lu/) says. |
| **Lithuania**: [Lithuanian Hydrometeorological Service (LHMT)](https://www.meteo.lt/) | [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/) | *Source: Lithuanian Hydrometeorological Service (LHMT), meteo.lt.* The data is processed (units, trend, flood stage). Any data you share on is under the same CC BY-SA 4.0 licence. | 180 requests a minute and 20,000 a day from one address. One request per station every 30 minutes. |
| **Finland**: [Finnish Environment Institute (SYKE)](https://www.syke.fi/en) | [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) | *Source: Finnish Environment Institute (SYKE), hydrological data.* The data is processed (units, flood stage). | No limit published. One request per station every 3 hours. |
| **Netherlands**: [Rijkswaterstaat](https://www.rijkswaterstaat.nl/en) | Public domain | *Source: Rijkswaterstaat (waterinfo.rws.nl).* The data is processed (units, trend, flood stage). | No limit published. One request per station every 15 minutes. |
| **Sweden**: [SMHI](https://www.smhi.se/en) | [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) | *Source: SMHI (Swedish Meteorological and Hydrological Institute).* Shown on every Swedish entity. The data is processed (trend, units). | No limit published, and SMHI asks for no repeated bulk downloads, so one request per station every 15 minutes. |
| **Switzerland**: [Federal Office for the Environment FOEN](https://www.bafu.admin.ch/bafu/en/home.html), via [Existenz](https://api.existenz.ch/) | FOEN terms of use (free for non-commercial use through Existenz) | *Source: Federal Office for the Environment FOEN (BAFU), via Existenz.* Shown on every Swiss entity. The data is processed (units, trend). | Existenz publishes no limit and asks for an `app` name, which this integration sends. One request every 15 minutes serves every station. |
| **Denmark**: [Danmarks Miljøportal](https://miljoeportal.dk/) | Danish public data terms of use ([terms](https://miljoeportal.dk/dataansvar/vilkaar-for-brug/); free reuse, attribution required) | *Source: Danmarks Miljøportal, VanDa. Indeholder data, som benyttes i henhold til vilkår for brug af danske offentlige data.* Shown on every Danish entity. The data is processed (units, trend). | No limit published. One request per sensor per station every 15 minutes. |
| **Norway**: [Norwegian Water Resources and Energy Directorate (NVE)](https://www.nve.no/english/) | [NLOD](https://data.norge.no/nlod/en/2.0) (Norwegian Licence for Open Government Data) | *Source: Norwegian Water Resources and Energy Directorate (NVE), HydAPI. Licensed under the Norwegian Licence for Open Government Data (NLOD).* Shown on every Norwegian entity. The data is processed (units, trend). | Each key has a limit NVE doesn't publish. One request per station every 30 minutes. |
| **Wales**: [Natural Resources Wales](https://naturalresources.wales/) | [Open Government Licence v3.0](https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/) | *Contains Natural Resources Wales information © Natural Resources Wales and Database Right. All rights reserved.* Shown on every Welsh entity. The data is processed (units, trend). | Each key has a call quota NRW doesn't publish. One request every 15 minutes serves every station. |
| **Flanders**: [Waterinfo.be](https://waterinfo.vlaanderen.be/) | [Model licence for free reuse (Flanders) v1.0](https://data.vlaanderen.be/id/licentie/modellicentie-gratis-hergebruik/v1.0) (free reuse for any purpose, source acknowledgement required) | *Source: Waterinfo.be, Vlaamse overheid.* Shown on every Flemish entity. The data is processed (units, trend). | No limit published. One request per station every 15 minutes. |
| **Colombia**: [IDEAM](https://www.ideam.gov.co/), through [datos.gov.co](https://www.datos.gov.co/) | [Creative Commons Attribution-ShareAlike 4.0](https://creativecommons.org/licenses/by-sa/4.0/legalcode) (share-alike applies to adaptations of the data you share; this integration shares none, it only shows the readings in your own Home Assistant) | *Source: Instituto de Hidrología, Meteorología y Estudios Ambientales (IDEAM), datos.gov.co. Raw data, not validated.* Shown on every Colombian entity. The data is processed (trend). | No limit published. One request per station every 3 hours. |
| **Lombardy**: [ARPA Lombardia](https://www.dati.lombardia.it/) | [Creative Commons CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/legalcode) (public domain dedication; no credit is required, but the data is by ARPA - Regione Lombardia) | *Source: ARPA Lombardia, Regione Lombardia (dati.lombardia.it).* Shown on every Lombard entity. The data is processed (units, trend). | No limit published. One request every 15 minutes for all the stations. |
| **Slovenia**: [Slovenian Environment Agency (ARSO)](https://www.arso.gov.si/en/) | Slovenian public sector information re-use rules (the agency's data may be re-used with the source named; the water data page states no licence of its own, and ARSO's [disclaimer](https://www.arso.gov.si/en/disclaimer.html) gives no guarantee) | *Source: Slovenian Environment Agency (ARSO), Agencija RS za okolje.* Shown on every Slovenian entity. The data is processed (units, trend). | No limit published. One request every 30 minutes for all the stations. |
| **Wallonia**: [Service public de Wallonie (SPW)](https://hydrometrie.wallonie.be/) | SPW terms of use ([legal notice](https://hydrometrie.wallonie.be/mentions-legales.html); downloading is free, the source must be named, and the data may not be passed on to others without the SPW's written agreement) | *Sources des données : Service public de Wallonie (SPW), hydrometrie.wallonie.be* Shown on every Walloon entity. The data is processed (units, trend). | No limit published. One request per station every 15 minutes. |


---

## Changes

What each release changed is in [CHANGELOG.md](CHANGELOG.md).

---

## Suggestions

Do you know a river or water level data source we don't cover yet? [Suggest a data source](https://github.com/macuistin/ha-waterlevels/issues/new?template=new-data-source.yml), or [request a feature](https://github.com/macuistin/ha-waterlevels/issues/new?template=feature-request.yml).

## Support the project

The integration is free and works the same without this. If it is useful to you, you can support its development through [Buy Me a Coffee](https://buymeacoffee.com/macuistin).

[![Buy Me a Coffee](https://cdn.buymeacoffee.com/buttons/v2/default-yellow.png)](https://buymeacoffee.com/macuistin)
