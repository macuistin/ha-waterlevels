# Updates, limitations and troubleshooting


## How the data is updated

How each country is read, and how often, is under [Supported stations](countries.md).

The flood stage and Flood Alert are worked out in Home Assistant from the latest Water Level and your thresholds; changing a threshold updates them straight away without a download.

If waterlevel.ie can't be reached or a gauge stops reporting, the sensors keep showing their last reading, however long the outage. Each one has a `last_reported` attribute (when that reading was taken) and a `stale` attribute, and Last Reading and Data Age show the same for the station. Once the station has sent nothing for 3 hours (an option, see Configuration), Data Stale turns on and `stale` becomes `true`; the values stay until a new reading arrives. Flood Stage and Flood Alert also carry `last_reported` and `stale` from the water level they use, so an automation can ignore an old reading. Entities are only unavailable if the station has never been read. The integration logs the outage once and logs again when it recovers. If only the water level is missing, Flood Stage and Flood Alert show unknown rather than "normal". A station that has sent no reading for 30 days raises a repair issue in **Settings → System → Repairs** suggesting you remove it, as it has most likely been decommissioned. The issue clears itself if the station reports again.

## Known limitations

- Levels are relative to each station's own datum, so 2 m at one station says nothing about 2 m at another. Use Water Level OD to compare stations (Irish stations only).
- Each source gets every measurement its API publishes in a unit this integration knows. Each country's section under [Supported stations](countries.md) lists its limits and what is left out. Ask for a measurement on the [issue tracker](https://github.com/macuistin/ha-waterlevels/issues) if you need it.
- Suggested thresholds come from daily means and the station's own record, and stations with less than a year of history fall back to defaults from one River Barrow station. Check them before relying on Flood Alert.
- England's wind speed in knots and flow in megalitres a day, which a few stations report, are left out for now. Scotland's groundwater and tidal gauges, and USGS's nitrate, are not river sensors or have no sensor here, so they aren't added. France, Canada and Luxembourg publish only a level (and a flow, except Luxembourg).
- Temperature (Ireland) is the gauge housing's temperature, not the water's. Water Temperature (every country that has it, listed in the [sensor table](entities.md#sensors)) is the water's.
- Gauges report every 15 minutes, and readings can arrive late or be revised by the OPW, so the latest value can be up to about half an hour old.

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
