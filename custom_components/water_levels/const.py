"""Constants for the Water Levels integration."""

DOMAIN = "water_levels"

BASE_URL = "https://waterlevel.ie/data/{period}/{station}_{sensor}.csv"
STATION_PAGE_URL = "https://waterlevel.ie/{station_padded}/"
SUMMARY_URL = "https://waterlevel.ie/{station_padded}/{sensor}/summary/download/data.csv"
GEOJSON_URL = "https://waterlevel.ie/geojson/"
# Latest reading of every sensor on every station, in one file
LATEST_GEOJSON_URL = "https://waterlevel.ie/geojson/latest/"
GROUP_LIST_URL = "https://waterlevel.ie/group/list/"
GROUP_URL = "https://waterlevel.ie/group/{group_id}/"
HYDRO_DATA_URL = "https://waterlevel.ie/hydro-data/"
# OPW Hydro-Data time series for a station. param: S (level) or Q (flow);
# period: week (15-minute values) or year (daily values over the full record)
HYDRO_SERIES_URL = (
    "https://waterlevel.ie/hydro-data/data/internet/stations/0/{station}/{param}/{period}.json"
)

# A station's metadata, and its alarm levels (percentiles and annual maxima) for a
# parameter, S (level) or Q (flow), in OPW Hydro-Data's absolute datum
HYDRO_STATION_URL = "https://waterlevel.ie/hydro-data/data/internet/stations/0/{station}/index.json"
HYDRO_ALARM_URL = (
    "https://waterlevel.ie/hydro-data/data/internet/stations/0/{station}/{param}/alarmlevel.json"
)

# Live 15-minute sensors (fetched from the day/week CSV), by OPW sensor code.
# Names, units and device classes are in sensor.py, names and icons in strings.json
# and icons.json.
SENSOR_TYPES = ("0001", "0011", "OD", "0002", "0003", "0014", "0012", "0013", "0015")

# The sensor code that carries the main water level and drives the flood stage
WATER_LEVEL = "0001"

FLOOD_STAGES = ["normal", "watch", "alert", "serious"]

# Flood threshold number entities, one per stage above normal.
# Default values are reasonable starting points for Irish river stations based on OPW
# flood relief scheme engineering data for the River Barrow (Graiguenamanagh FRS).
# Each station's datum is different, so tune these to your specific gauge.
THRESHOLD_ENTITIES = {
    "watch": {"min": 0.0, "max": 15.0, "default": 1.50},
    "alert": {"min": 0.0, "max": 15.0, "default": 2.50},
    "serious": {"min": 0.0, "max": 15.0, "default": 3.50},
}

# The low-water threshold number. It is kept apart from THRESHOLD_ENTITIES: the flood stage
# sorts those upwards, and a low level is below normal, not above it. No default: a station
# has one only where its source publishes a low level, or once the user sets it.
LOW_WATER = "low_water"

# Daily aggregate sensors derived from the summary CSV (Datetime,Value,Min,Mean,Max)
# Key format: "{source_sensor}_daily_{stat}"
SUMMARY_SENSOR_TYPES = {
    "0001_daily_mean": {"summary_source": "0001", "summary_col": "mean"},
    "0001_daily_min": {"summary_source": "0001", "summary_col": "min"},
    "0001_daily_max": {"summary_source": "0001", "summary_col": "max"},
}

# Sensors read from OPW Hydro-Data rather than the waterlevel.ie files
HYDRO_SENSOR_TYPES = {
    "discharge": {"hydro_param": "Q", "hydro_series": "WEB.Cmd.Runoff"},
}
# Where the current discharge sits in the station's record, as a percentile
FLOW_PERCENTILE = "flow_percentile"
# Water level rate of change, worked out from the week of readings
TREND_RATE = "trend_rate"

