# Design: countries, credentials and the shared station search

Status: revision 2 (after an architecture and UX review), partly built. See "What is built".
Ireland, England and Scotland keep working throughout.

**Since version 2 one entry holds the stations of every country** (`shared_stations`), and most
countries are read through the [Water Levels service](../service.md), so only Norway needs a key.
What this page says about one entry per country is how it was, and how Norway still is.

**The country picker is gone too.** Setup opens on the map, and the countries come from the service
(`service_catalogue.py`), so nobody chooses, adds or manages one. "Choose a country", the country
menu and Ireland's station number step below are how it was.

This page is for maintainers. Water Levels is unofficial and is not made or endorsed by the OPW
(waterlevel.ie), the Environment Agency, SEPA or any other publisher named below.

## What the review changed

Revision 1 kept two kinds of entry for good and added a country device, an intro step and a
country menu. The review found these weaker than they need to be:

| # | Finding | Change |
| --- | --- | --- |
| 1 | Two entry kinds for good means two user experiences: an Irish station is a card of its own, a French one sits inside a France card. It also keeps two code paths in every platform | One model for every country. Existing station entries are moved into country entries by a tested migration that keeps every device, entity id, unique id and history. Section "Migration" |
| 2 | The first question was "Which country?". Most users want "gauges near me" and do not know the publisher | The map is the first step. Countries are worked out from the search circle. Choosing a country is the second option, for browsing by river, entering a station number or setting up credentials |
| 3 | A credentialed country the user has not set up was silently missing from "Search all countries" | The results step names each country that covers the area but was not searched, and why ("Wales needs a free key") |
| 4 | The intro step had no fields: one more click on every country | Notices and "how to get access" live in the description of the step that already exists (credentials, or the search for keyless countries), as Scotland does today |
| 5 | The country device with a Connection sensor duplicated what Home Assistant already shows (reauth banner, entry error state) and added a device nobody asked for | No country device by default. A provider with a published budget may add one diagnostic sensor, on a service device, and only then |
| 6 | One unreadable station could have stopped a whole country setting up | Setup fails only when the country cannot be reached or signed in to at all. One bad station leaves the others running |
| 7 | `config_flow.py` repeats the same search and pick steps per country (three copies now, more in the open PRs) | Two shared steps, `search` and `pick`, driven by the provider. A country adds a step only for what is its own |
| 8 | Stale hours and Flood Alert's stage were about to become country settings, which loses per-station choices on migration | They stay per station, on the subentry. Only the update interval is per country |
| 9 | Revision 1 left the subentry API unchecked | Checked against the Home Assistant 2025.3.0 source. Section "Verified" |

## Model

```
Water Levels (integration)
└── Country entry, one per country           title "Ireland", "Wales", ...
    │   data: source, credentials (if any)   options: update interval
    │   runtime_data: one client, one coordinator per station
    └── Subentry "station", one per station  title: station name
        │   data: what a station entry stores today, plus stale hours and alert stage
        └── Device: station                  identifiers (DOMAIN, device_key), as now
```

The integration page then reads as a list of countries, each with its stations under it and an
"Add station" button. That replaces today's list of stations, each shown as a hub.

| Thing | Unique id | Notes |
| --- | --- | --- |
| Country entry | `country_<source>` (`country_opw`, `country_nrw`) | One per country, so one credential set per country |
| Station subentry | the station's `device_key` (`14029`, `ea_3400TH`, `nrw_1234`) | A station is unique across the whole integration |
| Entity | `f"{DOMAIN}_{device_key}_{key}"` | Unchanged. No released unique id changes |

Settings:

| Setting | Lives on | Edited through |
| --- | --- | --- |
| Credentials | Country entry `data` | Reconfigure, or reauth when they fail |
| Update interval | Country entry `options` | Configure. Clamped to the source's minimum |
| Stale hours, Flood Alert stage, look for sensors again | Station subentry `data` | The station's Reconfigure |
| Watch, Alert and Serious levels | Number entities | As now |

