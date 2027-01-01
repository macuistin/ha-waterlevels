# Water Levels

Rules for AI assistants and contributors working in this repo.

## What this is

A Home Assistant custom integration, distributed through HACS, that shows river gauge data of
more than 30 countries, and satellite levels of large rivers in about 100 more. It reads them through the Water Levels service, and only Poland, Flanders
and Wallonia from their publishers (`READ_DIRECTLY`). The data is published by, among others, OPW on waterlevel.ie (Ireland), the Environment Agency (England), SEPA (Scotland),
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
| `api.py` | What every client shares: `Reading`, `parse_time`, and the errors `WaterlevelError` and `StationNotFound` |
| `country.py` | `CountryProvider` (the shared client of one country and its station coordinators), `CountryRuntime` (one provider for each country of an entry), `COUNTRY_PROVIDERS`, `station_coordinators(entry)`, `device_key(station)`, `async_remove_station` (the device, then the station) and `async_remove_country_devices`, which takes away the device each country had before version 2 |
| `stations.py` | `Station` and where the stations are kept: in the data of the one shared entry (`CONF_HELD_STATIONS`, by station id), each with its `source`. Not subentries: Home Assistant lists a subentry and its device as two rows. Read them with `stations_of(entry)`, and change them only with `async_add_stations`, `async_store_in_station` and `async_forget_station` |
| `service_api.py` | `ServiceClient`: every request to the Water Levels service, at its addresses for Home Assistant (`/v2/home-assistant`), never those of the phone app. It gets and renews this Home Assistant's pass (kept with `Store`), and reads lists, levels and days, and the newest readings of any number of stations in one request |
| `service_readings.py` | `SharedReadings`: one request for every series due, whatever the country, and again only for what the service had no time for. What came is kept on the client (`copies`), so a reload, which adding or removing a station causes, asks only for what is due. Stations past the number a home may have are asked for every 12 hours |
| `station_limit.py` | How many stations the service reads for one home, those a home had before the limit (`CONF_KEPT_STATIONS`, noted once), and the notice for a home with more. The service keeps the limit; this only avoids asking in vain |
| `service_sensors.py` | The service's name of each measurement by our sensor key, and what is worked out from a day of levels. A measurement the service gains goes in here, with its country's `sensors_version` raised |
| `service_station.py`, `service_country.py` | `ServiceStation` and `ServiceCountryProvider`, joined to a country's own coordinator and provider by `through_service`, so a station of an earlier version keeps its ids, device and thresholds. A station the service doesn't list isn't read: `issues.py` tells the user, and it is looked for again at each start. When the service can't be asked, setup tries again by itself |
| `look_up.py` | Looking up stations already added: `async_look_up` at setup, a few at a time and no longer than a minute, and `WaitingStations`, which tries the rest again in the background. A station or a country that can't be looked up never holds up the others, and the entry loads again only once one was found |
| `kept_readings.py` | The last reading of every sensor, kept with `Store`, so a restart during an outage shows them. A coordinator's `_readings` is its part of it |
| `add_station.py` | What every way of adding a station shares: its data, the service's limit, the entry it goes in, and `StationRefused`. A station of a country the service reads is saved from its list, unread (`unread_station_data`) |
| `read_new.py` | Reads the stations saved unread, in the background once the entry is set up, and tries again until each is read. Each has a device meanwhile, so it can be removed |
| `account_steps.py`, `account_stations.py` | **Configure**'s linking of an app account by the code it shows, unlinking, and adding the stations the account follows. The service swaps the code for an account key (`CONF_ACCOUNT_KEY`), sent with the pass in `x-water-levels-account-key`. It and what a linked home may have are kept in the entry (`CONF_ACCOUNT_STATIONS`, `station_limit.py`), so a start without the service still knows them |
| `find_station.py`, `find_station_steps.py`, `name_search.py`, `search.py` | Finding stations, the same in first setup and in the entry's **Configure**. `StationFinder` (`find_station.py`) has the three ways: nearest to home (`NEARBY_REACHES`), by a river's or place's name in chosen countries (`name_search.py`, accents and capitals ignored), and the map search every country shares (`search.py`: `async_search_map`, `found_nearby`, the location form, labels). It gives each step as a `Form`, and `FindStationSteps` (`find_station_steps.py`) shows them; each kind of flow only finishes its own way. A country supplies only `CountryProvider.async_stations` and `async_station_data`. An empty map search names the nearest station (`search_country_or_nearest`, `nearest_reach`) |
| `away_from_water.py` | Which stations measure no river, lake or sea (rain gauges, boreholes, weather stations), from what they measure. A search lists them after the rivers |
| `countries/flanders_api.py`, `flanders.py` | Flanders: `WaterinfoApi` (Waterinfo's KiWIS download service, which needs no key; a station is a set of 15-minute time series, `choose_series` picks the level and the other sensors, thresholds are series of their own read with `getTimeseriesValueLayer`) and `FlandersProvider`/`FlandersCoordinator` (source `vmm`; the Water Level is the gauge's own level, or the one upstream of a weir with the downstream level as its own sensor); one request per station every 15 minutes |
| `countries/kiwis_api.py`, `kiwis.py` | What Flanders and Wallonia share, as both publish through a KiWIS service: `KiwisClient`, `KiwisCoordinator` and `KiwisProvider` |
| `countries/wallonia_api.py`, `wallonia.py` | Wallonia: `SpwApi` (the SPW's hydrometry KiWIS service, `datasource=0`, no key; the validated 10-minute level, discharge and water temperature series per station and the logger's own battery series (kept out of `reading_keys`), alarm thresholds `Seuil1` to `Seuil3` are fixed levels with a placeholder 1900 time) and `WalloniaProvider`/`WalloniaCoordinator` (source `spw`). The terms allow downloading but not passing the data on |
| `read_beside.py`, `countries/existenz.py` | What the integration reads itself of a country the service reads, because the service may not pass it on: Switzerland's water quality and a few stations, from Existenz in one request. `CountryProvider.beside_class` names it. Its sensors are those of `available_sensors` that `CONF_MEASUREMENTS` doesn't have |
| `seen_levels.py` | The levels seen since start, which a trend is worked out from where only the newest is published |
| `countries/` (one file for each country the service reads) | Only how the country's stations appear: device key, publisher's page, attribution, pace, and which levels become thresholds. `through_service` joins each to the service. There is no client of a publisher here, but for `existenz.py` |
| `providers.py` | `READ_DIRECTLY` (Flanders and Wallonia, whose publishers' terms don't clearly let a service pass the data on, and Poland until the service has every gauge that reports), `READ_HERE_ALL_THE_SAME` (the service's code of one it has too, or its gauges are found twice), `THROUGH_SERVICE` (the countries the service reads that had a source here before it, with its code of each and what it offers), and `NAMED_PROVIDERS`, the two joined. A country says its own update interval, options and extra sensors (`extra_sensors()`) on its coordinator. **A new country goes in the service, not here**: it then needs no line in this repository. Never add a client for a country the service has. Only one the service may not read gets files and a line in `READ_DIRECTLY` |
| `coordinator.py` | `StationCoordinator`, what every station shares: kept readings, thresholds, `flood_stage()`, the trend (`trend_rate`, `trend_word`) and device hooks |
| `publisher_client.py` | `get_json`: one request to a publisher, for the countries read directly |
| `countries/poland_api.py`, `poland.py` | `ImgwApi`, `ImgwCoordinator` and `PolandProvider`: Poland's IMGW-PIB public data, one small request per station per update; thresholds from its warning and alarm levels; the trend from the readings seen since start |
| `config_flow.py` | First setup, which opens with the ways to find a station (`user` is a menu: `nearby`, `name`, `map`, then `stations`). Nobody has to choose a country. `single_config_entry` in the manifest means there is one entry and no second setup: more stations come through the entry's **Configure** |
| `options_flow.py` | The entry's **Configure**: a menu of the three ways to find a station to add (several at once) and `settings`, the one set of options for all stations |
| `migration.py` | Moves the stations of earlier versions into the shared entry: a station that is still its own entry goes under its country's, then each country's entry into the shared one, dropping an API key it held, keeping devices, entities and ids. Last, the `station` subentries of the first beta of version 2 become held stations under the same ids (`_async_flatten`), their devices and entities freed from the subentry first, as removing a subentry deletes what still belongs to it. A country whose options differ keeps them on its stations (`kept_options`) until the options are saved. Runs in `async_setup`. A station that can't be moved stays an entry of its own, which isn't read, with the `migration_failed` repair issue |
| `country_map.py`, `static/backdrop.json` | The overview picture above the map in setup, drawn when it is asked for from the outlines the service gives. It has no names. `backdrop.json` is the land, and the countries the service gives no outline of (`WITHOUT_AN_OUTLINE`); `scripts/draw_country_map.py` makes it, only when one of those joins or leaves [`test_every_country_without_an_outline_is_in_the_overview_picture`] |
| `scripts/list_countries.py` | Writes **All countries** in `docs/countries.md` from what the service reads (`/v2/sources`, `/v2/coverage`) and `READ_DIRECTLY`. Never edit that list by hand. `.github/workflows/countries.yml` checks it every week and fails when it is out of date: run the script and open a PR |
| `service_catalogue.py`, `outlines.py` | `Catalogue`: every country as the service describes it (`/v2/sources`, `/v2/coverage`), kept with `Store` and read again once a day. A country with no provider here gets one made from its description, registered in `COUNTRY_PROVIDERS` under the service's code |
| `past_month.py` | The last 30 days of a station just added, written once to Home Assistant's hourly statistics (`CONF_WANTS_PAST_MONTH` until it is done). A coordinator gives them in `async_past_month`. Older releases of Home Assistant take another form of the metadata, so `_metadata` looks at what this one has. The cards put these hours before a new station's first state (`card/data/history.js`) |
| `past_floods.py`, `past_flood_sensors.py` | How high a river came before and what the water reached at a level, as the service gives it (`floods` in its `offers`), looked up in the background once a week at most (`CONF_PAST_FLOODS`), and its two sensors. They say what happened and never what will |
| `entity.py` | `WaterlevelEntity`: unique id, device info, map coordinates |
| `measurements.py` | `SENSOR_DESCRIPTIONS`: a sensor for each measurement a station may send, keyed by OPW sensor code, summary key or measurement |
| `sensor.py` | The sensor entities, and those worked out from the readings |
| `official_warnings.py`, `issuers.py`, `official_warning_entity.py` | The official warnings of each station (`OfficialWarnings`, one request for all of them every 15 minutes, `POST /v2/home-assistant/warnings`), who issues them (from the service's description, in `Catalogue.issuer`) and what their two entities share. The service picks them: no rule of any issuer goes here. Never change or shorten an issuer's words. One in another language comes with the service's machine translation, which is shown in its place and always marked (`translated`, "(Translated)" on the cards): the service decides into what, and nothing is translated here. Never mix them with the Flood Alert, and never show "not known" as "none": an odd answer makes the station not known. What was checked outlives a reload (`DATA_CHECKED`), so adding a station sets off no automation. The entities come once an issuer is known, which needs no new version |
| `overflows.py`, `overflow_entity.py` | The sewer overflows beside each station (`SewerOverflows`, one request for all stations of countries that offer `overflows`, `POST /v2/home-assistant/overflows`) and the Sewer Overflow binary sensor. A monitor that tells nothing or a company not asked is never read as not running, and nothing says the water is clean |
| `trigger.py`, `station_triggers.py`, `triggers.yaml` | The triggers in the automation editor. Each only watches an entity we already have, by its translation key. They need Home Assistant 2026.10, so `trigger.py` offers none on an older one: import nothing of `station_triggers.py` elsewhere |
| `binary_sensor.py`, `number.py` | Flood Alert and the three threshold numbers |
| `flow.py` | `flow_percentile()`: a discharge's percentile from the station's published flow percentiles (pure function) |
| `thresholds.py` | Threshold suggestions from a station's Hydro-Data history (pure functions) |
| `diagnostics.py` | Download diagnostics |
| `card_api.py` | What the cards ask over the websocket to find, add and remove stations, for admins only. The searches and checks are those of setup and **Configure** |
| `card_resource.py` | Serves the dashboard cards (`card/`) under the version and `latest`, and keeps one dashboard resource for them. The last entry removed takes it away. Resources in YAML are left alone |
| `card/` | The dashboard cards: plain JavaScript modules, no build step and no packages. `water-levels-cards.js` registers them and the badge (`badge.js`). `data/` reads stations, history and formats from `hass`, `scene/` draws (pure functions that return SVG), `tile/` has the river card's layouts (`layouts.js` picks one by the card's measured size, `tile.js` is what each is drawn from, `sizes.js` lists those offered in the settings, which `river-editor.js` keeps in `grid_options`, where the Layout tab does), `languages/` holds the words, `card-element.js` decides when a card draws again. An open page keeps the elements it began with, so `newer-cards.js` loads the page again once a newer version is listed; a card fix reaches a phone only that way. `gauge.js` is the full gauge a tap opens, a `<dialog>` in the card that opened it: Home Assistant's own dialogs can't show over it, so it steps aside for one and comes back after it (`more-info.js`). `add/` is the screen that adds stations, with its map. Its list of every station takes the gauge's place in the same dialog, and shares its lines with the list card (`station-lines.js`). Each thing opened adds a step to the history (`back-button.js`), so the back button closes the last one. Phones make all text larger than the stylesheet says (Android's font size), so words over a picture are measured (`words-room.js`), and what is full screen keeps clear of `--safe-area-inset-*`. `fill` (`markup.js`) replaces only what changed, so a control keeps the focus |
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
- **We support all the station data a publisher makes available, at every station.** Never drop a measurement, a station, a detail or a feature, in a move or a refactor either, without asking the maintainer first, and compare before and after. What can't be had is said in the docs with its reason. Each measurement of the service has a sensor [`test_every_measurement_of_the_service_has_a_sensor`] that the docs name [`test_every_measurement_is_in_the_sensor_table`].
- A source supports every measurement its API publishes in a unit we know, not only level and
  flow: one sensor key per measurement, read from the request the coordinator already makes,
  detected when the station is added and kept in `available_sensors`. Measurements most people
  won't want are disabled by default. A measurement whose unit or meaning the source doesn't
  publish is left out, and `docs/troubleshooting.md`'s Known limitations (and the country's section in `docs/countries.md`) says which. Check the live API for
  what a source really returns before adding a sensor. A sensor that isn't a river reading (a battery, say) stays out of
  a coordinator's `reading_keys`, so it never makes a silent gauge look live.
