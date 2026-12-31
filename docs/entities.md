# Entities

Every sensor, binary sensor and number the integration creates, and how thresholds are chosen.

## Sensors

| Sensor | Unit | Description |
|---|---|---|
| Water Level | m | Live staff gauge level (relative to station datum), updated every 15 min |
| Backup Water Level | m | Reading from the station's second level sensor, where it has one |
| Water Level OD | m | Ordnance datum level — absolute height above Malin Head or Poolbeg sea level |
| Temperature | °C | Sensor housing temperature. May read high in warm weather; not true water temperature. Disabled by default |
| Battery Voltage | V | Gauge battery level — useful for alerting on low charge. Diagnostic, disabled by default |
| Signal Strength | dBm | Gauge's mobile signal. Diagnostic, disabled by default |
| Daily Mean Water Level | m | Mean level since midnight at the gauge |
| Daily Min Water Level | m | Lowest level since midnight at the gauge |
| Daily Max Water Level | m | Highest level since midnight at the gauge |
| Station Information | — | Diagnostic: where the default thresholds came from (`alarm_levels`, `stage_scale`, `gauge_marks`, `flood_stages`, `flood_degrees`, `history` or `fallback`), with the station's details, alarm levels and default levels as attributes. The details are what the publisher says of the station, such as its town, catchment, river kilometre, height of the gauge zero, flood stages and who runs it |
| Highest Flood | m | Diagnostic: the highest level the station has on record. Its attributes have the `date`, the flow (`flow_m3s`), who noted it (`noted_by`) and up to 20 `floods`, the highest first. One nobody has checked yet is marked `preliminary`. In the United States, England, France, Germany and Canada, where the publisher notes them. See [The floods before](#the-floods-before) |
| Next Flood Level | m | The next level above the river at which the publisher says what the water reached. In the United States only, at about one gauge in three. See [The floods before](#the-floods-before) |
| Flood Stage | — | Current flood stage: `normal`, `watch`, `alert`, or `serious` |
| Official Warning Grade | — | The most serious [official warning](official-warnings.md) about water at the station: `none`, `lowest`, `middle` or `highest`. In countries whose warnings the service reads |
| Water Level Trend | m/h | How fast the level is rising (positive) or falling (negative), fitted over the last 3 hours of readings |
| Discharge | m³/s | River flow. Ireland's comes from [OPW Hydro-Data](https://waterlevel.ie/hydro-data/), only at stations where the OPW still reports flow. Other countries publish it at the gauges that measure it; each country's section under [Supported stations](countries.md) says which |
| Flow Percentile | % | Where the current discharge sits in the station's flow record: 50 is the median, 90 means the river is flowing more than it does on 90% of days. See [Flow percentile](#flow-percentile). Only at stations with a flow record |
| Water Temperature | °C | The water's temperature, in every country that publishes it |
| Second Water Temperature | °C | From a second probe, at one Irish station. Disabled by default |
| Air Temperature | °C | At stations with an air probe. Disabled by default |
| Oxygen, Oxygen Saturation | mg/L, % | Dissolved oxygen, as an amount and as a share of what the water can hold. The United States, Switzerland, England, Germany, Flanders and more. Oxygen Saturation is disabled by default |
| pH | — | Acidity of the water, at gauges that measure it |
| Conductivity, Turbidity | µS/cm, FNU | How much is dissolved in the water, and how cloudy it is. Disabled by default |
| Turbidity (Backscatter) | BSTU | Switzerland's turbidity, measured by the light the water throws back. It can't be compared with FNU. Disabled by default |
| Suspended Sediment | mg/L | Sand and silt carried by the water. Disabled by default |
| Nitrate, Total Nitrogen, Ammonium, Phosphorus, Phosphate, Chloride | mg/L | What is dissolved in the water, mostly in the United States, England and northern Spain. Disabled by default |
| Chlorophyll, Blue-Green Algae | µg/L | The pigments of algae in the water. Disabled by default |
| Chlorophyll Fluorescence, Blue-Green Algae Fluorescence | RFU | The same where the probe gives only how strongly the water glows. Compare it only with itself. Disabled by default |
| Dissolved Organic Matter, Organic Matter | QSE, m⁻¹ | Plant matter in the water, by its glow or by the light it takes away. Disabled by default |
| E. coli | /100 mL | Bacteria, as estimated by the publisher. Disabled by default |
| Dissolved Gas | % | All the gas in the water, often measured below dams. Disabled by default |
| Water Density | kg/m³ | At a few coastal stations. Disabled by default |
| Water Speed, Water Direction | m/s, ° | How fast the water flows past the gauge, and which way. Disabled by default |
| Discharge Without Tide | m³/s | The river's own flow at a tidal gauge, with the tide taken out. The United States. Disabled by default |
| Gate Opening | m | How far a weir's or lock's gate stands open. Disabled by default |
| Clearance Height | m | Height under a bridge or lock above the water, for shipping. Disabled by default |
| Downstream Water Level | m | A second level below a weir or lock, where a station measures one |
| Groundwater Level, Stored Volume | m, m³ | At the few gauges that publish them. Disabled by default |
| Rainfall | mm | Rain in the newest period published, mostly 15 minutes or an hour, where a rain gauge sits at the station. Disabled by default |
| Rain Intensity | mm/h | How hard it rains. Disabled by default |
| Wind Speed, Wind Direction, Wind Gust | m/s, °, m/s | At stations that have a wind sensor. Disabled by default |
| Humidity, Visibility, Air Pressure, Solar Radiation | %, m, hPa, W/m² | At stations that measure the weather too. Disabled by default |
| Ice Thickness, Snow Depth | m | At stations that measure them. Disabled by default |
| Soil Moisture, Soil Temperature | %, °C | 5 to 20 cm down, at some stations in the United States and Veneto. Wet or frozen soil lets more of the rain run into the river. Disabled by default |
| Leaf Wetness | % | How much of the time leaves were wet from rain or dew, at weather stations in Veneto. Disabled by default |
| Water in the Snow | mm | How deep the water would stand if the snow melted, at places in Finland, measured about once a month in winter. Disabled by default |
| Spring Flow | L/s | How much water comes out of a spring, at springs in Czechia. Disabled by default |
| Significant Wave Height, Maximum Wave Height, Wave Period, Wave Direction | m, m, s, ° | At coastal stations, mostly in the Netherlands. Disabled by default |
| Swell Height, Swell Direction | m, ° | The long waves among them. The Netherlands. Disabled by default |
| Gauge Temperature | °C | Inside the gauge's housing. Diagnostic, disabled by default |
| Backup Temperature, Backup Battery Voltage | °C, V | Ireland, from a station's back-up logger, where it has one. Disabled by default |
| Salinity | psu | Ireland, at a tidal station that measures it |
| Ice Cover | | The kind of ice IMGW's observer saw: `none`, `frazil_ice`, `drifting_ice`, `bank_ice`, `ice_cover`, `ice_jam`, `bank_ice_and_frazil_ice`, `bank_ice_and_drifting_ice`, `frazil_ice_and_drifting_ice`, `frazil_ice_jam`, `bay_ice`, `water_on_ice`, `floating_ice` or `rotten_ice`. Poland. Disabled by default |
| Submerged, Floating and Emergent Vegetation Cover | % | How much of the river's cross-section plants under the water, on it and standing out of it take, from IMGW's observation code (none, about a third, about two thirds or full). Poland. Disabled by default |
| Last Reading | — | Time of the station's newest reading from any sensor |
| Data Age | min | Minutes since that reading. Diagnostic |

Not all sensors are present at every station. The integration probes the API on setup and only creates entities for sensors that actually return data. To turn on a disabled sensor, open it from the device page and enable it in its settings.

Some stations have no level and no flow, such as a buoy that measures waves, or a place where only the quality of the water is watched. The first thing such a station measures is on by default, and tells whether the station still reports.

Live sensors carry these attributes: `last_reported` (the time of the reading), `week_min` and `week_max` (the range over the last 7 days, on Water Level), and `trend` (`rising`, `steady` or `falling` against the reading from about two hours earlier, on Water Level). Water levels can be shown in other length units from each entity's settings. The recorder keeps the states and not the attributes, so the database stays small: Water Level Trend, Data Stale and Last Reading have a history of their own.

### The floods before

**Next Flood Level** puts the river beside what happened here in earlier floods. Its attributes are:

- `reaches`: what the water reached at that level, in the publisher's own words, such as "Water affects the hospital".
- `reached_level_m` and `reached`: the same for the highest level the river is above now.
- `levels`: all of them, the lowest first.
- `written_by`: who wrote them.

It is unknown while the river is above every level that is described. It says what happened at a height and not what will happen, as a bank may have been raised since. It is not a warning: see [official warnings](official-warnings.md) for those.

Both sensors are looked up after the station is set up, and again when Home Assistant starts, once a week at most.

### The days before you added a station

When you add a station, the integration also reads the last 30 days of each sensor that is on and writes them to Home Assistant's long-term statistics, as an average, a lowest and a highest value for each hour. A statistics graph and the river card's gauge show them at once. The history graph and the Logbook start on the day you add the station, as they are drawn from states.

- It is done once, for stations added from version 2.1 on. A sensor you turn on later starts empty.
- Hours Home Assistant already has are never changed, so removing a station and adding it again keeps your own record.
- Some publishers give only the newest readings or the last few days: Poland, the Netherlands, Denmark, Slovenia, Quebec, northern Spain, the coast of Andalusia, and some regions of Italy and Japan. A station there starts empty.
- In England it covers the level, and flow only where the agency lists it beside the level.
- Wind, wave and current directions are left out, as an average of compass directions needs another sum.
- If the publisher doesn't answer, it is tried again an hour later, six hours after that and at each start.

## Binary Sensor

| Entity | Description |
|---|---|
| Flood Alert | Shown as **Reached** or **Not reached**. `On` when the flood stage reaches watch or above (you can choose the stage in the station's options). Use this to trigger automations or notifications |
| Official Warning | `On` while an [official warning](official-warnings.md) about water reaches the station, in its issuer's own words or translated. In countries whose warnings the service reads |
| Sewer Overflow | **Running** while a sewer overflow near the station runs. In England and Scotland. See [sewer overflows](#sewer-overflows) |
| Low Water | `On` when the water level is at or below the Low Water Level number. Unknown until that number has a value |
| Data Stale | `On` when the station has sent nothing for 3 hours. Diagnostic; stays available during an outage so you can alert on it. For an English gauge quiet since before it was added, `quiet_since` is the day it last reported, where known |

## Sewer overflows

In England and Scotland the water companies publish what the monitors on their sewer overflows say. A station with a monitored overflow near it gets **Sewer Overflow**. Near means within 10 km where the overflow runs into the station's own river, and within 2 km otherwise. No company says whether an overflow is upstream or downstream.

| State | What it means |
|---|---|
| Running | At least one overflow near the station runs now |
| Not running | Every monitor near answered, and none runs |
| Unknown | None is told to run, but a monitor tells nothing or a company could not be asked |

Its attributes list those that run or ran in the last two days, with the company, the water, the distance and the times. A monitor says that an overflow ran, not how dirty the water is. No report never means that the water is clean.

The integration asks the [Water Levels service](service.md) every 15 minutes, in one request for all your stations. Scottish Water updates its figures once an hour.

## Number Entities (Flood Thresholds)

Each station has three adjustable threshold entities that control when the flood stage changes:

| Entity | Suggested from the station's history | Fallback default | Description |
|---|---|---|---|
| Watch Level | Daily mean exceeded on 5% of days | 1.50 m | River rising — worth monitoring |
| Alert Level | Exceeded on 1% of days | 2.50 m | Significant rise — prepare |
| Serious Level | Exceeded on 0.1% of days | 3.50 m | Major flooding in progress |

Every gauge measures from its own datum, so one set of defaults can't fit every station. When you add a station, the integration reads its daily record of up to ten years once, and suggests thresholds in the same units as Water Level. Each threshold entity shows its `suggested_value` attribute, and Flood Stage shows the station's `typical_level_m` (median daily mean) and `record_daily_mean_m`. Stations with less than a year of history have no thresholds, so Flood Stage is unknown until you set your own.

Why 5%, 1% and 0.1%: on a typical record that means Watch is reached on about 18 days a year, which is often enough to notice a wet spell without crying wolf; Alert on about 4 days a year, the river's highest flows of most years; and Serious roughly once every three years, which most records show only in genuine floods. These are statistics, not OPW flood warnings, and they come from daily means, so short peaks run higher than the record suggests. Check them against what you know of the river.

### Low Water Level

A fourth number, **Low Water Level**, sets the level at or below which the **Low Water** binary sensor turns `On`. It is separate from the three flood thresholds: Flood Stage and Flood Alert never change because of it. It has no fallback value, because a low level means little without knowing the river. It starts empty (and Low Water is unknown) unless the source publishes a low level for the station. Today only German gauges do: PEGELONLINE's mean low water (MNW), where the gauge has one. Set your own for any other station, in the same units as Water Level. A level you set persists across restarts and is never replaced by the source's. These are statistics, not warnings.

Thresholds you've set yourself are never changed by a suggestion. They persist across restarts, and you can adjust them from the device page in **Settings → Devices & Services** or use them in dashboards as interactive controls.

## Station details and alarm levels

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

## Flow percentile

OPW Hydro-Data publishes the flows each station exceeds 1, 5, 10, 25, 50, 75, 80, 90, 95 and 99% of the time. When you add a station with Discharge, the integration reads them once and uses them to turn each new Discharge reading into a percentile, so you can see at a glance whether the river is low, normal or high for that station. A reading equal to a published flow gives that flow's percentile (the flow exceeded 50% of the time is 50), and a reading between two of them is placed between their percentiles on a logarithmic scale. A flow above the highest or below the lowest published one shows 99 or 1, because nothing is guessed beyond the record. The sensor has these attributes, all in m³/s: `median_flow_m3s`, `exceeded_5_percent_flow_m3s` and `exceeded_95_percent_flow_m3s`, and `stale` from the discharge it uses. There is no Flow Percentile at a station that has no Discharge or whose flow record OPW hasn't published. If the lookup fails when the station is added, it is tried again the next time Home Assistant starts.

## Levels from other countries

Several countries publish reference levels for their gauges, such as Flanders, Wallonia, Slovenia, Poland, German navigation marks and NOAA's flood stages in the United States. They are shown as attributes on Station Information, in metres on the same scale as Water Level, and the ones a country maps to Watch, Alert and Serious are its default thresholds. Each country's section under [Supported stations](countries.md) says which levels it uses.

## Default thresholds from alarm levels

You shouldn't have to research your river's flood levels. OPW publishes alarm levels for most stations, and the integration uses them as the starting Watch, Alert and Serious thresholds, shifted onto the staff gauge like the other levels:

| Threshold | Default |
|---|---|
| Watch | The level exceeded 1% of the time (about bankfull) |
| Alert | The median of the station's yearly highest levels, a typical big flood |
| Serious | The highest yearly maximum on record |

OPW does not publish levels named alert or warning, so this mapping is the integration's own choice. At Graiguenamanagh on the Barrow it gives about 1.40, 1.47 and 2.52 m, where OPW's notes put bankfull at 1.4 m and the record flow at 2.52 m. A threshold you set yourself always wins. A station needs all three alarm levels to use them; otherwise it uses the suggestions from its daily record (see Number Entities), and failing that none (Flood Stage is unknown until you set your own). The **Station Information** diagnostic sensor shows which: its state is `alarm_levels`, `history` or `fallback`, and its attributes hold the station details, the alarm levels and the `default_watch_level_m`, `default_alert_level_m` and `default_serious_level_m`. Existing stations keep the thresholds they already have. These are statistics, not flood warnings.

## Map Support

All entities expose `latitude` and `longitude` as state attributes. Stations appear automatically on Home Assistant map cards without any extra configuration.
