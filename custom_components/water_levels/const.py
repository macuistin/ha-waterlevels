"""Constants for the Water Levels integration."""

DOMAIN = "water_levels"

STATION_PAGE_URL = "https://waterlevel.ie/{station_padded}/"

# Live 15-minute sensors, by OPW sensor code.
# Names, units and device classes are in sensor.py, names and icons in strings.json
# and icons.json.
SENSOR_TYPES = ("0001", "0011", "OD", "0002", "0003", "0014", "0012", "0013", "0015")

# The sensor code that carries the main water level and drives the flood stage
WATER_LEVEL = "0001"

FLOOD_STAGES = ["normal", "watch", "alert", "serious"]

# Flood threshold number entities, one per stage above normal
THRESHOLD_ENTITIES = ("watch", "alert", "serious")

# The low-water threshold number. It is kept apart from THRESHOLD_ENTITIES: the flood stage
# sorts those upwards, and a low level is below normal, not above it. No default: a station
# has one only where its source publishes a low level, or once the user sets it.
LOW_WATER = "low_water"

# Daily aggregate sensors, worked out from the day of readings
# Key format: "{source_sensor}_daily_{stat}"
SUMMARY_SENSOR_TYPES = {
    "0001_daily_mean": {"summary_source": "0001", "summary_col": "mean"},
    "0001_daily_min": {"summary_source": "0001", "summary_col": "min"},
    "0001_daily_max": {"summary_source": "0001", "summary_col": "max"},
}

# Where the current discharge sits in the station's record, as a percentile
FLOW_PERCENTILE = "flow_percentile"
# Water level rate of change, worked out from the last hours of readings
TREND_RATE = "trend_rate"

CONF_STATION = "station"
CONF_STATIONS = "stations"
CONF_STATION_NAME = "station_name"
CONF_AVAILABLE_SENSORS = "available_sensors"
# The provider's `sensors_version` when the station last looked for its sensors
CONF_SENSORS_VERSION = "sensors_version"
CONF_LATITUDE = "latitude"
CONF_LONGITUDE = "longitude"
# Flood thresholds suggested from the station's own history (see thresholds.py)
CONF_SUGGESTED_THRESHOLDS = "suggested_thresholds"
# Set on a station just added, until the days before it are in Home Assistant's statistics
CONF_SILENT_WHEN_ADDED = "silent_when_added"
CONF_WANTS_PAST_MONTH = "wants_past_month"
# What is published about the station: its details and reference levels
CONF_STATION_INFO = "station_info"
# The floods the station has recorded, and what the water reached at a level
CONF_PAST_FLOODS = "past_floods"
# The station's published flow percentiles ({} when it publishes none)
CONF_FLOW_PERCENTILES = "flow_percentiles"

# Options (Settings → Devices & services → Configure)
CONF_SCAN_INTERVAL = "scan_interval"  # minutes
CONF_STALE_HOURS = "stale_hours"
CONF_REDETECT = "redetect_sensors"
DEFAULT_SCAN_INTERVAL = 15
MAX_SCAN_INTERVAL = 180
MIN_SCAN_INTERVAL = 15  # the service reads its publishers no more often
DEFAULT_STALE_HOURS = 3
# Lowest flood stage that turns the Flood Alert binary sensor on
CONF_ALERT_STAGE = "alert_stage"
DEFAULT_ALERT_STAGE = "watch"

# Where a station's data comes from. Entries made before there were several sources
# have no CONF_SOURCE and are OPW.
CONF_SOURCE = "source"
SOURCE_OPW = "opw"
SOURCE_EA = "ea"
# Environment Agency (England) stations: the RLOI id its flood warning pages use
CONF_RLOI_ID = "rloi_id"
EA_STATION_PAGE_URL = "https://check-for-flooding.service.gov.uk/station/{rloi_id}"

# SEPA (Scotland)
SOURCE_SEPA = "sepa"
# SEPA limits how much may be read in a day, so its stations update half as often
SEPA_SCAN_INTERVAL = 30
# The station's page on SEPA's water levels website, by its station number
SEPA_STATION_PAGE_URL = "https://waterlevels.sepa.org.uk/Station/{station}"