- A change that lets a country's stations have a sensor they didn't (a new measurement, a
  series now read) raises that provider's `sensors_version` by one, in the same PR. Stations
  already added are then looked up again once at the next setup (`async_look_up`),
  which only adds sensors and series, so nobody removes and re-adds a station to get one.
  A country whose `async_stations` can't find a station again by its number
  overrides `async_redetect`. Say in the PR that the bump is there, and test that an
  existing station gets the sensor (see `tests/test_sensor_refresh.py`).
- Search the existing constants before adding a config option, constant or entity. Say so in the
  pull request when you add one.
- Tests drive behaviour. Do not read a source file and assert a string in it, except the
  standards checks in `tests/test_standards.py`.
- Never rebase, amend or force-push a branch with an open PR. Never merge a PR or cut a release
  unless the maintainer asks.
- The dashboard cards are plain modules the browser loads as they are: no packages but Leaflet, copied unchanged into `card/vendor/`, no build and no request to any other host. They read only `hass` (states, registries, the recorder's history, our `card_api.py` and Home Assistant's map tiles), never a publisher. They find an entity by its translation key, so a changed key changes `card/data/station.js` too. Everything drawn goes through `markup` (`card/markup.js`), which escapes it: a station's name is text from outside. `trusted` is for our own styles only. A new text goes in every file of `card/languages/`, and mark a machine-drafted one for review. The artwork is original: never copy the phone app's code or drawings here, that repository is private. The one exception is the drawing of each country's river in `card/drawings/`, which the owner chose to publish here (1 January 2027). They are made by the app's website tool: never edit them here, copy them again, without their `fish`. `card/data/drawings.js` picks one by a station's `source` and `country_code` attributes and its position, and `card/scene/drawing.js` draws it.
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
- The shared entry has the unique id `shared_stations`, and each station's
  unique id is `<source>_<station>` (`station_unique_id`), which is its `device_key` for
  every country but Ireland, whose device key stays the bare station number. Platforms and
  diagnostics get stations through `station_coordinators(entry)`, which hides the entry kinds. A station
  stores what it looks up about itself with `StationCoordinator._async_store`, never
  `async_update_entry`. Tests run with Ireland, England and Scotland registered, and add the
  others with the `every_country` fixture. The service is down in every test but those that use the
  `service` fixture (`tests/fake_service.py`). `tests/service_stations.py` sets stations up on it. A new country comes from the service with nothing added
  here. One read directly is a `CountryProvider` in `COUNTRY_PROVIDERS`, and tests use `tests/fake_country.py` for what any country shares. Its `publisher`
  appears in the opening of `docs/countries.md`. There it has a row in the summary
  table and a `## <country_name>` section (Stations, Updates, Thresholds, Limits), and in
  `docs/attribution.md` a table row starting `| **<country_name>**` with its `licence` [`test_every_country_is_in_the_readme`]; its attribution is read from the
  publisher's terms, never guessed.