CONF_STATION = "station"
CONF_STATION_NAME = "station_name"
CONF_AVAILABLE_SENSORS = "available_sensors"
# The provider's `sensors_version` when the station last looked for its sensors
CONF_SENSORS_VERSION = "sensors_version"
CONF_LATITUDE = "latitude"
CONF_LONGITUDE = "longitude"
# Flood thresholds suggested from the station's own history (see thresholds.py)
CONF_SUGGESTED_THRESHOLDS = "suggested_thresholds"
# What Hydro-Data publishes about the station: its details and reference levels
CONF_STATION_INFO = "station_info"
# The station's flow percentiles from Hydro-Data ({} when it publishes none)
CONF_FLOW_PERCENTILES = "flow_percentiles"

# Options (Settings → Devices & services → Configure)
CONF_SCAN_INTERVAL = "scan_interval"  # minutes
CONF_STALE_HOURS = "stale_hours"
CONF_REDETECT = "redetect_sensors"
DEFAULT_SCAN_INTERVAL = 15
MIN_SCAN_INTERVAL = 15  # OPW asks for no more than one fetch per 15 minutes
DEFAULT_STALE_HOURS = 3
# Lowest flood stage that turns the Flood Alert binary sensor on
CONF_ALERT_STAGE = "alert_stage"
DEFAULT_ALERT_STAGE = "watch"

# Where a station's data comes from. Entries made before there were several sources
# have no CONF_SOURCE and are OPW.
CONF_SOURCE = "source"
SOURCE_OPW = "opw"
SOURCE_EA = "ea"
# Environment Agency (England) stations: the measures read, the RLOI id its flood
# warning pages use, and its stage scale
CONF_LEVEL_MEASURE = "level_measure"
CONF_FLOW_MEASURE = "flow_measure"
# Other measures a station has, by sensor key (rainfall, wind, temperature, ...)
CONF_EXTRA_MEASURES = "extra_measures"
CONF_RLOI_ID = "rloi_id"

EA_BASE_URL = "https://environment.data.gov.uk/flood-monitoring"
# The latest reading of every measure on every station, in one call. The API asks for
# this rather than one call per station.
EA_LATEST_URL = f"{EA_BASE_URL}/data/readings?latest&_limit=10000"
EA_STATIONS_URL = f"{EA_BASE_URL}/id/stations"
EA_STATION_URL = f"{EA_BASE_URL}/id/stations/{{ref}}"
EA_READINGS_URL = f"{EA_BASE_URL}/id/measures/{{measure}}/readings"
EA_STATION_PAGE_URL = "https://check-for-flooding.service.gov.uk/station/{rloi_id}"

# SEPA (Scotland) stations: the time series read, by SEPA's time series ids
SOURCE_SEPA = "sepa"
# SEPA limits anonymous access by a daily allowance, so its stations update half as often
SEPA_SCAN_INTERVAL = 30
CONF_LEVEL_TS = "level_ts"
CONF_FLOW_TS = "flow_ts"
# SEPA: the station's rainfall series, where it has a rain gauge
CONF_RAIN_TS = "rain_ts"
SEPA_BASE_URL = "https://timeseries.sepa.org.uk/KiWIS/KiWIS"
# The station's page on SEPA's water levels website, by its station number
SEPA_STATION_PAGE_URL = "https://waterlevels.sepa.org.uk/Station/{station}"
# Sent with every request: the KiWIS service, as JSON
SEPA_PARAMS = {"service": "kisters", "type": "queryServices", "datasource": "0", "format": "json"}

# A config entry is one station (every entry made before country entries), or a country.
# A country entry holds a source's shared client and one subentry per station.
CONF_ENTRY_KIND = "entry_kind"
ENTRY_KIND_COUNTRY = "country"
SUBENTRY_STATION = "station"

# France: Hub'Eau's hydrometry API (Eaufrance, from the Vigicrues network)
SOURCE_FR = "fr"
HUBEAU_URL = "https://hubeau.eaufrance.fr/api/v2/hydrometrie"