No country device. A station device belongs to its subentry, so removing the station removes its
device and entities. Removing the last station leaves the country entry, which keeps the credentials.

### One client per country

The country entry's `runtime_data` holds one client and a coordinator per station. The client owns
everything that belongs to the account or the publisher, so a station cannot overrun it:

| Limit | Handled by the client |
| --- | --- |
| One bulk call for all stations (Ireland, England, Hub'Eau) | One latest-readings fetch shared by the coordinators. This replaces the feed kept in `hass.data` |
| Minimum gap between downloads (Switzerland, 10 minutes) | Serves the cached response to a coordinator that asks early |
| Daily allowance (SEPA, Flanders) | Counts use, stretches the interval as stations are added, and the pick step states the cost |
| Token lifetime (Flanders, 24 h, one request a day) | Stores the token in the entry, reuses it across restarts |
| Rate limit headers (Norway) | Backs off on 429, logs once |

`StationCoordinator` keeps its role (kept readings, thresholds, flood stage, stale tracking). It
takes its station from a subentry instead of an entry. A helper, `station_coordinators(entry)`, is
all the platforms need.

Failure rules:

- The country cannot be reached or signed in to: `ConfigEntryNotReady` or `ConfigEntryAuthFailed`
  for the entry.
- One station cannot be read: that station follows today's rules (kept readings, stale, or
  unavailable if never read) and retries. The other stations are unaffected.
- A 401 or 403 after setup starts one reauth for the country. Stations keep their last readings and
  show stale. A failed token request is not retried until the next scheduled update.

## Buttons

| Where | Label | Opens |
| --- | --- | --- |
| Integration page, top | Built by Home Assistant from `integration_type`. See Open questions | The start step |
| Country entry | "Add station" (`config_subentries.station.initiate_flow.user`) | Search inside that country, using its stored credentials |
| Station | "Reconfigure station" (`initiate_flow.reconfigure`) | Stale hours, alert stage, look for sensors again |
| Country entry | Configure | Update interval |
| Country entry | Reconfigure | Credentials. Only for countries that have them |
| Banner when sign-in fails | Reauthenticate | The same credentials step |

"Add station" rather than "Add river location": some Irish stations are coastal, harbour or
pier gauges, and the word matches the device and every existing string. The subentry's type label
(`entry_type`) is "Station".

## Flows

### Start step (the top button)

A menu of two:

```
Add a station
  ▸ Find stations near a location      (default, first)
  ▸ Choose a country                   (browse by river, station number, or set up access)
```

### Find stations near a location

1. **`search`.** The map and radius, starting at the home location, as now.
2. The flow works out which countries the circle touches, from a bounding box each provider
   declares. Only those are asked. Today all three are asked every time; with 15 countries that
   would be 15 requests for one search.
3. **`pick`.** Stations closest first, with river, reference, distance, and country when more than
   one is listed. Multi-select. Stations already added are hidden. The description lists what was
   not searched and why:
   - "Wales also covers this area. It needs a free key from Natural Resources Wales. Choose
     Wales under Choose a country to set it up."
   - "Scotland could not be reached and was skipped."
4. Each picked station is probed (the existing test-before-configure). A station that fails is named
   in the error and unticked. The rest stay ticked.
5. Each station goes to its country: a new country entry with the station as its first subentry, or a
   new subentry on the country entry that exists. A country that has a notice to show (SEPA's
   allowance) shows it on a confirm step the first time that country is added.

### Choose a country