- Use `entry.runtime_data`, never `hass.data[DOMAIN]`. Only what setup needs before
  there is an entry (the service's client and catalogue) lives in `hass.data`.
- The service is asked for all the due stations of a home in one request, every 15 minutes. Don't add a request for each station. The rest of this rule is for what
  the integration reads from a publisher itself: Poland, Flanders and Wallonia, which state no
  limit. Their gauges report every 10 minutes to an hour, so their stations update every 15
  minutes, one small request each. A country's own pace (its `default_scan_interval`) still holds for what
  is asked of the service: SEPA, ČHMÚ, LHMT, NVE and ARSO every 30 minutes, SYKE and IDEAM every
  3 hours.
- The config flow reaches the source before it adds a station: the service's list, and its limit, for a station the service reads (which is read once set up, `read_new.py`), and a reading for any other. A search leaves out the stations
  already added (`async_configured_ids`), so a station can't be added twice. Setup raises `ConfigEntryNotReady` when the
  station can't be read at all.
- Every config flow step, error and abort has a test in `tests/test_config_flow.py`
  [`test_every_config_flow_step_is_tested` checks each step], and every flow field has a
  `data_description` [`test_every_flow_field_has_a_description`].
- `manifest.json` `requirements` stays empty; a dependency must be a pinned public PyPI
  package built in CI [`test_requirements_are_pinned_pypi_packages`].
- There are no actions. Adding one means registering it in `async_setup`, documenting it in
  the README, raising `ServiceValidationError` or `HomeAssistantError` for bad input, and
  moving action-setup, docs-actions and action-exceptions from exempt to done. The triggers (`station_triggers.py`) are each a row in `docs/automations.md`, with a name, a description and an icon [`tests/test_triggers.py`]. There are no conditions; adding one moves docs-conditions from exempt to done. Check the rule list at https://contributors.home-assistant.io/core/quality-scale/ now and then, as Home Assistant adds rules (these two were added in late 2026) and `TIERS` in `tests/test_standards.py` must match it.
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
- The service needs no account: it gives each Home Assistant a pass, which says nothing about who asks. Send it nothing else (no name, account, position or entity), and keep `docs/service.md` true about what it sees. The one exception is the code a user types to link their account, which the service swaps for a key that opens only the number of stations and which are followed. No sign-in or password of the account is ever asked for or kept. No country asks the user for a key: a publisher that wants one is read by the service with its own. The account key is optional and never typed: one the service no longer takes is dropped, and the home reads on unlinked. So reauthentication-flow and reconfiguration-flow are exempt, and anything the integration can't work without needs both. Diagnostics redact `CONF_ACCOUNT_KEY`, and `CONF_API_KEY`, which an entry of an earlier version may hold until it is moved.

### Gold

- A new entity needs a translation key, a name in `strings.json` and an icon in `icons.json`
  [`test_every_entity_has_a_name_and_icon` in `tests/test_metadata.py`]. It also gets a device
  class where one fits, an entity category if it is diagnostic or config, and is disabled by
  default if most people won't want it.
- Every exception shown to users is raised with `translation_domain=DOMAIN` and a
  `translation_key` that has a message under `exceptions` in `strings.json`
  [`test_raised_exceptions_are_translated`].
- `translations/en.json` is a byte copy of `strings.json`, and every other translation
  in `translations/` has the same keys and placeholders [`tests/test_metadata.py`]. There is one for
  each language of a country covered. `es-419.json` is a byte copy of `es.json`: Home Assistant
  gives Latin America its own code, and shows English without it. A new string
  goes into every translation in the same PR; mark a machine-drafted one for review by a
  fluent speaker. The word for our own alert and stages is never the one for an official warning.
- One device per station, which belongs to the entry and names its publisher as manufacturer. Removing the device removes the station (`async_remove_config_entry_device`). No country has a
  device: the ones earlier versions made are removed at setup. Diagnostics hold
  only public station data; anything else added to them must be redacted.
- Six repair issues exist. `migration.py` raises "migration failed" for a station it could not
  move into the shared entry [`tests/test_migration.py`]. `issues.py` raises "station not reporting" when a station's
  newest reading is 30 days old, and clears it when the station reports again or the entry
  unloads [`tests/test_repairs.py`]. It also raises "station inactive" for a gauge that was silent when added, until it sends a reading [`tests/test_service_station.py`]. It also raises "station not in service" for a station the service
  doesn't list, looked for again at each start [`tests/test_service_station.py`]. The last two are fixable: their repair asks once, then removes the station (`repairs.py`). The others say how to remove it. `station_limit.py` raises "too many stations" for a home with more than the service keeps up to date [`tests/test_station_limit.py`]. `issues.py` also raises "service full" while the service refuses the home for want of room [`tests/test_look_up.py`]. A
  new repair issue needs its own translation under `issues` in `strings.json`.
- There is nothing to reconfigure: an entry holds no address or credential to change. An account is linked and unlinked in **Configure**. A setting a user may want to change, outside the options, needs a reconfigure step.
- The exemptions hold while the user adds each station with nothing on the network to
  discover. Revisit dynamic-devices and discovery if that changes.

### Platinum

- Every change passes `mypy` (strict, configured in `pyproject.toml`), which runs in the
  `typing` CI job [`test_mypy_is_strict_and_runs_in_ci`]. Use real types rather than `Any`
  where one exists, and every `# type: ignore` names its error code and says why
  [`test_type_ignores_name_their_error`].
- Use `async_get_clientsession(hass)`; never open an `aiohttp.ClientSession`. Requests go
  through `ServiceClient`, or the client of a country read directly, which raise `WaterlevelError` (or `StationNotFound` for a 404).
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