# PEGELONLINE (Germany, the federal waterways authority WSV): stations by their Pegelnummer
SOURCE_PEGELONLINE = "pegelonline"
PEGELONLINE_BASE_URL = "https://www.pegelonline.wsv.de/webservices/rest-api/v2"
PEGELONLINE_STATIONS_URL = f"{PEGELONLINE_BASE_URL}/stations.json"
PEGELONLINE_STATION_URL = f"{PEGELONLINE_BASE_URL}/stations/{{station}}.json"
PEGELONLINE_MEASUREMENTS_URL = (
    f"{PEGELONLINE_BASE_URL}/stations/{{station}}/{{series}}/measurements.json"
)
# The station's page on PEGELONLINE, by its Pegelnummer
PEGELONLINE_STATION_PAGE_URL = "https://www.pegelonline.wsv.de/gast/stammdaten?pegelnr={station}"

# IMGW-PIB (Poland): stations by their id_stacji
SOURCE_IMGW = "imgw"
IMGW_BASE_URL = "https://danepubliczne.imgw.pl/api/data/hydro"
IMGW_STATION_URL = f"{IMGW_BASE_URL}/id/{{station}}"
IMGW_STATION_PAGE_URL = "https://hydro.imgw.pl/#/station/hydro/{station}"
# IMGW's terms of use require this wording wherever its data is shown
IMGW_ATTRIBUTION = (
    "Źródłem pochodzenia danych jest Instytut Meteorologii i Gospodarki Wodnej – "  # noqa: RUF001
    "Państwowy Instytut Badawczy"
)
# Environment and Climate Change Canada (ECCC) stations, from the MSC GeoMet OGC API
SOURCE_ECCC = "eccc"
ECCC_BASE_URL = "https://api.weather.gc.ca"
ECCC_STATIONS_URL = f"{ECCC_BASE_URL}/collections/hydrometric-stations/items"
ECCC_REALTIME_URL = f"{ECCC_BASE_URL}/collections/hydrometric-realtime/items"
ECCC_DAILY_URL = f"{ECCC_BASE_URL}/collections/hydrometric-daily-mean/items"
# The station's page on the Water Office website, by its station number
ECCC_STATION_PAGE_URL = "https://wateroffice.ec.gc.ca/report/real_time_e.html?stn={station}"

# USA: USGS real-time water data, with NOAA National Water Prediction Service flood stages
SOURCE_US = "us"
USGS_URL = "https://api.waterdata.usgs.gov/ogcapi/v0"
NWPS_URL = "https://api.water.noaa.gov/nwps/v1"

# Czechia: the Czech Hydrometeorological Institute's (CHMI) open data
SOURCE_CZ = "cz"
CHMI_URL = "https://opendata.chmi.cz/hydrology/now"
# The station's file name in CHMI's open data, which its station number is part of
CONF_OBJECT_ID = "object_id"

# Luxembourg: the Administration de la gestion de l'eau's (AGE) measured water levels
SOURCE_LU = "lu"
AGE_LEVELS_URL = "https://inondations.public.lu/dam-assets/ctie/datas/Water-Levels-LocalTime.csv"
AGE_STATIONS_URL = "https://features.geoportail.lu/collections/655/items"
# The station's name in AGE's levels file, which has no station numbers
CONF_AGE_NAME = "age_name"

# Lithuania: the Lithuanian Hydrometeorological Service's (LHMT) open API
SOURCE_LT = "lt"
LHMT_URL = "https://api.meteo.lt/v1/hydro-stations"

# Finland: the Finnish Environment Institute's (SYKE) hydrology OData interface
SOURCE_FI = "fi"
SYKE_URL = "https://rajapinnat.ymparisto.fi/api/Hydrologiarajapinta/1.1/odata"

# Netherlands: Rijkswaterstaat's WaterWebservices (the "DD-API", open data)
SOURCE_NL = "nl"
RWS_URL = "https://ddapi20-waterwebservices.rijkswaterstaat.nl"
RWS_WATERINFO_URL = "https://waterinfo.rws.nl/"

# Sweden: SMHI's open hydrological observations
SOURCE_SE = "se"
SMHI_URL = "https://opendata-download-hydroobs.smhi.se/api/version/latest"