A dropdown of countries, with what each needs ("no account", "free key", "approval by the
agency"). Then one step per country, only where the country has something of its own:

| Country | Its own step | Then |
| --- | --- | --- |
| Ireland | Menu: near a location, by river, by station number (today's steps) | `pick` |
| England, Scotland, keyless newcomers | None. The publisher, licence and limits are in the `search` description | `search`, `pick` |
| Wales, Norway, Flanders, Switzerland | Credentials (below). Skipped when the country entry exists | `search`, `pick` |

Every country also accepts a station reference typed in, where the API can look one up. It is the
way out when a station has no coordinates.

### Credentials step

One step per credentialed country, so its text is translated like any other step. The description
carries: who publishes the data, the unofficial notice, the licence and attribution, "not for flood
warnings", and how to get access in numbered steps with the link. The same step serves setup,
Reconfigure and Reauthenticate. It makes one real request before it accepts the input. Errors:
`invalid_auth`, `cannot_connect`, `rate_limited`, `unknown`.

The entry is created as soon as the credentials are accepted, even with no station yet. Approval can
take days for two of these countries, and a user who has finally got a key should not lose it to a
search that finds nothing.

| Country | The description tells the user | Fields | Notes |
| --- | --- | --- | --- |
| **Wales** (NRW) | Sign up at the NRW API portal (free), subscribe, copy the key. OGL attribution. Not for safety-critical use | `api_key` | Header name to confirm. NRW asks that data is not stored over a year; the integration keeps the latest values and the week it keeps today |
| **Norway** (NVE HydAPI) | Create a key on the HydAPI users page. It is shown once. Credit NVE (NLOD) | `api_key` | Sent as `X-API-Key`. Level is parameter 1000 |
| **Flanders** (HIC) | Email the HIC to register for automated access (type 3) and wait for approval. Personal, non-commercial use | `client_id`, `client_secret` | Token for 24 h, requested at most once a day, kept in the entry. Daily allowance |
| **Switzerland** (FOEN) | Ask the FOEN Hydrology division for an account. Credentials are personal | To confirm | At least 10 minutes between downloads. The signed-in endpoint is not known yet, so this provider waits for a sample from an account holder |

Rules for credentials: sent only to the publisher's host through Home Assistant's shared session;
the `credentials` block, tokens and any URL carrying a key are redacted from diagnostics and logs,
with a standards test that checks it.

### "Add station" on a country

`search` and `pick`, limited to that country, starting from the home location. For Ireland the
first step is its find menu. If the stored credentials fail, the flow aborts and points to
Reauthenticate.

### What a provider supplies

```python
class CountryProvider:
    source: str                  # "nrw"; also the device_key prefix (OPW has none)
    bounds: tuple[float, ...]    # south, west, north, east: where it has stations
    needs: str                   # "none", "key" or "approval", shown in the country list
    min_scan_interval: int       # minutes
    def client(self, hass, entry) -> CountryClient
    async def async_search(self, client, location) -> list[Found]
    async def async_station(self, client, found) -> dict   # probe it; the subentry's data
    def coordinator(self, runtime, subentry) -> StationCoordinator
```

`Found`, `_found_nearby` and the labels in today's `config_flow.py` already have this shape. They
move to `search.py`. The per-country steps `england`, `england_station`, `scotland`,
`scotland_station`, `anywhere` and `anywhere_station` collapse into `search` and `pick`. Step ids
are not stored, so this changes tests and strings, not users' data.

## Migration

Moving the existing one-station entries into country entries is what makes the model single. Core
integrations made the same move when subentries arrived, so the registry calls exist for it.

- On setup of an old station entry: find or create the country entry for its `source`, add a
  subentry with the entry's `data` plus its stale hours and alert stage, move the device and its
  entities to the country entry and subentry in the registries, then remove the old entry.
- Unique ids, entity ids, device identifiers, names, areas, history and automations are untouched.
- The country's update interval is the shortest among its migrated stations, never below the
  source's minimum.
- It runs once, by itself, and is idempotent. A test fixture holds every stored shape since 1.0.0
  (OPW with no `source`, EA, SEPA, and the open provider PRs' shapes).
- Downgrading afterwards is not supported. The release notes say so under **Upgrading**, and the
  release is a major version.

Decision (maintainer, 2026-12-13): re-adding a station is quick, so a perfect migration is not a
blocker. The migration therefore ships with the country entries themselves, not in a later release,
and the code never carries two kinds of entry. If a stored entry cannot be migrated, it is left in
place with a repair issue asking the user to remove it and add the station again.

## Standards touched

- **Minimum Home Assistant.** Subentries need 2025.3.0. `hacs.json` and `tests.yml` move together.
  Consider a later floor: the integration page's handling of subentries improved in the releases
  after 2025.3, and the current floor is almost two years old. Check the page on the candidate floor
  before choosing.
- **`quality_scale.yaml`.** `reauthentication-flow` and `reconfiguration-flow` become done with the
  first credentialed country. `unique-config-entry` and `runtime-data` comments change. `stale-devices`
  and `dynamic-devices` stay exempt (stations are added and removed by the user) with the reason
  reworded.
- **`CLAUDE.md`.** Layout (`search.py`, the client per country), "each entry is one station", the
  `hass.data` exception (it goes away), the Silver line on credentials, and the unique id rule's
  wording for entries.
- **Tests.** Every new step in `tests/test_config_flow.py`; a redaction check; the migration
  fixtures; one bad station does not stop a country.
- **README and strings.** Configuration tables by the new labels, a table of what each country
  needs, `strings.json`, `en.json` and `ga.json` together.

## What is built

Built on the country entries of the provider stack (France, the United States, Czechia and
Luxembourg):

- Ireland, England and Scotland are country providers (`first_countries.py`), and so are Germany,
  Poland and Canada (in their coordinator files), so every country is one entry with station
  subentries.
- `migration.py` moves existing one-station entries under their country when Home Assistant
  starts, and when a flow starts. A station that can't be moved keeps working as its own entry,
  with a repair issue.
- The add flow starts at the map or at a country. The map asks only the countries the circle
  reaches (`CountryProvider.bounds`). Ireland keeps its river and station number steps.

Differences from this design, and what is left:

- Stale hours, the Flood Alert stage and "look for sensors again" are options of the country, as
  the provider stack built them, not settings of each station. The migration keeps the first
  station's values. A per-station Reconfigure step would restore finding 8.
- One station is still picked from the map list, and several from a country's list.
- Credentials, Reconfigure and Reauthenticate (rollout step 3) are not built. Nor are Wales,
  Norway, Flanders and Switzerland.
- France and the United States have no bounding box, because of their overseas stations, so the
  map always asks them.

## Rollout

Stacked draft PRs, each with tests, each leaving `main` releasable.

1. `search.py` and the shared `search` and `pick` steps for the three existing countries, with
   bounding boxes. Entries are still one per station. No data changes.
2. Country entries and station subentries, with the migration of existing station entries. Raises
   the minimum Home Assistant. Major release.
3. Credentials, Reconfigure and Reauthenticate, with redaction. Test-only provider.
4. The first keyless country on the new model (France), then Wales and Norway.
5. Flanders and Switzerland, when a client id and a sample are available.

The open provider PRs (Canada #30, Germany and Poland #31, extra sensors #32) can merge as station
entries before step 2 and are migrated in step 2 with the rest.

## Verified

Read from the Home Assistant 2025.3.0 source for this revision:

- `ConfigFlow.async_get_supported_subentry_types` and `ConfigSubentryFlow` exist.
- `async_create_entry(..., subentries=[...])` creates subentries with the entry, and
  `hass.config_entries.async_add_subentry` adds one to an existing entry.
- `async_add_entities(..., config_subentry_id=...)` and the device registry's
  `add_config_subentry_id` link a station's entities and device to its subentry.
- A subentry unique id is unique within its entry only, so the flow checks across entries itself.
- The strings are `config_subentries.<type>.initiate_flow.user`, `.initiate_flow.reconfigure`
  and `.entry_type`.

## Open questions

- The top button's word. Home Assistant builds it from `integration_type` (`hub` today, shown as
  "Add hub"). `service` fits a cloud data source better. The words per type are in the frontend and
  were not read, so check on a running instance before changing the manifest.
- When the top button adds a station to a country that already exists, the flow ends with a
  message ("Added to Ireland") rather than the usual success dialog with the area picker. Later
  Home Assistant versions can hand over to a subentry flow instead. Decide with the version floor.
- Switzerland: the signed-in endpoint and what the credential is.
- Flanders: a client id to test with.
- Wales: the key's header name, and whether a bulk call exists.
