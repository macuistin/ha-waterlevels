# Water Levels

Rules for AI assistants and contributors working in this repo.

## What this is

A Home Assistant custom integration, distributed through HACS, that reads river gauge data
published by OPW on waterlevel.ie (Ireland), the Environment Agency (England) and SEPA (Scotland).
It is unofficial: never present it as made or endorsed by waterlevel.ie, the OPW, the Environment
Agency or SEPA, and never copy their logos. The display name is "Water Levels";
the domain is `water_levels`.

The repo holds the Platinum tier of the Home Assistant quality scale (and so Bronze, Silver
and Gold) and meets the HACS standard. Keep both: the rules under **Standards** say what each
one asks of every change, and `tests/test_standards.py` checks the ones a machine can.
`custom_components/water_levels/quality_scale.yaml` lists each rule as done, exempt or
todo. Keep it true: update it in the same PR as the change, give every exemption a reason,
and don't claim a rule the code doesn't meet.

## Layout

| Path | Role |
| --- | --- |
| `api.py` | `WaterlevelApi` and pure `parse_*` functions: every request to waterlevel.ie and all parsing |
| `ea_api.py` | `EnvironmentAgencyApi` and its pure `parse_*` functions: every request to the Environment Agency API and its parsing |
| `providers.py` | `PROVIDERS`: one coordinator class per country, keyed by the entry's `source`; a country says its own update interval, station settings (`supports_redetect`), device key prefix (`key_prefix`) and extra sensors (`extra_sensors()`) on its coordinator. Also the country names and the helpers that find a country's entry and every station added. Adding a country touches its own files, this registry and `COUNTRIES` in `search.py` |
| `search.py` | `COUNTRIES`: each country's `bounds`, `search` (stations near a location) and `probe` (read a station before it is added), and the map search every country shares |
| `migration.py` | Moves the one-station entries of version 1 into country entries (version 2), keeping devices, entities and ids |
| `coordinator.py` | `CountryRuntime` (a country entry's coordinators, one per station subentry), `StationCoordinator`, what every source shares (kept readings, thresholds, `flood_stage()`, device hooks), and the OPW `WaterlevelCoordinator`: it reads the shared latest-readings feed (`LatestReadings`) and each station's CSVs every 15 minutes |
| `ea_coordinator.py` | `EnvironmentAgencyCoordinator`: the shared English latest-readings feed and a station's recent level; thresholds from its stage scale |
| `sepa_api.py`, `sepa_coordinator.py` | `SepaApi` and `SepaCoordinator`: SEPA's KiWIS time series API, one request per station per update; thresholds from the station's daily record |
| `config_flow.py` | `StationSteps`, the steps both flows share (a search step per country, `pick`, Ireland's river and station number); the config flow (map first, or choose a country); `StationSubentryFlow` (a country's Add station, a station's settings); the options flow (update interval) |
| `entity.py` | `WaterlevelEntity`: unique id, device info, map coordinates |
| `sensor.py` | `SENSOR_DESCRIPTIONS`, keyed by OPW sensor code or summary key |
| `binary_sensor.py`, `number.py` | Flood Alert and the three threshold numbers |
| `flow.py` | `flow_percentile()`: a discharge's percentile from the station's published flow percentiles (pure function) |
| `thresholds.py` | Threshold suggestions from a station's Hydro-Data history (pure functions) |
| `diagnostics.py` | Download diagnostics |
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
- Search the existing constants before adding a config option, constant or entity. Say so in the
  pull request when you add one.
- Tests drive behaviour. Do not read a source file and assert a string in it, except the
  standards checks in `tests/test_standards.py`.
- Never rebase, amend or force-push a branch with an open PR. Never merge a PR or cut a release
  unless the maintainer asks.
- Improve these instructions as you work. When a task costs you time on something the next
  session should already know, add it here or to a rule in the same PR.
- `AGENTS.md` is a symlink to this file.

## Standards

Each tier includes the ones before it. A change that would break one of these rules either
doesn't ship or updates `quality_scale.yaml`, this file and the tests together, with the
reason. Checks in brackets are tests in `tests/test_standards.py` unless named otherwise.

### Bronze

- Unique ids (`f"{DOMAIN}_{coordinator.device_key}_{key}"`) never change once released. OPW's
  `device_key` is the 5-digit station number; every other source prefixes its own (`ea_3400TH`, `sepa_234253`), so keys can't
  collide. A new source is its own device type with the same entity names, and never changes
  an existing source's entities. English entity
  names don't change either, because new installs derive entity ids from them.
- Every entity subclasses `WaterlevelEntity`, which sets `has_entity_name`
  [`test_entities_use_the_shared_base`].
- A config entry is a country (`unique_id` `country_<source>`, version 2) and each station is a
  `station` subentry whose unique id is the station's `device_key`. A station's data and its own
  settings live in the subentry; only the update interval is an entry option. Entities and
  devices are added with their `config_subentry_id`.
- Use `entry.runtime_data` (`CountryRuntime`), never `hass.data[DOMAIN]`. Only the shared
  latest-readings feeds live in `hass.data`.
- `migration.py` moves version 1 entries (one station each) into country entries. It must keep
  working for every stored shape since 1.0.0 [`tests/test_migration.py`]; a new field stored
  in a subentry needs no migration, a changed one does.
- Don't poll waterlevel.ie more often than every 15 minutes (their API terms). The Environment
  Agency asks for one shared latest-readings call every 15 minutes, not one per station. SEPA
  allows a daily credit allowance per IP address, so its stations update every 30 minutes
  (the default and the options' minimum) and the setup steps warn about the limit.
- Both flows read the station (`probe`) before adding it, and check its `device_key` against
  every station of every country, so a station can't be added twice. Subentry unique ids are
  only unique within one entry, so that check is ours (`configured_stations`). Setup raises
  `ConfigEntryNotReady` when none of a country's stations can be read; one unreadable station
  leaves the others running.
- Every step, error and abort of the config flow and the Add station flow has a test in
  `tests/test_config_flow.py` [`test_every_config_flow_step_is_tested` checks each step], and
  every flow field has a `data_description` [`test_every_flow_field_has_a_description`]. The
  steps both flows share have their strings under `config` and `config_subentries.station`:
  change both, in every translation.
- `manifest.json` `requirements` stays empty; a dependency must be a pinned public PyPI
  package built in CI [`test_requirements_are_pinned_pypi_packages`].
- There are no actions. Adding one means registering it in `async_setup`, documenting it in
  the README, raising `ServiceValidationError` or `HomeAssistantError` for bad input, and
  moving action-setup, docs-actions and action-exceptions from exempt to done.
- `brand/` keeps its icon and logos, original artwork, never waterlevel.ie or OPW logos
  [`test_brand_assets_exist`].
- Each done docs-* rule in `quality_scale.yaml` names the README heading that meets it, and
  that heading exists [`test_docs_rules_name_a_readme_heading`]. Change the README section in
  the same PR as the behaviour it describes.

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
- Every setup field, option and station setting is a row in the README's Configuration tables,
  by its English label [`test_readme_documents_every_setup_field_and_option`].
- `manifest.json` `codeowners` names the owner [`test_integration_has_an_owner`].
- No source needs an account yet. Credentials belong in the country entry's `data`, need a
  reauth flow, and must be redacted from diagnostics (`docs/design/setup-flow.md`).

### Gold

- A new entity needs a translation key, a name in `strings.json` and an icon in `icons.json`
  [`test_every_entity_has_a_name_and_icon` in `tests/test_metadata.py`]. It also gets a device
  class where one fits, an entity category if it is diagnostic or config, and is disabled by
  default if most people won't want it.
- Every exception shown to users is raised with `translation_domain=DOMAIN` and a
  `translation_key` that has a message under `exceptions` in `strings.json`
  [`test_raised_exceptions_are_translated`].
- `translations/en.json` is a byte copy of `strings.json`, and every other translation
  (`ga.json`) has the same keys and placeholders [`tests/test_metadata.py`]. A new string
  goes into every translation in the same PR; mark a machine-drafted one for review by a
  fluent speaker.
- One device per station. Diagnostics hold only public station data; anything else added
  to them must be redacted.
- Two repair issues exist. `issues.py` raises "station not reporting" when a station's
  newest reading is 30 days old, and clears it when the station reports again or the entry
  unloads [`tests/test_repairs.py`]. `migration.py` raises "migration failed" for a version 1
  entry it could not move. Neither is fixable (the user removes the station), so a new repair
  issue needs its own translation under `issues` in `strings.json`.
- The exemptions hold while stations are only added and removed by the user, with nothing on
  the network to discover. Revisit dynamic-devices, stale-devices and discovery if that changes.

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
  and `version`, and `hacs.json` keeps the same `name`, `country` (`IE` and `GB`, as the sources cover Ireland, England and Scotland; add a country when a source for it ships) and the minimum Home Assistant
  [`test_hacs_manifest_keys`].
- `water_levels` stays the only integration under `custom_components/`
  [`test_one_integration_in_the_repo`].
- The minimum Home Assistant version is in `hacs.json` (2025.4.0, the first with the subentry
  flow API used here), and `.github/workflows/tests.yml` tests it with the
  `pytest-homeassistant-custom-component` release that pins it. Change both together [`test_ci_tests_the_minimum_home_assistant`].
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
```

The latest Home Assistant needs Python 3.14. CI also runs the floor in `hacs.json` on
Python 3.13, plus hassfest and the HACS action. To run the floor locally, install
`requirements_test.txt` with the plugin pin from `tests.yml` in a second virtualenv. A config
flow does not run `async_setup`, so a flow test that starts from a version 1 entry gets it
migrated by the flow's first step, not by setup.
