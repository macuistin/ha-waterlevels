# Supported stations

This integration reads real-time river gauge data from [waterlevel.ie](https://waterlevel.ie), operated by the Irish Office of Public Works (OPW), from the [Environment Agency](https://environment.data.gov.uk/flood-monitoring/doc/reference) for England, from [SEPA](https://timeseriesdoc.sepa.org.uk/) for Scotland, from [PEGELONLINE](https://www.pegelonline.wsv.de/) of the German federal waterways authority (WSV) for Germany, from [IMGW-PIB](https://danepubliczne.imgw.pl/) for Poland, from [Environment and Climate Change Canada](https://api.weather.gc.ca/) for Canada, from [Hub'Eau (Eaufrance)](https://hubeau.eaufrance.fr/) for France, from [USGS](https://waterdata.usgs.gov/) for the United States, from [ČHMÚ](https://www.chmi.cz/) for Czechia, from the [Administration de la gestion de l'eau](https://eau.gouvernement.lu/) for Luxembourg, from the [Lietuvos hidrometeorologijos tarnyba](https://www.meteo.lt/) (the Lithuanian Hydrometeorological Service, LHMT) for Lithuania, and from the [Suomen ympäristökeskus](https://www.syke.fi/en) (the Finnish Environment Institute, SYKE) for Finland, and from [Rijkswaterstaat](https://www.rijkswaterstaat.nl/en) for the Netherlands, and from [SMHI](https://www.smhi.se/en) (the Swedish Meteorological and Hydrological Institute) for Sweden, and from the [Federal Office for the Environment FOEN](https://www.bafu.admin.ch/bafu/en/home.html) for Switzerland, and from [Danmarks Miljøportal](https://vandah.miljoeportal.dk/) (the Danish Environmental Portal, VanDa) for Denmark, and from the [Norwegian Water Resources and Energy Directorate (NVE)](https://www.nve.no/english/) for Norway, and from [Natural Resources Wales](https://naturalresources.wales/) for Wales, and from [Waterinfo.be](https://waterinfo.vlaanderen.be/) (the Flemish water managers, with the Flanders Environment Agency, VMM) for Flanders, and from the [Service public de Wallonie (SPW)](https://hydrometrie.wallonie.be/) for Wallonia, and from the [Slovenian Environment Agency (ARSO)](https://www.arso.gov.si/en/) for Slovenia, and from [ARPA Lombardia](https://www.arpalombardia.it/) (the Lombardy regional environmental protection agency) for Lombardy in Italy, and from [IDEAM](https://www.ideam.gov.co/) (the Colombian Institute of Hydrology, Meteorology and Environmental Studies) for Colombia.

> **Unofficial.** This is a community-built integration. It is not made, endorsed or supported by waterlevel.ie, the Office of Public Works, the Environment Agency, SEPA, the WSV (PEGELONLINE), IMGW-PIB, Environment and Climate Change Canada or Hub'Eau (Eaufrance), USGS, NOAA, ČHMÚ, the Administration de la gestion de l'eau, the Lithuanian Hydrometeorological Service, SYKE, Rijkswaterstaat, SMHI, the Federal Office for the Environment FOEN, Danmarks Miljøportal, NVE, Natural Resources Wales, Waterinfo.be, the Service public de Wallonie, the Slovenian Environment Agency, ARPA Lombardia or IDEAM; it only reads the open data they publish. Report problems with the integration on this repository's [issue tracker](https://github.com/macuistin/ha-waterlevels/issues), not to them.

Licences, credit lines and limits are on the [Data & Attribution](attribution.md) page.

| Country | Source | Stations | Updates | Default thresholds from | Official flood warnings |
| --- | --- | --- | --- | --- | --- |
| <img src="flags/ie.svg" alt="" height="14"> [Ireland](#ireland) | [waterlevel.ie](https://waterlevel.ie), OPW | About 500 | 15 min | OPW alarm levels, else the station's record | [floodinfo.ie](https://www.floodinfo.ie/), [Met Éireann](https://www.met.ie/warnings) |
| <img src="flags/gb-eng.svg" alt="" height="14"> [England](#england) | [Environment Agency](https://environment.data.gov.uk/flood-monitoring/doc/reference) | River and tidal gauges | 15 min | The station's stage scale | [GOV.UK](https://check-for-flooding.service.gov.uk/) |
| <img src="flags/gb-sct.svg" alt="" height="14"> [Scotland](#scotland) | [SEPA](https://timeseriesdoc.sepa.org.uk/) | River gauges | 30 min | The station's record | [SEPA](https://www.sepa.org.uk/environment/water/flooding/) |
| <img src="flags/de.svg" alt="" height="14"> [Germany](#germany) | [PEGELONLINE](https://www.pegelonline.wsv.de/webservice/ueberblick), WSV | Federal waterways | 15 min | Navigation marks (few gauges) | [Your state's flood centre](https://www.hochwasserzentralen.de/) |
| <img src="flags/pl.svg" alt="" height="14"> [Poland](#poland) | [IMGW-PIB](https://danepubliczne.imgw.pl/) | Gauges with a level | 15 min | IMGW warning and alarm levels (two thirds of gauges) | [IMGW-PIB](https://hydro.imgw.pl/) |
| <img src="flags/ca.svg" alt="" height="14"> [Canada](#canada) | [Environment and Climate Change Canada](https://api.weather.gc.ca/collections/hydrometric-realtime) | About 2,100 | 15 min | The station's record | [Weather alerts](https://weather.gc.ca/warnings/index_e.html), your province |
| <img src="flags/fr.svg" alt="" height="14"> [France](#france) | [Hub'Eau (Eaufrance)](https://hubeau.eaufrance.fr/page/api-hydrometrie) | Vigicrues network | 15 min | None published | [Vigicrues](https://www.vigicrues.gouv.fr/) |
| <img src="flags/us.svg" alt="" height="14"> [United States](#united-states) | [USGS](https://api.waterdata.usgs.gov/), flood stages from [NOAA](https://water.noaa.gov/) | Stream gauges | 15 min | NOAA flood stages, where the gauge has them | [National Weather Service](https://www.weather.gov/) |
| <img src="flags/cz.svg" alt="" height="14"> [Czechia](#czechia) | [ČHMÚ](https://opendata.chmi.cz/hydrology/now/) | River gauges | 30 min | None: no flood alerts for Czechia (ČHMÚ's terms) | [ČHMÚ](https://hydro.chmi.cz/hpps/) |
| <img src="flags/lu.svg" alt="" height="14"> [Luxembourg](#luxembourg) | [Administration de la gestion de l'eau](https://data.public.lu/en/datasets/niveau-deau/) | River gauges with a position | 15 min | None published | [inondations.lu](https://www.inondations.lu/) |
| <img src="flags/lt.svg" alt="" height="14"> [Lithuania](#lithuania) | [LHMT](https://api.meteo.lt/), Lietuvos hidrometeorologijos tarnyba | About 100 river gauges | 30 min | None published | [LHMT](https://www.meteo.lt/) |
| <img src="flags/fi.svg" alt="" height="14"> [Finland](#finland) | [SYKE](https://www.syke.fi/en), Suomen ympäristökeskus | About 1,270 gauges in use (levels, mostly of lakes, and flows) | 3 h (one value a day) | None published | [SYKE](https://www.vesi.fi/) |
| <img src="flags/nl.svg" alt="" height="14"> [Netherlands](#netherlands) | [Rijkswaterstaat](https://www.rijkswaterstaat.nl/en), WaterWebservices | About 900 locations (rivers, canals, lakes and the coast) | 15 min | None published | [Rijkswaterstaat](https://waterinfo.rws.nl/) |
| <img src="flags/se.svg" alt="" height="14"> [Sweden](#sweden) | [SMHI](https://opendata.smhi.se/apidocs/hydroobs/) | About 265 stations with a discharge | 15 min | None published | [SMHI](https://www.smhi.se/en/weather/warnings) |
| <img src="flags/ch.svg" alt="" height="14"> [Switzerland](#switzerland) | [FOEN](https://www.hydrodaten.admin.ch/en/), through the unofficial [Existenz](https://api.existenz.ch/) API | Federal gauges that report a level or flow | 15 min | None published | [hydrodaten.admin.ch](https://www.hydrodaten.admin.ch/en/) |
| <img src="flags/dk.svg" alt="" height="14"> [Denmark](#denmark) | [Danmarks Miljøportal](https://vandah.miljoeportal.dk/), VanDa | About 1,200 river, lake and coastal gauges | 15 min | None published | [Danmarks Miljøportal](https://vandah.miljoeportal.dk/) |
| <img src="flags/no.svg" alt="" height="14"> [Norway](#norway) | [NVE](https://hydapi.nve.no/UserDocumentation/), HydAPI (needs your own free API key) | River gauges with a level or discharge | 30 min (hourly values) | None published | [Sildre](https://sildre.nve.no/) |
| <img src="flags/gb-wls.svg" alt="" height="14"> [Wales](#wales) | [Natural Resources Wales](https://api-portal.naturalresources.wales/) (needs your own free API key) | River gauges with a level | 15 min | None published | [Rivers and seas](https://rivers-and-seas.naturalresources.wales/) |
| <img src="flags/be.svg" alt="" height="14"> [Flanders](#flanders) | [Waterinfo.be](https://waterinfo.vlaanderen.be/), the KiWIS download service | About 1,000 gauges with a level | 15 min | Alarm levels where published | [Waterinfo.be](https://waterinfo.vlaanderen.be/) |
| <img src="flags/be.svg" alt="" height="14"> [Wallonia](#wallonia) | [SPW](https://hydrometrie.wallonie.be/), hydrometry portal | About 190 gauges with a level | 10 min data, read every 15 min | Alarm thresholds where published | [Hydrométrie](https://hydrometrie.wallonie.be/) |
| <img src="flags/co.svg" alt="" height="14"> [Colombia](#colombia) | [IDEAM](https://www.ideam.gov.co/), raw river levels on the national open data portal | About 180 river gauges with a level | Data a day or two old, read every 3 hours | None published | [IDEAM](https://www.ideam.gov.co/) |
| <img src="flags/it.svg" alt="" height="14"> [Lombardy](#lombardy) | [ARPA Lombardia](https://www.dati.lombardia.it/), the region's open data portal | About 80 river gauges with a level, a third also with a discharge | 10 min data, read every 15 min | None published | [dati.lombardia.it](https://www.dati.lombardia.it/) |
| <img src="flags/si.svg" alt="" height="14"> [Slovenia](#slovenia) | [ARSO](https://www.arso.gov.si/en/), latest river data | About 190 gauges with a level or flow | 30 min | Flood levels where published | [ARSO](https://www.arso.gov.si/en/) |

Every station is a device of type River gauge station (manufacturer: its source) with Water Level, Water Level Trend, Flood Stage, Flood Alert, Low Water, the three threshold numbers plus Low Water Level, Station Information, Last Reading, Data Age and Data Stale, plus Discharge where the gauge measures flow. Irish stations also have the extra sensors in the [sensor table](entities.md#sensors). Levels are in metres on each gauge's own datum unless a country says otherwise. Where the station's record gives no default thresholds, Flood Stage and Flood Alert show unknown until you set your own. Low Water Level starts empty at every station except German gauges that publish a mean low water (see [Germany](#germany)): set your own level and Low Water follows it. Czech stations have no Flood Stage, Flood Alert, Low Water or threshold numbers (see [Czechia](#czechia)). Outages and stale readings behave as in [How the data is updated](troubleshooting.md#how-the-data-is-updated).

## Ireland

- **Stations:** any gauge published on [waterlevel.ie](https://waterlevel.ie/hydro-data/), the OPW's network. Gauges run by other bodies (for example the EPA) are included only where waterlevel.ie publishes them. Most have a water level. Many also report temperature, battery and signal, and a few have a back-up logger or a salinity probe.
- **Updates:** every 15 minutes, from one OPW latest-readings file shared by all your stations. Each station also reads its last 7 days of level for `week_min`, `week_max` and the trend, and uses the newer reading. Daily mean, min and max come from a summary file that waterlevel.ie updates daily, so they describe yesterday. Discharge and Flow Percentile come from OPW Hydro-Data. Coordinates and the station's history, used to suggest thresholds, are read once when you add it.
- **Thresholds:** OPW's alarm levels, else suggestions from the station's daily record, else none, and Flood Stage is unknown until you set your own.
- **Limits:** each station downloads its own week of readings every 15 minutes. The river and station lists are read from waterlevel.ie's web pages, so browsing by river can fail if the site changes, but adding by station number still works. A few sensors on one or two stations (rainfall intensity, total dissolved solids, a second temperature, retired probes) are left out because waterlevel.ie doesn't publish their units.

## England

- **Stations:** any river gauge in the Environment Agency's real-time flood-monitoring API that reports a level, including tidal gauges. Also Downstream Water Level, Rainfall, Wind Speed, Wind Direction, Water Temperature, Air Temperature and Water Speed where the station measures them. No Water Level OD, daily summaries, battery, signal or Flow Percentile.
- **Updates:** every 15 minutes, from the latest-readings feed shared by all your England stations (fetched at most once every 15 minutes, as the API asks). Each station also reads its last few hours of level for the trend.
- **Thresholds:** from the station's published stage scale: Watch and Alert sit halfway and four fifths of the way from the top of its typical range to its highest recent level, and Serious is that highest level. Stations with no stage scale have none.
- **Limits:** the service is in beta, has no guarantee, and must not be used where safety depends on it.

## Scotland

- **Stations:** any river gauge in SEPA's time series service that reports a level, with Discharge where SEPA derives a flow and Rainfall at stations with a rain gauge. Levels are metres above Ordnance Datum. No Flow Percentile or daily summaries.
- **Updates:** every 30 minutes, one request per station for its last 3 hours of level.
- **Thresholds:** the levels the station's daily mean exceeds 5%, 1% and 0.1% of the time become Watch, Alert and Serious, read once from its whole record. Stations with under a year of history have none.
- **Limits:** SEPA allows anonymous access a daily allowance of 5,000 credits per IP address, shared by everything on that address. A station uses about 50 a day, so many stations could use it up. SEPA hasn't said whether regular polling is welcome, so 30 minutes is the minimum. If you hit the limit, sensors keep their last readings and flag them stale.

## Germany

- **Stations:** any gauge on the federal waterways in PEGELONLINE that reports a level (rivers, canals and coasts used for shipping, not state-run gauges on small rivers). Also every other measurement PEGELONLINE publishes in a known unit, most at only a handful of gauges: water and air temperature, oxygen, pH, conductivity, turbidity, water speed, clearance height, wind, humidity, visibility, groundwater level, stored volume and wave sensors. No Flow Percentile, daily summaries, battery or signal.
- **Updates:** every 15 minutes, one request for the newest level and discharge and another for 3 hours of levels (for the trend). PEGELONLINE reports centimetres, converted to metres.
- **Thresholds:** the gauge's navigation marks. Watch is Marke I, Serious is Marke II or the highest navigable level (whichever is higher), and Alert is halfway. Only 58 of 669 gauges have them, so most have none. Low Water Level starts at the gauge's mean low water (MNW) where PEGELONLINE publishes one; stations added before it was introduced get it the next time the integration loads.
- **Limits:** no request limit is stated. PEGELONLINE's flow direction (unit `MGN`) is left out because its unit is unclear, and so is turbidity reported in NTU. Conductivity in mS/cm, water speed in cm/s and turbidity in FNU are converted. Home Assistant's own IMGW-PIB integration has a hydrological alert entity that this one doesn't; use it beside this one if you want that.

## Poland

- **Stations:** any IMGW-PIB gauge that reports a level, with Discharge where IMGW publishes a flow, Water Temperature at about one gauge in eight, and Ice Cover and three Vegetation Cover sensors where a gauge has an observation. No Flow Percentile, daily summaries, battery or signal.
- **Updates:** every 15 minutes, one small request per station. IMGW publishes only the newest reading, so the trend comes from readings seen since Home Assistant started and shows unknown until there are enough. IMGW publishes centimetres, which the integration converts to metres.
- **Thresholds:** IMGW's warning level (Watch) and alarm level (Alert). Serious has no default. About two thirds of gauges publish them (599 of 890).
- **Limits:** IMGW's timestamps have no time zone and are read as UTC, which matches the winter data checked, so report readings that look an hour or two old in summer. Ice and vegetation come from observers who record them now and then: Ice Cover shows unknown after 2 days and the vegetation covers after 30. The ice code is read as tenths of the surface, as Home Assistant's own integration does; IMGW's legend is unchecked. Home Assistant's own IMGW-PIB integration has a hydrological alert entity that this one doesn't.

## Canada

- **Stations:** any Environment and Climate Change Canada river gauge (about 2,100, run with the provinces and territories) that has reported a level in the last few hours, with Discharge where it reports flow. It publishes only level and discharge. Levels are metres on each station's own datum, so they can't be compared between stations.
- **Updates:** every 15 minutes, one request per station for its last few hours of readings. The API publishes no rate limit.
- **Thresholds:** as for Scotland, from up to the last 10,000 daily means. Stations with under a year of history have none.
- **Limits:** real-time data is provisional and can be revised later. A gauge may be out of service for ice or maintenance, so its readings are kept as stale.

## France

- **Stations:** any in-service river gauge in Hub'Eau's hydrometry API, which publishes the Vigicrues network's real-time readings, with Discharge where the gauge measures flow. Each station's device sits under a France device.
- **Updates:** every 15 minutes, one request for all your French stations.
- **Thresholds:** Hub'Eau publishes none, so Flood Stage and Flood Alert show unknown until you set your own.
- **Limits:** no request limit is published.

## United States

- **Stations:** any stream gauge in USGS's real-time water data that reports a gage height or discharge. Each station's device sits under a United States device. Heights and flows are converted from feet and cubic feet per second. Also Water Temperature, Air Temperature, Conductivity, Oxygen, pH and Turbidity at the sites that have a live sensor for them, read in the same request.
- **Updates:** every 15 minutes, one request for all your US stations.
- **Thresholds:** where NOAA's National Water Prediction Service has flood stages for the same USGS site, the first three of its action, minor, moderate and major stages that the gauge defines become Watch, Alert and Serious, and all four show on Station Information. Other gauges have none.
- **Limits:** USGS data are provisional and can be revised.

## Czechia

- **Stations:** any river gauge in ČHMÚ's open hydrology data. Each station's device sits under a Czechia device. Levels are converted from centimetres. Also Water Temperature at the stations that measure it (about two in five).
- **Updates:** every 30 minutes, one file per station. The files change every 10 minutes at most.
- **Thresholds:** none. The integration provides no flood alerts for Czechia, because ČHMÚ's terms don't allow using its data to issue warnings: there is no Flood Alert, Flood Stage or threshold entity, and the options have no alert stage. ČHMÚ's flood activity degrees 1, 2 and 3 show as attributes of Station Information, so your own automations or blueprints can use them with the Water Level.
- **Limits:** ČHMÚ asks for no excessive downloading, so 30 minutes is the minimum.

## Luxembourg

- **Stations:** the river gauges in the Administration de la gestion de l'eau's measured water levels. Each station's device sits under a Luxembourg device. A gauge is left out of the search where the geoportail's station layer gives no position for it.
- **Updates:** every 15 minutes, one levels file for all your Luxembourg stations. Its times are Luxembourg local time and are converted.
- **Thresholds:** the levels file publishes none, so Flood Stage and Flood Alert show unknown until you set your own.
- **Limits:** readings are indicative, as the Luxembourg flood portal says.

## Lithuania

- **Stations:** the river gauges in LHMT's hydrology API (about 100). Each station's device sits under a Lithuania device. Levels are converted from centimetres. Also Water Temperature, which LHMT leaves out while there is ice. A gauge whose name repeats on another water shows its water body in brackets.
- **Updates:** every 30 minutes, one request per station. The gauges report once an hour.
- **Thresholds:** LHMT publishes none, so Flood Stage and Flood Alert show unknown until you set your own.
- **Limits:** LHMT's daily discharge is published only as history, years behind, so there is no Discharge. LHMT allows 180 requests a minute from one address.

## Finland

- **Stations:** the places in SYKE's hydrology data that are in continuous use and measure a level (about 800, mostly lakes) or a discharge (about 460). SYKE's places measure one quantity each, so a discharge place is its own station, named with "(discharge)" after it, and has Discharge but no Water Level. Levels are converted from centimetres and stay on the gauge's own datum. Each station's device sits under a Finland device.
- **Updates:** SYKE publishes one value a day, so stations are read every 3 hours and a value counts as stale after 48 hours. Water Level Trend shows unknown, as one value a day is too few to give a trend. Change both under the options.
- **Thresholds:** SYKE publishes none, so Flood Stage and Flood Alert show unknown until you set your own.
- **Limits:** values SYKE flags as possibly erroneous are left out. Water temperature, ice thickness and the level on SYKE's national height system (N2000) are separate places or conversions and are left out. SYKE states no request limit.

## Netherlands

- **Stations:** the surface water locations in Rijkswaterstaat's catalogue that measure a water height or a discharge (about 900, including coastal and tidal ones). Each station's device sits under a Netherlands device. Heights are converted from centimetres and are metres on NAP (Amsterdam Ordnance Datum) at nearly every location; Station Information shows the datum. Also Discharge and Water Temperature where the location measures them. A location with only a discharge has no Water Level.
- **Updates:** every 15 minutes, one request per station. The service keeps many retired series for each location, so each reading is the newest valid one, and a location with no reading in 14 days can't be added.
- **Thresholds:** Rijkswaterstaat publishes none with the readings, so Flood Stage and Flood Alert show unknown until you set your own. On a tidal location the level rises and falls with the tide (see [Coastal and tidal stations](#coastal-and-tidal-stations)).
- **Limits:** the service gives only the newest reading, so Water Level Trend is worked out from the readings seen since Home Assistant started and shows unknown for the first hour. Rijkswaterstaat states no request limit. Its readings are unvalidated.

## Sweden

- **Stations:** the stations in service in SMHI's discharge observations (about 265). Each station's device sits under a Sweden device. A Swedish station has Discharge and no Water Level.
- **Updates:** every 15 minutes, one request per station. SMHI measures the discharge every 15 minutes.
- **Thresholds:** none, and there is no level, so Flood Stage and Flood Alert show unknown.
- **Limits:** SMHI's water levels are daily values for ten large lakes, in a datum that isn't comparable with other gauges, and its river temperature has no station in service, so neither is added. Discharge values can be revised after the fact.

## Switzerland

- **Stations:** the federal gauges in the FOEN's hydrological data, read through [Existenz](https://api.existenz.ch/), a free third-party service that mirrors it. A station has Water Level (metres, above the gauge's datum or sea level), Discharge, Water Temperature, Oxygen, pH and Conductivity where it measures them. Turbidity is left out because its unit is not a standard one.
- **Updates:** every 15 minutes, one shared request for every station.
- **Thresholds:** none published, so Flood Stage and Flood Alert show unknown until you set your own. The FOEN's danger levels are not in the data.
- **Limits:** Existenz is not run by the FOEN. It is free for non-commercial use, gives no availability guarantee and asks users to credit the FOEN. The FOEN's own terms of use apply to the data, and getting any licence the FOEN requires for your use is your responsibility. Water Level Trend is worked out from the readings seen since Home Assistant started.

## Denmark

- **Stations:** the rivers, lakes and coastal places in VanDa that have reported a water level or discharge in the last week (about 1,200). A station has Water Level, in metres on the gauge's own zero, Discharge where it measures flow (about 200), and Battery Voltage of its datalogger (a diagnostic sensor, disabled by default) where it reports one. Each station's device sits under a Denmark device. Groundwater wells are not included, and neither are VanDa's temperature, oxygen and conductivity series, which no station has reported lately.
- **Updates:** every 15 minutes, one request for each sensor of a station. Gauges report every 10 minutes to an hour.
- **Thresholds:** none published, so Flood Stage and Flood Alert show unknown until you set your own.
- **Limits:** VanDa's list is a large download (a few megabytes), so searching Denmark takes a moment. Levels are staff gauge readings from each gauge's own zero, not heights above sea level. The service states no request limit and gives no guarantee of availability. A station whose gauge stops reporting for a week can't be added.

## Norway

> **Not tested against the live service.** NVE's HydAPI needs a personal API key, and this country was written from NVE's published API description without one. The first people to use it may find a mismatch. Please report it on the [issue tracker](https://github.com/macuistin/ha-waterlevels/issues).

- **API key:** NVE gives the data only to users with their own free key. Create one at [hydapi.nve.no/Users](https://hydapi.nve.no/Users) with your email address, then paste it when you choose Norway. Home Assistant checks it, stores it in the Norway entry and sends it only to NVE. If NVE stops accepting it, Home Assistant asks for a new one. To change a working key, open the Norway entry's menu and choose **Reconfigure**. The key is hidden in downloaded diagnostics.
- **Stations:** the gauges in HydAPI that have reported a water level or discharge in the last week. A station has Water Level (metres, on the gauge's own zero), Discharge and Water Temperature where it measures them. Each station's device sits under a Norway device. Norway's other parameters (air temperature, groundwater, snow and more) are left out for now.
- **Updates:** every 30 minutes, one request per station for its hourly values.
- **Thresholds:** none are used, so Flood Stage and Flood Alert show unknown until you set your own.
- **Limits:** NVE gives each key a request limit and blocks a client that goes over it, but doesn't publish the number. Hourly values are means, so the level can be up to an hour old.

## Wales

> **Not tested against the live service.** Natural Resources Wales (NRW) gives its data only to users with a personal API key, and this country was written without one, from the field names another open Home Assistant integration reads. The first people to use it may find a mismatch. Please report it on the [issue tracker](https://github.com/macuistin/ha-waterlevels/issues).

- **API key:** sign up at the [NRW API portal](https://api-portal.naturalresources.wales/products), subscribe to "Open Data – River Levels, Rainfall and Sea Data API" and copy the key. Paste it when you choose Wales. Home Assistant checks it, stores it in the Wales entry and sends it only to NRW. If NRW stops accepting it, Home Assistant asks for a new one. To change a working key, open the Wales entry's menu and choose **Reconfigure**. The key is hidden in downloaded diagnostics.
- **Stations:** the river gauges in NRW's station list that have reported a level in the last week. A station has Water Level in metres on the gauge's own zero. Each station's device sits under a Wales device. NRW's rainfall and sea level readings, and England's gauges along the border, are not included.
- **Updates:** every 15 minutes, with one request for all the stations in the entry.
- **Thresholds:** none are published, so Flood Stage and Flood Alert show unknown until you set your own.
- **Limits:** NRW's readings are unvalidated, so they are not for uses that need quality-controlled data, and it may be kept for a year at most (this integration stores none). Each key has a call quota that NRW doesn't publish. If it is used up, the readings stop updating until it resets, and the last values stay.

## Flanders

- **Stations:** the gauges in Waterinfo.be's download service that have reported a level in the last week (about 1,000), from the Flemish Environment Agency (VMM) and the other Flemish water managers. A station has Water Level in metres above the Belgian TAW datum, and Discharge, Water Temperature, Water Speed, pH, Conductivity and Oxygen where it measures them. Where the level is taken upstream of a weir, the level downstream is its own sensor. Each station's device sits under a Flanders device. Gauges that measure only flow or rain are not included.
- **Updates:** every 15 minutes, one request for a station. Gauges report every 15 minutes.
- **Thresholds:** about a quarter of the gauges publish alarm levels. Watch is its pre-vigilance level (its vigilance level when it has no pre-vigilance one), Alert its pre-alarm level and Serious its alarm level. Most gauges publish only some of them, and Flood Stage works with the ones there are. Without any, Flood Stage and Flood Alert show unknown until you set your own.
- **Limits:** the download service states no request limit and gives no guarantee of availability. It is the service Waterinfo.be offers for downloading its data, not a documented API for Home Assistant. A gauge whose level stops reporting for a week can't be added.

## Wallonia

- **Stations:** the gauges on the SPW's hydrometry portal that have reported a level in the last week (about 190), from its open KiWIS service. A station has Water Level in metres on the gauge's own zero, Discharge at about four in five, Water Temperature at about 20, and Battery Voltage of its datalogger at about 20 (a diagnostic sensor, disabled by default). Each station's device sits under a Wallonia device. Rain gauges and gauges that report only flow are not included, and neither are the portal's air temperature series.
- **Updates:** every 15 minutes, one request for a station. Gauges report every 10 minutes.
- **Thresholds:** about 170 gauges publish alarm thresholds 1 to 3, which become Watch, Alert and Serious. A fourth, where a gauge has one, is shown on Station Information. Without any, Flood Stage and Flood Alert show unknown until you set your own.
- **Limits:** the portal states no request limit and gives no guarantee of availability. Its terms allow you to download the data but not to pass it on to anyone else, so this integration only reads it for your own Home Assistant. Station names are the portal's own, with no water body.

## Colombia

> **Data a day or two old.** IDEAM adds its automatic gauges' readings to the open data portal in a daily batch, so the newest value is usually one to two days old and not suited to flood warnings. Water Data Stale shows only after three days. Use IDEAM's own channels for anything urgent.

- **Stations:** the automatic river gauges in IDEAM's open data set of hourly river levels that have reported in the last week (about 180). A station has Water Level in metres above the gauge's own reference, and Water Level Trend. The department, municipality and hydrographic zone are on Station Information. Each station's device sits under a Colombia device.
- **Updates:** every 3 hours, one request for a station. The portal's times carry no time zone, so they are read as Colombian time (UTC-5).
- **Thresholds:** none are published, so Flood Stage and Flood Alert show unknown until you set your own.
- **Limits:** the readings are raw and not validated by IDEAM, and may hold errors from faulty sensors (readings below -50 m are dropped). IDEAM says they can't be used as legal evidence of a flood. The portal gives no guarantee of availability.

## Lombardy

- **Stations:** the river gauges in ARPA Lombardia's sensor list that are in service (about 80), from the region's open data portal. A station has Water Level in metres on the gauge's own zero (the portal gives centimetres), and Discharge at about a third of them. Each station's device sits under a Lombardy device. The province and the station's height above sea level are on Station Information. The portal's rain, snow, wind and temperature sensors, and sensors that are no longer in service, are not included. Lombardy is a region of Italy; no other Italian region is covered yet.
- **Updates:** every 15 minutes, with one request for all the stations in the entry. The sensors report every 10 minutes, and their values reach the portal about 45 minutes later.
- **Thresholds:** none are published, so Flood Stage and Flood Alert show unknown until you set your own.
- **Limits:** the readings are not validated by ARPA Lombardia, so they are not for uses that need quality-controlled data. The portal gives no guarantee of availability and may limit requests that come in too fast; one request every 15 minutes is well under that. A gauge that has not reported for a week can't be added.

## Slovenia

- **Stations:** the gauges in ARSO's latest river data that have reported a level or flow in the last week (about 190). A station has Water Level in metres on the gauge's own zero (ARSO gives centimetres), Discharge at most of them and Water Temperature at almost all. Each station's device sits under a Slovenia device. A station's flood flows and the height of its gauge zero above sea level are shown on Station Information.
- **Updates:** every 30 minutes, with one request for all the stations in the entry. ARSO refreshes its file every 30 minutes.
- **Thresholds:** about 24 gauges publish three flood levels, which become Watch, Alert and Serious. Without them, Flood Stage and Flood Alert show unknown until you set your own.
- **Limits:** ARSO gives each gauge's newest reading only, so Water Level Trend is worked out from the readings seen since Home Assistant started. The page that holds this file states no licence or request limit of its own (see [Data & Attribution](attribution.md)). Wave height and direction, which one gauge reports, are not included.

## Coastal and tidal stations

Some stations measure the sea, not a river: Irish stations named as ports, piers, quays or docks, such as Youghal Quay or Limerick Dock, and English gauges that report a tidal level. They work like any other station, but the level rises and falls with the tide twice a day.

- Water Level Trend shows the tide turning, not a river rising or falling.
- Flood thresholds on a tidal station describe the sea, not a river. Irish tidal stations usually have OPW alarm levels and a long daily record, so their thresholds start from those, not from fixed values, and England's start from the station's stage scale. They are statistics, not tide or surge warnings: check them, and set your own for the height at which you want to be told.
- A station that reports a Water Level OD gives the level above Ordnance Datum, which is a fixed reference you can compare between stations.