# A config entry is one station (every entry made before country entries), or a country.
# Earlier versions held one subentry per station. Only migration.py reads them now.
CONF_ENTRY_KIND = "entry_kind"
ENTRY_KIND_COUNTRY = "country"
SUBENTRY_STATION = "station"
# Where the shared entry keeps its stations, by their ids
CONF_HELD_STATIONS = "held_stations"
# The stations a linked account gives this home: usually, and while changing them
CONF_ACCOUNT_STATIONS = "account_stations"
# The key the service gave this home for the linked account, in place of the code typed
CONF_ACCOUNT_KEY = "account_key"
# How many stations read by the service a home had before the service kept a limit
CONF_KEPT_STATIONS = "kept_stations"

# France: Hub'Eau's hydrometry API (Eaufrance, from the Vigicrues network)
SOURCE_FR = "fr"

# PEGELONLINE (Germany, the federal waterways authority WSV): stations by their Pegelnummer
SOURCE_PEGELONLINE = "pegelonline"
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
# Environment and Climate Change Canada (ECCC) stations
SOURCE_ECCC = "eccc"
# The station's page on the Water Office website, by its station number
ECCC_STATION_PAGE_URL = "https://wateroffice.ec.gc.ca/report/real_time_e.html?stn={station}"

# USA: USGS real-time water data, with NOAA National Water Prediction Service flood stages
SOURCE_US = "us"

# Czechia: the Czech Hydrometeorological Institute's (CHMI) open data
SOURCE_CZ = "cz"

# Luxembourg: the Administration de la gestion de l'eau's (AGE) measured water levels
SOURCE_LU = "lu"

# Lithuania: the Lithuanian Hydrometeorological Service's (LHMT) open API
SOURCE_LT = "lt"

# Finland: the Finnish Environment Institute's (SYKE) hydrology OData interface
SOURCE_FI = "fi"

# Netherlands: Rijkswaterstaat's WaterWebservices (the "DD-API", open data)
SOURCE_NL = "nl"
RWS_WATERINFO_URL = "https://waterinfo.rws.nl/"

# Sweden: SMHI's open hydrological observations
SOURCE_SE = "se"

# Switzerland: the Federal Office for the Environment's (FOEN) hydrological data
SOURCE_CH = "ch"
FOEN_HYDRODATA_URL = "https://www.hydrodaten.admin.ch/en/"
SOURCE_DK = "dk"
VANDAH_WEB_URL = "https://vandah.miljoeportal.dk/"
SOURCE_NO = "no"
NVE_WEB_URL = "https://sildre.nve.no/"
SOURCE_NRW = "nrw"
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
ARSO_WEB_URL = "https://www.arso.gov.si/en/"

# Lombardy (Italy): ARPA Lombardia's hydrometric sensors on the region's open data portal
SOURCE_LB = "arpal"
ARPAL_WEB_URL = "https://www.dati.lombardia.it/"

# Colombia: IDEAM's raw river levels on the national open data portal (Socrata)
SOURCE_CO = "ideam"
IDEAM_WEB_URL = "https://www.ideam.gov.co/"

# The Water Levels service, which reads the publishers so that no user needs an account or a
# key with any of them. The account host gives each Home Assistant its pass.
SERVICE_READINGS_URL = "https://api.waterlevels.stream"
SERVICE_ACCOUNT_URL = "https://account.waterlevels.stream"
# The station's id in the service, once it has been found there. A station without one is read
# from its publisher by the integration
CONF_SERVICE_STATION = "service_station"
# A station saved from its country's list, to be read once its entry is set up (`read_new.py`)
CONF_TO_READ = "to_read"
# The service's name of each of the station's sensors, by our sensor key
CONF_MEASUREMENTS = "measurements"
# A country's options that a station kept when its country's entry became the shared one
CONF_KEPT_OPTIONS = "kept_options"
# The one entry that holds the stations of every country
ENTRY_KIND_SHARED = "shared"
SHARED_ENTRY_UNIQUE_ID = "shared_stations"
SHARED_ENTRY_TITLE = "Water Levels"
