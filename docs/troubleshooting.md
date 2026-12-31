# Updates, limitations and troubleshooting

## How the data is updated

Most stations are read through the [Water Levels service](service.md). Home Assistant asks it for the newest readings of all your stations together, every 15 minutes, and less often for a country whose gauges report more slowly. How often each country updates is under [Supported stations](countries.md).

The flood stage and Flood Alert are worked out in Home Assistant from the latest Water Level and your thresholds; changing a threshold updates them straight away without a download.

If the service or a publisher can't be reached, or a gauge stops reporting, the sensors keep showing their last reading, however long the outage. Each one has a `last_reported` attribute (when that reading was taken) and a `stale` attribute, and Last Reading and Data Age show the same for the station. Once the station has sent nothing for 3 hours (an option, see Configuration), Data Stale turns on and `stale` becomes `true`; the values stay until a new reading arrives. The last reading is also saved, so the sensors show it again after a restart in the middle of an outage. Flood Stage, Flood Alert and Low Water also carry `stale` from the water level they use, so an automation can ignore an old reading. Entities are only unavailable if the station has never been read. The integration logs the outage once and logs again when it recovers. If only the water level is missing, Flood Stage and Flood Alert show unknown rather than "normal". A station that has sent no reading for 30 days raises a repair issue in **Settings → System → Repairs** suggesting you remove it, as it has most likely been decommissioned. The issue clears itself if the station reports again.

## Known limitations

- Levels are relative to each station's own datum, so 2 m at one station says nothing about 2 m at another. Use Water Level OD to compare stations (Irish stations only).
- Each source gets every measurement its API publishes in a unit this integration knows. Each country's section under [Supported stations](countries.md) lists its limits and what is left out. Ask for a measurement on the [issue tracker](https://github.com/macuistin/ha-waterlevels/issues) if you need it.
- Suggested thresholds come from daily means and the station's own record, and stations with less than a year of history fall back to defaults from one River Barrow station. Check them before relying on Flood Alert.
- Rain gauges, boreholes and weather stations away from a river are listed where the service has them, not in every country. Many boreholes, and some gauges in England, are published days or weeks after they are read, so Data Stale is on there. France, Canada and Luxembourg publish only a level (and a flow, except Luxembourg).
- Temperature (Ireland) is the gauge housing's temperature, not the water's. Water Temperature (every country that has it, listed in the [sensor table](entities.md#sensors)) is the water's.
- The service lists most gauges of each country, not every one. See [Stations the service doesn't have](service.md#stations-the-service-doesnt-have).
- Gauges report every 15 minutes, and readings can arrive late or be revised by the OPW, so the latest value can be up to about half an hour old.

## Troubleshooting

**Values look frozen.** The station has sent no reading for a while, or the service or its publisher can't be reached, so the sensors show the last reading. Data Stale, Last Reading, Data Age and each sensor's `last_reported` attribute show how old it is. Open the station's own page, linked as **Visit** on its device, to see what the publisher shows. The values update on their own at the next successful update. A station that had already stopped reporting when you added it still sets up this way, showing its last reading with Data Stale on.

**"More stations than the service reads".** The service keeps 10 stations of a home up to date. The notice names the ones past that number, which are read at most twice a day. Remove those you no longer need: open a station's **⋮** menu on the integration's page and choose **Remove device**. The notice then goes by itself. Stations read directly from their publisher don't count ([which ones](service.md#stations-read-directly-from-the-publisher)).

**"You can have up to 20 stations".** That is the most a home can add. Remove one first, in the same way.

**"You've changed stations as often as the Water Levels service allows for today".** The service limits how often a home changes its stations. Remove a station and try again in an hour, or try again the next day.

**"The Water Levels service can't take any more homes at the moment".** The service has a limit on how many homes it reads for. Try again in a few days. A home that already has stations gets a notice instead, "The Water Levels service is full". Home Assistant keeps asking by itself, and the notice goes once there is room.

**"Station … is inactive".** The gauge had sent no reading lately when you added it. It was still added, and its sensors stay **unknown** until it reports, when the notice goes by itself. To remove it instead, select the repair and **Submit**. A gauge in Poland, Flanders or Wallonia with no recent reading can't be added yet.

**"Station … is not in the Water Levels service".** The service doesn't list every gauge of every country, and publishers close or renumber gauges, so the station's sensors are unavailable. A Norwegian gauge with a discharge and no level is one of these. Add another station close to it, then select the repair and **Submit** to remove the missing one. The notice goes by itself if the service gains the station. Ask for a missing gauge on the [issue tracker](https://github.com/macuistin/ha-waterlevels/issues).

**Official Warning is unknown.** Nobody could tell for an hour whether there is a warning: the service or the issuer can't be reached, or the station is past the 10 that the service keeps up to date. It comes back by itself. Until then, look at the issuer's own page, in the `issuer_page` attribute.

**Flood Stage is wrong for my river.** The thresholds are set per station on the device page. Compare them with the `suggested_value` attribute, and set what matches your stretch of river.

**Colombia's readings are a day or two old.** IDEAM adds its gauges' readings to its open data portal in a daily batch, so this is expected. Don't use Colombia for time-critical alerts.

**Temperature, Battery Voltage or Signal Strength is missing.** They're disabled by default. Enable them from the device page.

**Something else.** Download diagnostics from **Settings → Devices & Services → Water Levels → ⋮ → Download diagnostics**, turn on debug logging from the same menu, reproduce the problem, and attach both to an [issue](https://github.com/macuistin/ha-waterlevels/issues).
