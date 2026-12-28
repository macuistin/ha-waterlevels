# Water Levels

Rules for AI assistants and contributors working in this repo.

## What this is

A Home Assistant custom integration, distributed through HACS, that reads river gauge data
published by OPW on waterlevel.ie (Ireland), the Environment Agency (England), SEPA (Scotland),
PEGELONLINE of the WSV (Germany), IMGW-PIB (Poland) and Environment and Climate Change Canada (ECCC).
It is unofficial: never present it as made or endorsed by waterlevel.ie, the OPW, the Environment
Agency, SEPA, the WSV, IMGW-PIB or ECCC, and never copy their logos. The display name is "Water Levels";
the domain is `water_levels`.

The repo holds the Platinum tier of the Home Assistant quality scale (and so Bronze, Silver
and Gold) and meets the HACS standard. `manifest.json` says so with `quality_scale` (`platinum`),
and `test_manifest_quality_scale_matches_the_held_tier` keeps it equal to the tier named here.
It also sets `categories` (`weather_alerts.public_warnings`, for the Flood Alert; one to three values from
https://contributors.home-assistant.io/core/integrations/categories/), a different key from `integration_type`.
Keep both: the rules under **Standards** say what each one asks of every change, and
`tests/test_standards.py` checks the ones a machine can.
`custom_components/water_levels/quality_scale.yaml` lists each rule as done, exempt or
todo. Keep it true: update it in the same PR as the change, give every exemption a reason,
and don't claim a rule the code doesn't meet.

## Layout

| Path | Role |
| --- | --- |
| `api.py` | `WaterlevelApi` and pure `parse_*` functions: every request to waterlevel.ie and all parsing |
| `ea_api.py` | `EnvironmentAgencyApi` and its pure `parse_*` functions: every request to the Environment Agency API and its parsing |
| `country.py` | `CountryProvider` (the shared client of one country and its station coordinators), `CountryRuntime` (one provider for each country of an entry), `COUNTRY_PROVIDERS`, `station_coordinators(entry)`, `station_source(entry, subentry)` and the country device. Every country's stations are `station` subentries of the one shared entry (`is_shared_entry`), each with its `source`; a country that needs the user's key (Norway) has an entry of its own, which holds it |
| `service_api.py` | `ServiceClient`: every request to the Water Levels service. It gets and renews this Home Assistant's pass (kept with `Store`), and reads stations, series, levels, days and batches of 20 |
| `service_readings.py` | `SharedReadings`: one round of requests for every series due, whatever the country, with ETags, and slower when a home has so many that it would pass the day's allowance |
| `service_sensors.py` | The service's name of each measurement by our sensor key, and what is worked out from a day of levels. A measurement the service gains goes in here, with its country's `sensors_version` raised |
| `service_station.py`, `service_country.py` | `ServiceStation` and `ServiceCountryProvider`, put in front of a country's own coordinator and provider by `through_service`, so the station keeps its ids, device, limits and thresholds and only the reading changes. A station the service doesn't list, or that could not be looked up yet, is still read by the country's own reader (`read_by`) |
| `add_station.py` | What every way of adding a station shares: reading it, the service's limit, the entry it goes in, and `StationRefused` |
| `search.py`, `country_flow.py` | The map search every country shares (`async_search_map`, `found_nearby`, the location form, labels) and the **Add station** subentry flow (of any country in the shared entry, of one country in Norway's). A country supplies only `CountryProvider.async_search` and `async_subentry_data`. The search of Norway's own entry opens inside the country when home is outside it (`search_start`), and an empty search names the nearest station (`search_country_or_nearest`, `nearest_reach`) |
| `hubeau_api.py`, `hubeau_coordinator.py` | France: `HubeauApi` and `FranceProvider`/`FranceCoordinator` (one request for every station of the entry, through `SharedFetch`) |
| `usgs_api.py`, `usgs_coordinator.py` | USA: `UsgsApi` (USGS OGC API readings, NOAA NWPS flood stages) and `UsaProvider`/`UsaCoordinator`; the first three NOAA stages a gauge defines become Watch, Alert and Serious |
| `chmi_api.py`, `chmi_coordinator.py` | Czechia: `ChmiApi` (one file per station, metadata with flood degrees) and `CzechiaProvider`/`CzechiaCoordinator`; stations read every 30 minutes at most |
| `age_api.py`, `age_coordinator.py` | Luxembourg: `AgeApi` (the AGE's levels file, local time converted to UTC, joined to the geoportail station layer) and `LuxembourgProvider`/`LuxembourgCoordinator` |
| `lhmt_api.py`, `lhmt_coordinator.py` | Lithuania: `LhmtApi` (one request per station, hourly levels in cm) and `LithuaniaProvider`/`LithuaniaCoordinator`; stations read every 30 minutes |
| `syke_api.py`, `syke_coordinator.py` | Finland: `SykeApi` (SYKE's OData interface; a place measures one quantity, so a level place and a discharge place are separate stations; one value a day) and `FinlandProvider`/`FinlandCoordinator`; stations read every 3 hours and are stale after 48 (`default_stale_hours` on a coordinator sets a source's own stale default) |
| `rws_api.py`, `rws_coordinator.py` | Netherlands: `RwsApi` (Rijkswaterstaat's WaterWebservices, a JSON POST API; many retired series per location, so the newest valid one wins) and `NetherlandsProvider`/`NetherlandsCoordinator`; one request per station every 15 minutes; the trend from the readings seen since start. A coordinator's `reading_keys` names the sensors that say a station is reporting (a discharge-only station has no level) |
| `smhi_api.py`, `smhi_coordinator.py` | Sweden: `SmhiApi` (SMHI's discharge every 15 minutes; its level and temperature are left out, see the README) and `SwedenProvider`/`SwedenCoordinator`; discharge-only stations, with SMHI's attribution on every entity |
| `existenz_api.py`, `existenz_coordinator.py` | Switzerland: `ExistenzApi` (the FOEN's hydrological data through the unofficial Existenz mirror; one bulk request for every station) and `SwitzerlandProvider`/`SwitzerlandCoordinator`; the trend comes from `CountryStationCoordinator.trend_from_seen` |
| `vandah_api.py`, `vandah_coordinator.py` | Denmark: `VandahApi` (Danmarks Miljøportal's VanDa hydrometry API; a station is a place plus a measurement point, positions in UTM 32N turned into latitude and longitude by `utm32_to_wgs84`, levels in cm and flows in l/s) and `DenmarkProvider`/`DenmarkCoordinator`; one request per sensor per station every 15 minutes; the battery voltage comes from the general `measurements/results/all` call, which needs `examinationTypeSc`, and a station must report a level or flow to be listed) |
| `nve_api.py`, `nve_coordinator.py` | Norway: `NveApi` (NVE's HydAPI, hourly values, the user's key in `X-API-Key`; its Series call takes one `Parameter` at a time, the public swagger file at `hydapi.nve.no/swagger/v1/swagger.json` is the reference) and `NorwayProvider`/`NorwayCoordinator`. Written from the published API description and never run against the live service (it needs a key); the README says so. The only country with `needs_api_key` |
| `nrw_api.py`, `nrw_coordinator.py` | Wales: `NrwApi` (Natural Resources Wales's StationData call, which returns every station's newest level in one request; the key goes in `Ocp-Apim-Subscription-Key`, a 401 is a bad key and a 403 is the call quota) and `WalesProvider`/`WalesCoordinator`. It runs only as the service's fallback base (`through_service`); the service has the key |
| `waterinfo_api.py`, `waterinfo_coordinator.py` | Flanders: `WaterinfoApi` (Waterinfo's KiWIS download service, which needs no key; a station is a set of 15-minute time series, `choose_series` picks the level and the other sensors, thresholds are series of their own read with `getTimeseriesValueLayer`) and `FlandersProvider`/`FlandersCoordinator` (source `vmm`; the Water Level is the gauge's own level, or the one upstream of a weir with the downstream level as its own sensor); one request per station every 15 minutes |
| `spw_api.py`, `spw_coordinator.py` | Wallonia: `SpwApi` (the SPW's hydrometry KiWIS service, `datasource=0`, no key; the validated 10-minute level, discharge and water temperature series per station and the logger's own battery series (kept out of `reading_keys`), alarm thresholds `Seuil1` to `Seuil3` are fixed levels with a placeholder 1900 time) and `WalloniaProvider`/`WalloniaCoordinator` (source `spw`). Flanders and Wallonia share `KiwisClient`, `KiwisCoordinator` and `KiwisProvider`; the terms allow downloading but not passing the data on |
| `arso_api.py`, `arso_coordinator.py` | Slovenia: `ArsoApi` (ARSO's latest-readings XML for every gauge, parsed with the standard library; levels in cm, times in CET, flood levels and flows per gauge) and `SloveniaProvider`/`SloveniaCoordinator` (source `arso`); one request for every station every 30 minutes through `SharedFetch`; the trend from `trend_from_seen` |
| `arpal_api.py`, `arpal_coordinator.py` | Lombardy (Italy): `ArpalApi` (ARPA Lombardia's Socrata datasets on dati.lombardia.it, no key: the sensor list, and the ten-minute values of the last six hours of every level and discharge sensor in one request; levels in cm, times in CET) and `LombardyProvider`/`LombardyCoordinator` (source `arpal`); a station keeps its sensor ids in `CONF_SERIES`; the trend from the values in the window |
| `ideam_api.py`, `ideam_coordinator.py` | Colombia: `IdeamApi` (IDEAM's raw hourly river levels, a Socrata dataset on datos.gov.co, no key; times without a zone read as UTC-5; the dataset is filled daily, so readings are a day or two old) and `ColombiaProvider`/`ColombiaCoordinator` (source `ideam`); one request per station every 3 hours, stale after 72 hours |
| `providers.py` | `OWN_PROVIDERS` (every country as the integration reads it itself), `SERVICE_COUNTRIES` (those the service reads, with its code of each and what it offers), and `COUNTRY_PROVIDERS`, the two joined. A country says its own update interval, options and extra sensors (`extra_sensors()`) on its coordinator. **A new country goes in the service, not here**: it then needs no line in this repository. Only one the service can't read (its terms, or a user's key) gets files and a line in this registry |
| `coordinator.py` | `StationCoordinator`, what every source shares (kept readings, thresholds, `flood_stage()`, device hooks), and the OPW `WaterlevelCoordinator`: it reads the shared latest-readings feed (`LatestReadings`) and each station's CSVs every 15 minutes |
| `ea_coordinator.py` | `EnvironmentAgencyCoordinator`: the shared English latest-readings feed and a station's recent level; thresholds from its stage scale |
| `sepa_api.py`, `sepa_coordinator.py` | `SepaApi` and `SepaCoordinator`: SEPA's KiWIS time series API, one request per station per update; thresholds from the station's daily record |
| `pegelonline_api.py`, `pegelonline_coordinator.py` | `PegelonlineApi`, `PegelonlineCoordinator` and `GermanyProvider`: Germany's PEGELONLINE REST API, a station's current reading plus 3 hours of levels per update; thresholds from the gauge's navigation marks |
| `imgw_api.py`, `imgw_coordinator.py` | `ImgwApi`, `ImgwCoordinator` and `PolandProvider`: Poland's IMGW-PIB public data, one small request per station per update; thresholds from its warning and alarm levels; the trend from the readings seen since start |
| `eccc_api.py`, `eccc_coordinator.py` | `EcccApi`, `EcccCoordinator` and `CanadaProvider`: ECCC's OGC API (GeoMet) real-time hydrometric collection, one request per station per update; thresholds from the station's daily means |
| `config_flow.py` | Setup, which starts at the map: `user` (where), `stations` (which of those found, of any country), and `country_credentials` when the circle is over a country whose key is missing (`key_areas`). Nobody chooses a country. One options flow for all stations |
| `first_countries.py` | Ireland, England and Scotland as `CountryProvider`s around their unchanged coordinators and clients |
| `migration.py` | Moves the stations of earlier versions into the shared entry: a station that is still its own entry goes under its country's, then each country's entry (but one with the user's key) into the shared one, keeping devices, entities, ids and subentry ids. A country whose options differ keeps them on its stations (`kept_options`) until the options are saved. Runs in `async_setup` and when a flow starts. A station that can't be moved keeps working as a station entry, with the `migration_failed` repair issue |
| `country_map.py`, `static/backdrop.json` | The overview picture above the map in setup, drawn when it is asked for from the outlines the service gives. It has no names. `backdrop.json` is the land, and the countries Home Assistant reads directly; `scripts/draw_country_map.py` makes it, only when one of those joins or leaves [`test_every_country_read_directly_is_in_the_overview_picture`] |
| `service_catalogue.py`, `outlines.py` | `Catalogue`: every country as the service describes it (`/v2/sources`, `/v2/coverage`), kept with `Store` and read again once a day. A country with no provider here gets one made from its description, registered in `COUNTRY_PROVIDERS` under the service's code |
| `entity.py` | `WaterlevelEntity`: unique id, device info, map coordinates |
| `sensor.py` | `SENSOR_DESCRIPTIONS`, keyed by OPW sensor code or summary key |
| `binary_sensor.py`, `number.py` | Flood Alert and the three threshold numbers |
| `flow.py` | `flow_percentile()`: a discharge's percentile from the station's published flow percentiles (pure function) |
| `thresholds.py` | Threshold suggestions from a station's Hydro-Data history (pure functions) |
| `diagnostics.py` | Download diagnostics |
| `card_resource.py` | Serves the dashboard cards (`card/`) under the version and `latest`, and keeps one dashboard resource for them. The last entry removed takes it away. Resources in YAML are left alone |
| `card/` | The dashboard cards: plain JavaScript modules, no build step and no packages. `water-levels-cards.js` registers them. `data/` reads stations, history and formats from `hass`, `scene/` draws (pure functions that return SVG), `languages/` holds the words, `card-element.js` decides when a card draws again. `gauge.js` is the full gauge a tap opens, a `<dialog>` in the card that opened it: Home Assistant's own dialogs can't show over it, so it closes before it opens one. `fill` (`markup.js`) replaces only what changed, so a control keeps the focus |
| `strings.json`, `icons.json` | Every entity's name and icon, by translation key |
| `brand/` | Icon and logos; sources in `docs/brand/` |

## Rules

- Every behaviour change comes with a test. CI fails below 95% coverage, branches included
  (`fail_under` in `pyproject.toml`); don't lower it to get a PR green.
- Add user-visible changes to `CHANGELOG.md` under `## Unreleased`, grouped as **Added**,
  **Changed**, **Fixes** and **Upgrading**.
- Releasing: rename `## Unreleased` to `## vX.Y.Z` with a sentence or two on what the release
  does, run `python scripts/set_version.py X.Y.Z`, then `--check vX.Y.Z`, in a release PR.
  After it merges, the maintainer runs Actions > Release > Run workflow on main.
  `.github/workflows/release.yml` takes the version from `manifest.json`, tags that commit
  `vX.Y.Z` and publishes the GitHub release from the changelog section (an `a`, `b` or `rc`
  version publishes a pre-release). It refuses a run from another branch, a version whose tag
  exists, files that disagree, a missing changelog section and a commit whose checks are not all
  green. Never run it, push a tag or create a release yourself.

## Working agreements

- Docs, strings and workflow follow `.claude/rules/docs-and-style.md` (UK English, generic, the
  unofficial notice, Conventional Commits, stacked PRs with merge commits).
- Python limits and typing are in `.claude/rules/python-style.md`; ruff enforces them.
- Structure, naming, comments and commit size follow `.claude/rules/code-structure.md`: small
  functions, split files that mix roles, comments that say why, one change per commit.
- A source supports every measurement its API publishes in a unit we know, not only level and
  flow: one sensor key per measurement, read from the request the coordinator already makes,
  detected when the station is added and kept in `available_sensors`. Measurements most people
  won't want are disabled by default. A measurement whose unit or meaning the source doesn't
  publish is left out, and `docs/troubleshooting.md`'s Known limitations (and the country's section in `docs/countries.md`) says which. Check the live API for
  what a source really returns before adding a sensor. A sensor that isn't a river reading (a battery, say) stays out of
  a coordinator's `reading_keys`, so it never makes a silent gauge look live.
- A change that lets a country's stations have a sensor they didn't (a new measurement, a
  series now read) raises that provider's `sensors_version` by one, in the same PR. Stations
  already added are then looked up again once at the next setup (`async_refresh_sensors`),
  which only adds sensors and series, so nobody removes and re-adds a station to get one.
  A country whose `async_search` can't find a station again from its stored position
  overrides `async_redetect`. Say in the PR that the bump is there, and test that an
  existing station gets the sensor (see `tests/test_sensor_refresh.py`).
- Search the existing constants before adding a config option, constant or entity. Say so in the
  pull request when you add one.
- Tests drive behaviour. Do not read a source file and assert a string in it, except the
  standards checks in `tests/test_standards.py`.
- Never rebase, amend or force-push a branch with an open PR. Never merge a PR or cut a release
  unless the maintainer asks.
- The dashboard cards are plain modules the browser loads as they are: no packages, no build and no request to any other host. They read only `hass` (states, registries, the recorder's history), never a publisher. They find an entity by its translation key, so a changed key changes `card/data/station.js` too. Everything drawn goes through `markup` (`card/markup.js`), which escapes it: a station's name is text from outside. `trusted` is for our own styles only. A new text goes in every file of `card/languages/`, and mark a machine-drafted one for review. The artwork is original: never copy the phone app's code or drawings here, that repository is private.
- Improve these instructions as you work. When a task costs you time on something the next
  session should already know, add it here or to a rule in the same PR.
- `AGENTS.md` is a symlink to this file.

## Standards

Each tier includes the ones before it. A change that would break one of these rules either
doesn't ship or updates `quality_scale.yaml`, this file and the tests together, with the
reason. Checks in brackets are tests in `tests/test_standards.py` unless named otherwise.

### Bronze

- Unique ids (`f"{DOMAIN}_{coordinator.device_key}_{key}"`) never change once released. OPW's
  `device_key` is the 5-digit station number; every other source prefixes its own (`ea_3400TH`, `sepa_234253`, `de_2730010`, `pl_151140030`), so keys can't
  collide. A new source is its own device type with the same entity names, and never changes
  an existing source's entities. English entity
  names don't change either, because new installs derive entity ids from them.
- Every entity subclasses `WaterlevelEntity`, which sets `has_entity_name`
  [`test_entities_use_the_shared_base`].
- The shared entry has the unique id `shared_stations`, Norway's `country_no`, and each station
  subentry's unique id is `<source>_<station>` (`station_unique_id`), which is its `device_key` for
  every country but Ireland, whose device key stays the bare station number. Platforms and
  diagnostics get stations through `station_coordinators(entry)`, which hides the entry kinds. A station
  stores what it looks up about itself with `StationCoordinator._async_store`, never
  `async_update_entry`. Tests run with Ireland, England and Scotland registered, read by the
  integration itself, and add the others with the `real_countries` fixture. What goes through the
  service is tested with the `service_countries` and `service` fixtures (`tests/fake_service.py`). A new country comes from the service with nothing added
  here. One read directly is a `CountryProvider` in `COUNTRY_PROVIDERS`, and tests use `tests/fake_country.py` for what any country shares. Its `publisher`
  appears in the opening of `docs/countries.md`. There it has a row in the summary
  table and a `## <country_name>` section (Stations, Updates, Thresholds, Limits), and in
  `docs/attribution.md` a table row starting `| **<country_name>**` with its `licence` [`test_every_country_is_in_the_readme`]; its attribution is read from the
  publisher's terms, never guessed.
- Use `entry.runtime_data`, never `hass.data[DOMAIN]`. Only the shared latest-readings feed,
  used by every entry, lives in `hass.data`.
- The service is asked for all the due stations of a home in one round, every 15 minutes, and
  within `SERIES_PER_DAY`. Don't add a request for each station. The rest of this rule is for what
  the integration reads from a publisher itself. Don't poll waterlevel.ie more often than every 15 minutes (their API terms). The Environment
  Agency asks for one shared latest-readings call every 15 minutes, not one per station. SEPA
  allows a daily credit allowance per IP address, so its stations update every 30 minutes
  (the default and the options' minimum) and the setup steps warn about the limit. PEGELONLINE
  and IMGW-PIB state no limit; their gauges report every 15 minutes to an hour, so they update
  every 15 minutes, one small request per station. ECCC publishes no rate limit (checked
  against the live API on 2026-12-13: no rate-limit headers), so its stations update every 15
  minutes, one request each. LHMT (Lithuania) allows 180 requests a minute and asks for under 20,000 a day, and its gauges report hourly, so its stations update every 30 minutes, one request each. SYKE (Finland) states no limit and publishes one value a day, so its stations update every 3 hours. Rijkswaterstaat (Netherlands) states no limit, so its stations update every 15 minutes, one request each. SMHI (Sweden) states no limit but asks for no repeated bulk downloads, so its stations update every 15 minutes, one request each. Existenz (Switzerland) states no limit and serves every station in one request, so the FOEN's stations update every 15 minutes through a shared fetch. VanDa (Denmark) states no limit and gauges report every 10 minutes to an hour, so its stations update every 15 minutes, one request per sensor. HydAPI (Norway) gives each key an unpublished request limit and its values are hourly, so its stations update every 30 minutes, one request each. NRW (Wales) gives each key an unpublished call quota and serves every station in one request, so its stations update every 15 minutes through a shared fetch. Waterinfo (Flanders) states no limit and its gauges report every 15 minutes, so its stations update every 15 minutes, one request each. The SPW (Wallonia) states no limit and its gauges report every 10 minutes, so its stations update every 15 minutes, one request each. ARSO (Slovenia) states no limit and refreshes its one file every 30 minutes, so its stations update every 30 minutes through a shared fetch. ARPA Lombardia (Lombardy) states no limit and its sensors report every 10 minutes, so its stations update every 15 minutes through a shared fetch. IDEAM (Colombia) states no limit and fills its open dataset once a day, so its stations update every 3 hours, one request each.
- The config flow tests the station before it adds it, and a search leaves out the stations
  already added (`async_configured_ids`), so a station can't be added twice. Setup raises `ConfigEntryNotReady` when the
  station can't be read at all.
- Every config flow step, error and abort has a test in `tests/test_config_flow.py`
  [`test_every_config_flow_step_is_tested` checks each step], and every flow field has a
  `data_description` [`test_every_flow_field_has_a_description`].
- `manifest.json` `requirements` stays empty; a dependency must be a pinned public PyPI
  package built in CI [`test_requirements_are_pinned_pypi_packages`].
- There are no actions. Adding one means registering it in `async_setup`, documenting it in
  the README, raising `ServiceValidationError` or `HomeAssistantError` for bad input, and
  moving action-setup, docs-actions and action-exceptions from exempt to done. There are no triggers or conditions either; adding one moves docs-triggers or docs-conditions from exempt to done. Check the rule list at https://contributors.home-assistant.io/core/quality-scale/ now and then, as Home Assistant adds rules (these two were added in late 2026) and `TIERS` in `tests/test_standards.py` must match it.
- A source whose terms require a credit shows it: its coordinator sets `attribution` (IMGW-PIB's
  required sentence is `IMGW_ATTRIBUTION`), every entity carries it, and `docs/attribution.md`
  says so. Say in that page when the integration processes the data.
- `brand/` keeps its icon and logos, original artwork, never waterlevel.ie or OPW logos
  [`test_brand_assets_exist`].
- Each done docs-* rule in `quality_scale.yaml` names the page (the README or a file under `docs/`) and the heading that meets it, and
  that heading exists [`test_docs_rules_name_a_readme_heading`]. Change that section in
  the same PR as the behaviour it describes. The README stays short (what it is, install, quick
  setup, links); entities, countries, configuration tables, automations, troubleshooting and
  attribution live in `docs/`.

### Silver

- Every platform sets `PARALLEL_UPDATES` [`test_platforms_set_parallel_updates` in
  `tests/test_metadata.py`].
- The coordinator keeps each sensor's last good reading through an outage, however long, and
  never hides it: entities stay available and show the last value. A reading older than
  `stale_after` is flagged by its `stale` attribute (with `last_reported`) and by Data Stale,
  Last Reading and Data Age, which stay available. `UpdateFailed` (entities unavailable) is
  only for a station nothing has ever been read from. Per-sensor failures log at debug, so an
  outage logs once and the recovery once. Setup retries only when the station can't be read
  at all; a station with only old readings sets up stale.
- Unloading an entry unloads every platform, and anything an entry starts is stopped on unload.
- Every setup field and option is a row in the Configuration tables of `docs/configuration.md`, by its English
  label [`test_readme_documents_every_setup_field_and_option`].
- `manifest.json` `codeowners` names the owner [`test_integration_has_an_owner`].
- The service needs no account: it gives each Home Assistant a pass, which says nothing about who asks. Send it nothing else (no name, account, position or entity), and keep `docs/service.md` true about what it sees. Anything that adds credentials needs a reauth flow. A country with `needs_api_key` asks for the key in `async_step_country_credentials`, tests it with `async_check_key`, stores it in its entry under `CONF_API_KEY` (never in a subentry), and builds its provider with `make_provider(hass, source, entry.data)`. A refused key (`WaterlevelAuthError`, from a 401 or 403) raises `ConfigEntryAuthFailed` (`auth_failed(provider)`; `SharedFetch` lets a refused key through instead of keeping the old data), which starts `async_step_reauth`. Diagnostics redact the key. The map search skips such a country until its entry exists, and setup asks for the key when the circle touches its `key_areas`.

### Gold

- A new entity needs a translation key, a name in `strings.json` and an icon in `icons.json`
  [`test_every_entity_has_a_name_and_icon` in `tests/test_metadata.py`]. It also gets a device
  class where one fits, an entity category if it is diagnostic or config, and is disabled by
  default if most people won't want it.
- Every exception shown to users is raised with `translation_domain=DOMAIN` and a
  `translation_key` that has a message under `exceptions` in `strings.json`
  [`test_raised_exceptions_are_translated`].
- `translations/en.json` is a byte copy of `strings.json`, and every other translation
  (`ga.json`, `cy.json`, `de.json`, `es.json`, `fr.json`, `it.json`, `nl.json`, `pl.json`, `cs.json`, `sv.json`) has the same keys and placeholders [`tests/test_metadata.py`]. A new string
  goes into every translation in the same PR; mark a machine-drafted one for review by a
  fluent speaker.
- One device per station. Each country also has one device, removed with its last station, and its
  stations' devices sit under it (`async_link_station_devices`, as `via_device` in a device info is
  deprecated) and belong to their subentry. Diagnostics hold
  only public station data; anything else added to them must be redacted.
- Two repair issues exist. `migration.py` raises "migration failed" for a station it could not
  move into the shared entry [`tests/test_migration.py`]. `issues.py` raises "station not reporting" when a station's
  newest reading is 30 days old, and clears it when the station reports again or the entry
  unloads [`tests/test_repairs.py`]. It is not fixable (the user removes the entry), so a
  new repair issue needs its own translation under `issues` in `strings.json`.
- A country that holds an API key (`needs_api_key`) has a reconfigure step to change it, as well as reauth. A new such country needs no extra work, and a new credential or setting that a user may want to change needs its own reconfigure step [`test_reconfigure_changes_a_working_key` in `tests/test_config_flow.py`]. A country with nothing to change aborts with `nothing_to_reconfigure`.
- The exemptions hold while the user adds each station (an entry, or a subentry of a country
  entry) with nothing on the network to discover. Revisit dynamic-devices, stale-devices and
  discovery if that changes.

### Platinum

- Every change passes `mypy` (strict, configured in `pyproject.toml`), which runs in the
  `typing` CI job [`test_mypy_is_strict_and_runs_in_ci`]. Use real types rather than `Any`
  where one exists, and every `# type: ignore` names its error code and says why
  [`test_type_ignores_name_their_error`].
- Use `async_get_clientsession(hass)`; never open an `aiohttp.ClientSession`. Requests go
  through `WaterlevelApi`, which raises `WaterlevelError` (or `StationNotFound` for a 404).
- async-dependency is exempt only while there is no dependency
  [`test_no_dependency_while_async_dependency_is_exempt`]. A dependency must be an asyncio
  library on PyPI that takes Home Assistant's session.

### HACS

- The HACS action, hassfest and the tests run on every pull request and must pass; never
  skip or weaken them [`test_validation_runs_on_every_pull_request`].
- `manifest.json` keeps `domain`, `name`, `documentation`, `issue_tracker`, `codeowners`
  and `version`, and `hacs.json` keeps the same `name` and the minimum Home Assistant,
  and no `country` (the service gains countries with no new version, so a list would be out of date)
  [`test_hacs_manifest_keys`].
- `water_levels` stays the only integration under `custom_components/`
  [`test_one_integration_in_the_repo`].
- The minimum Home Assistant version is in `hacs.json`, and `.github/workflows/tests.yml`
  tests it. Change both together [`test_ci_tests_the_minimum_home_assistant`].
- Keep the version in `manifest.json` and `pyproject.toml` the same
  [`test_manifest_and_project_versions_match`]. Every release is a published GitHub release
  from a `vX.Y.Z` tag, as above.
- The repository stays public with issues enabled, and keeps its description and its `hacs`
  and `home-assistant` topics.
- `hacs.json` uses only keys HACS knows [`test_hacs_json_uses_only_keys_hacs_knows`]. The
  README opens with the unofficial notice naming each source
  [`test_readme_says_the_integration_is_unofficial`]. `brand/` holds the icon and the light and
  dark logos at both sizes [`test_brand_assets_exist`].
- Listing in the HACS default store (a pull request to `hacs/default`, opened by the maintainer
  from their own account) needs the latest stable release to be recent: a pre-release is not
  installed by default, so cut a stable release before submitting. Once listed, change the
  README's HACS install steps to search for "Water Levels" without adding a custom repository.

## Commands

```bash
pip install -r requirements_test.txt
ruff check . && ruff format --check .
mypy
pytest --cov
node --test tests/card/*.test.mjs   # the dashboard cards, Node 22 or later
```

The latest Home Assistant needs Python 3.14. CI also runs the floor in `hacs.json` on
Python 3.13, plus hassfest and the HACS action.