# Switzerland: the Federal Office for the Environment's (FOEN / BAFU) hydrological data, read
# through Existenz, an unofficial free API that mirrors it
SOURCE_CH = "ch"
EXISTENZ_URL = "https://api.existenz.ch/apiv1/hydro"
FOEN_HYDRODATA_URL = "https://www.hydrodaten.admin.ch/en/"
SOURCE_DK = "dk"
VANDAH_URL = "https://vandah.miljoeportal.dk/api"
VANDAH_WEB_URL = "https://vandah.miljoeportal.dk/"
CONF_MEASUREMENT_POINT = "measurement_point"
SOURCE_NO = "no"
NVE_URL = "https://hydapi.nve.no/api/v1"
NVE_KEY_URL = "https://hydapi.nve.no/Users"
NVE_WEB_URL = "https://sildre.nve.no/"
SOURCE_NRW = "nrw"
NRW_URL = "https://api.naturalresources.wales/rivers-and-seas/v1/api"
NRW_KEY_URL = "https://api-portal.naturalresources.wales/products"
NRW_WEB_URL = "https://rivers-and-seas.naturalresources.wales/"

# Flanders: Waterinfo (the Flemish Environment Agency, VMM, and the other Flemish water
# managers), through its KiWIS download service
SOURCE_FL = "vmm"
WATERINFO_URL = "https://download.waterinfo.be/tsmdownload/KiWIS/KiWIS"
WATERINFO_WEB_URL = "https://waterinfo.vlaanderen.be/"
# A station's series, by sensor key, as {sensor: the source's series or sensor id}
CONF_SERIES = "series"

# Wallonia: the Service public de Wallonie's hydrometry portal (SPW Mobilité et Infrastructures),
# through its KiWIS service
SOURCE_WL = "spw"
SPW_URL = "https://hydrometrie.wallonie.be/services/KiWIS/KiWIS"
SPW_WEB_URL = "https://hydrometrie.wallonie.be/"

# Slovenia: the Slovenian Environment Agency (ARSO), which publishes every gauge in one XML file
SOURCE_SI = "arso"
ARSO_URL = "https://www.arso.gov.si/xml/vode/hidro_podatki_zadnji.xml"
ARSO_WEB_URL = "https://www.arso.gov.si/en/"

# Lombardy (Italy): ARPA Lombardia's hydrometric sensors on the region's open data portal
SOURCE_LB = "arpal"
ARPAL_SENSORS_URL = "https://www.dati.lombardia.it/resource/nf78-nj6b.json"
ARPAL_VALUES_URL = "https://www.dati.lombardia.it/resource/647i-nhxk.json"
ARPAL_WEB_URL = "https://www.dati.lombardia.it/"

# Colombia: IDEAM's raw river levels on the national open data portal (Socrata)
SOURCE_CO = "ideam"
IDEAM_URL = "https://www.datos.gov.co/resource/bdmn-sqnh.json"
IDEAM_WEB_URL = "https://www.ideam.gov.co/"

# The Water Levels service, which reads the publishers so that no user needs an account or a
# key with any of them. The account host gives each Home Assistant its pass.
SERVICE_READINGS_URL = "https://api.waterlevels.stream"
SERVICE_ACCOUNT_URL = "https://account.waterlevels.stream"
# Who reads a station's publisher: the service, or this integration where the service can't
CONF_READ_BY = "read_by"
READ_BY_SERVICE = "service"
READ_BY_INTEGRATION = "integration"
# The station's id in the service, where it isn't the station's own number
CONF_SERVICE_STATION = "service_station"
# The service's name of each of the station's sensors, by our sensor key
CONF_MEASUREMENTS = "measurements"
# A country's options that a station kept when its country's entry became the shared one
CONF_KEPT_OPTIONS = "kept_options"
# The one entry that holds the stations of every country
ENTRY_KIND_SHARED = "shared"
SHARED_ENTRY_UNIQUE_ID = "shared_stations"
SHARED_ENTRY_TITLE = "Water Levels"
