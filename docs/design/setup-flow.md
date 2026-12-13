# Design: countries, credentials and the shared station search

Status: proposal, for review. Nothing here is implemented. Ireland, England and Scotland keep
working exactly as they do today.

This page is for maintainers. It is generic by design: no household, no personal station.
Water Levels is unofficial and is not made or endorsed by the OPW (waterlevel.ie), the
Environment Agency, SEPA or any other publisher named below.

## Why

Today every station is its own config entry, shown by Home Assistant as a "hub" with one gauge
device under it. That works for sources with no sign-in. It does not work for the countries we want
next:

- Wales (NRW), Norway (NVE), Flanders (HIC) and Switzerland (FOEN) need the user's own key or
  account. Entering it once per station is wrong, and one expired key should be fixed once.
- Flanders has a daily credit allowance and a token that may be requested once a day. Switzerland
  wants 10 minutes between downloads. These limits belong to the account, so every station of that
  country must share one client and one budget.
- A growing list of countries needs a place in the add flow that does not become a 15 item menu.

## Decisions to confirm

1. **Entry kinds.** Keep today's one-station entry for the sources that exist (a "station entry").
   Add a "country entry" that owns the credentials and a shared client, with each station as a
   config subentry. Section "Model".
2. **Which sources use a country entry.** Every credentialed country, and every new keyless
   country added after this lands. The existing station entries stay supported for good.
3. **Minimum Home Assistant 2025.3.** Config subentries arrived in 2025.3, so `hacs.json` and the
   CI matrix move up from 2025.2.0. Section "Standards touched".
4. **The top button.** Home Assistant builds "Add hub" from `integration_type: "hub"` in
   `manifest.json`. It is not a string we control. We can change the type (recommended:
   `service`, as this is a cloud API integration) and so change the word, but not write our own.
   The label per type needs checking on the minimum version before we commit (see Open questions).
5. **The station button.** A subentry type gives us a free label. Recommended "Add station".
   Kevin's "Add river location" is the alternative. About 6% of Irish stations are coastal, harbour
   or pier gauges, which is why the name "Water Levels" avoids "river". The label can change later
   without touching ids.

## Model

```
Water Levels (integration)
├── Station entry, one per station          legacy kind: Ireland, England, Scotland, and any
│   └── Device: station                     station entry already shipped. Unchanged.
└── Country entry, one per country          new kind
    │   data: country, credentials, intervals
    ├── Device: country (the service)       connection health only, via no parent
    └── Subentry "station", one per station
        └── Device: station                 via_device = the country device
```

### Config entries

| Kind | `data` | Unique id | Holds |
| --- | --- | --- | --- |
| Station entry (today) | `source`, `station`, `station_name`, ... as now | `water_levels_<device_key>` as now | One coordinator in `runtime_data`, as now |
| Country entry (new) | `source` (the country's key, for example `nrw`), `credentials` (when the source has them), `entry_kind: "country"` | `country_<source>` | A `CountryRuntime`: the shared client and one coordinator per station subentry |

A country entry has one unique id per country, so a user cannot add Wales twice. A second Welsh
account is not supported: one country, one credential set.

An entry with no `entry_kind` is a station entry, so every stored entry stays valid and no
migration runs.

### Subentries

One subentry type, `station`.

| Field | Value |
| --- | --- |
| `unique_id` | the station's `device_key`, for example `nrw_1234` |
| `title` | the station name, with the river when the source gives one |
| `data` | what a station entry stores today: `station`, `station_name`, `available_sensors`, `latitude`, `longitude`, `level_measure`, and so on |

Station level settings (Flood Alert's lowest stage) sit on the subentry, edited through its
reconfigure flow. Country level settings (update interval, stale hours) sit in the country entry's
options. The interval is clamped to the source's minimum, as `min_scan_interval` does now.

### Devices

- **Station device.** Identifiers `(DOMAIN, device_key)`, exactly as now. For a country entry the
  device also sets `via_device` to the country device and is linked to its subentry, so removing
  the subentry removes the station's device and entities.
- **Country device.** Identifiers `(DOMAIN, "country_<source>")`, `entry_type=SERVICE`, named for the
  country and its publisher. It carries a small number of diagnostic entities: Connection (is the
  service reachable and the credentials accepted), and Requests remaining where the API reports a
  budget. Station entries have no country device, so nothing about them changes.
- A user sees: the Water Levels page, each country entry as one card, and its stations as devices
  nested under it.

### Unique ids

Entity unique ids stay `f"{DOMAIN}_{device_key}_{key}"`. New sources prefix their key (`nrw_`, `nve_`,
`hic_`, `foen_`) as the others do, so nothing collides. Entry and subentry ids are new and nothing
refers to them from existing entities.

### Why not turn the existing station entries into subentries

It would let a user hold all Irish stations under one card. It would also mean moving each
existing device and entity to a new entry in the registries, for no new capability: the existing
sources have no credentials and no shared budget beyond what `hass.data` already shares. The risk
is a broken entity history. Not worth it now. If asked for, add an opt-in "Group my stations by
country" action later, as its own design.

## Buttons and what they open

| Where | Label | Opens |
| --- | --- | --- |
| Integration page, top | "Add service" (see decision 4) | The country step |
| Country entry card | "Add station" (subentry type `station`) | Station search for that country, behind that country's credentials |
| Station entry (legacy) | none | Nothing new. Users add another station from the top button |
| Country entry, Configure | "Configure" | Options: update interval, stale hours |
| Country entry, "Reconfigure" | "Reconfigure" | Credentials, using the same step as setup |
| Banner when credentials fail | "Reauthenticate" | The credentials step, prefilled but for the secret |

### The country step

Replaces the first menu. While there are six or fewer sources, a menu stays. After that it is a
searchable dropdown, grouped by region, so the list can grow without a new design.

```
Add service
  Which country?
    Ireland            → today's Ireland menu (nearby, river, station number)
    England            → today's flow
    Scotland           → today's flow
    Wales              → guided country flow, credentials
    Norway             → guided country flow, credentials
    Flanders (Belgium) → guided country flow, credentials
    Switzerland        → guided country flow, credentials
    France ...         → guided country flow, no credentials
    Search all countries → shared map search (below)
```

Ireland, England and Scotland keep their steps, errors and tests untouched. Only the entry point
moves.

## The guided country flow

Every country entry runs the same skeleton. A provider fills in the parts that differ, as the existing
providers already add their own config flow steps.

1. **`country_intro`.** Shows, from the provider's translations: who publishes the data, the
   licence and attribution wording, the unofficial notice, the "not for flood warnings" notice, and
   how to get access (a link and the plain steps). Has no fields, so it is a read and "Next".
   Skipped by nobody: the notices are required.
2. **`country_credentials`.** Only for providers with credentials. Fields come from the provider.
   The step validates with one real request before it moves on. Errors: `invalid_auth`,
   `cannot_connect`, `rate_limited`, `unknown`.
3. **`country_location`.** The shared map search (below).
4. **`country_station`.** Pick one or more stations from the results.
5. **Create.** The entry is created with its first station subentries in the same call. A second
   station later goes through "Add station", which starts at step 3, because the credentials are
   already stored.

If a user opens "Add station" on a country whose credentials now fail, the flow aborts into
reauth rather than showing an empty list.

### What a provider supplies

```python
class CountryProvider:
    source: str                      # "nrw"; prefix of device_key
    credential_fields: dict[...]     # empty for keyless countries
    min_scan_interval: int           # shortest the options allow, in minutes
    async def async_validate(self, session, credentials) -> None
    async def async_search(self, client, location, radius_km) -> list[Found]
    async def async_station_data(self, client, found) -> dict   # what a subentry stores
    def coordinator(self, runtime, subentry) -> StationCoordinator
```

`providers.py` gains a `COUNTRY_PROVIDERS` registry beside `PROVIDERS`. A provider with
unusual steps (a token request, a terms checkbox) adds its own `async_step_*` methods.

### Credentialed countries

Sources are from `research/new-country-shortlist.md`. Items marked "to confirm" were not read from the
publisher and must be checked with a real account before that provider ships.

| Country | Intro tells the user | Credential fields | Stored as | Validation request | Notes |
| --- | --- | --- | --- | --- | --- |
| **Wales** (NRW) | Sign up at the NRW API portal (free), subscribe, copy the subscription key. OGL attribution wording. Not for safety critical use or flood warnings | `api_key` | `credentials.api_key` | List stations. 401/403 is `invalid_auth` | Header name to confirm. Readings every 15 minutes. NRW asks that data is not stored over a year, so the integration keeps only the latest values and the week it keeps today |
| **Norway** (NVE HydAPI) | Create a key at the NVE HydAPI users page. It is shown once, so copy it now. Credit NVE (NLOD) | `api_key` | `credentials.api_key` | Station list. Sent as `X-API-Key` | Read the `x-rate-limit-*` headers and back off; numbers not published. Level is parameter 1000 |
| **Flanders** (HIC) | Email the HIC to register for automated access (type 3), wait for approval, then paste the client id and secret. Say clearly that approval is by the agency and can take time, and that use is personal and non commercial | `client_id`, `client_secret` | `credentials.*`, plus `token` and `token_expires` | Request a token, then one cheap data call | Token lasts 24 h and may be requested at most once per 24 h, so it is stored in the entry and reused across restarts. A daily credit allowance: see "Budgets" |
| **Switzerland** (FOEN) | Ask the FOEN Hydrology division for an account (a published address), then paste the credentials. Credentials are personal and must not be shared | to confirm (account name and password, or a key) | `credentials.*` | to confirm | At least 10 minutes between downloads. The authenticated endpoint and format are **not yet known**; someone with an account must show one sample before this provider is designed. Everything else here is ready for it |

Rules for every credentialed provider:

- Credentials go only to that publisher's host, through the shared `aiohttp` session.
- Diagnostics and logs redact the whole `credentials` block, tokens, and any URL that carries a key.
  `test_standards.py` gets a check that no diagnostics output contains a credential.
- A 401 or 403 after setup starts reauth (`ConfigEntryAuthFailed`). Entities keep their last reading
  and show stale, as they do for any outage. Reauth flow fixes the secret and reloads the entry.
- Reauth must not loop. One failed token request does not retry until the next scheduled update.

### Keyless countries

The same skeleton minus step 2. The entry holds no secrets, so there is no reauth. France,
Luxembourg, Czechia, USA and the other keyless sources in the shortlist go this way. A keyless
provider still gets the shared client, which matters for one bulk call serving every station (Hub'Eau
and the English feed already work like that).

## Shared map search

Today `config_flow.py` has one search function per country that returns `Found` (country, reference,
name, coordinates). The map search is the same location selector for every country. The design
makes that explicit.

- **`async_search(client, location, radius_km) -> list[Found]`** is the one thing a provider must
  provide. The flow does the rest: the selector, sorting by distance, hiding stations already
  added, labelling with the country when more than one is searched.
- **Search all countries** calls every keyless provider, plus the legacy ones, in parallel and merges
  the results. It never calls a credentialed provider the user has not set up, because it cannot
  list stations without their key. If the user has already added a credentialed country, that
  country is searched too, using its stored key.
- **Adding a result** depends on where it came from:

| Result's country | An entry for it exists | Result |
| --- | --- | --- |
| Legacy source (IE, England, Scotland) | not applicable | A station entry, as today |
| Keyless country entry kind | yes | A subentry on the existing country entry |
| Keyless country entry kind | no | A new country entry with this station as its first subentry |
| Credentialed | yes | A subentry |
| Credentialed | no | The flow continues into `country_intro` and `country_credentials` for that country, remembers the chosen station, then creates the entry with it |

- **Grouping.** Country is the only grouping Home Assistant shows, through the country entry and
  `via_device`. A river or catchment appears in the station's name and in the picker's label, for
  example "Coolroe (River Slaney)", not as a device. A river is a property of a station, not a
  place a user manages.
- **Duplicates.** A station is unique by `device_key` across every entry and subentry. The search
  hides stations that exist in either kind, and setup aborts with `already_configured` if the same
  key arrives another way.
- **Multiple stations at once.** The station step becomes a multi select for country entries, since
  creating several subentries in one call is cheap. Station entries keep the single select.

## Runtime

- `entry.runtime_data` for a country entry is a `CountryRuntime`: the client, the budget and
  `coordinators: dict[subentry_id, StationCoordinator]`. For a station entry it stays the coordinator.
  A helper, `station_coordinators(entry)`, returns `(subentry_id | None, coordinator)` pairs and is
  all the platforms need to learn.
- Each platform adds a station's entities with `config_subentry_id=` for a country entry.
- Adding or removing a subentry does not reload the whole entry. An update listener adds or drops that
  one coordinator and its entities. Options and credential changes reload the entry, as options do
  today.
- The station issue ("not reporting for 30 days") works per station, keyed by `device_key`, so it is
  unchanged.
- One country, one client, one scheduler. The update interval is the country's, and the client
  decides when a request may go out.

### Budgets

A country's client enforces the publisher's limits, so a station's coordinator cannot overrun them:

| Limit | Where it lives |
| --- | --- |
| Minimum gap between downloads (Switzerland, 10 min) | Client waits, then serves the cached response to coordinators that ask early |
| Daily credit allowance (Flanders, SEPA style) | Client tracks credits used, stretches the interval as stations are added, and the intro and the station step state the cost |
| Token lifetime (Flanders) | Client refreshes inside the 24 h window, persists the token, never asks twice a day |
| Rate limit headers (Norway) | Client backs off on 429 and logs once |
| One bulk call for all stations (England, Hub'Eau) | Client keeps one latest readings fetch, as `LatestReadings` does now |

## Standards touched

These change together in the implementation PRs, per the rules in `CLAUDE.md`.

- **`hacs.json` and `tests.yml`**: minimum Home Assistant to 2025.3.0, together
  (`test_ci_tests_the_minimum_home_assistant`).
- **`manifest.json`**: `integration_type` per decision 4.
- **`quality_scale.yaml`**:
  - `reauthentication-flow` moves from exempt to done with the first credentialed country.
  - `reconfiguration-flow` becomes done (credentials need it).
  - `dynamic-devices` and `stale-devices` are revisited. Stations are added by the user, not
    discovered, so exempt may still hold. Say so with the reason, or move them to done.
  - `unique-config-entry` and `entity-unique-id` comments mention the new entry kind.
- **`CLAUDE.md`**: the Layout table (new `country.py`, `search.py`), "each entry is one station"
  reworded to two kinds, the Gold line "one device per station", and the Silver line on credentials.
- **Tests**:
  - `test_every_config_flow_step_is_tested` already covers the new steps.
  - `test_entities_use_the_shared_base` accepts the country diagnostic entity through a
    `CountryEntity(WaterlevelEntity)`.
  - A credentials redaction check.
  - Legacy entries load unchanged: a fixture of each stored shape from the 1.0.0 release.
- **README**: an "Adding a country" section, a table of what each country needs, its attribution and
  its limits, and the same for reauth.
- **Strings**: every new step, error and `data_description` in `strings.json`, `en.json` and
  `ga.json`.

## Rollout

A stacked series of draft PRs, each with tests, each leaving main releasable.

1. **Country entries and subentries**, with a fake provider in tests only. Raises the minimum Home
   Assistant. No new country.
2. **Credentials step, reconfigure and reauth**, with redaction. Still tested against the fake.
3. **Shared map search refactor**: `search.py`, the same behaviour for Ireland, England and
   Scotland, a new country step and the renamed buttons.
4. **First keyless country** on the new model (France is the largest and has no key).
5. **Wales**, then **Norway**.
6. **Flanders** (needs a real client id to test) and **Switzerland** (needs the endpoint).

The open provider PRs (Canada #30, Germany and Poland #31, extra sensors #32) are built as station
entries. They can merge as they are, because station entries stay supported. Only countries added
after step 3 use country entries. Moving them is optional and can wait.

## Open questions

- Which word for the top button, once the label for each `integration_type` is checked on 2025.3?
  The developer docs did not list them when this was written.
- "Add station" or "Add river location"?
- Should a new keyless country use a country entry (recommended, for one shared client and a country
  device) or stay a station entry (less new code)?
- The exact `strings.json` keys for the subentry button label and the call that creates subentries with
  the entry were not read from the docs for this page. Confirm both in step 1 against 2025.3.
- Switzerland: what is the authenticated endpoint, and what is the credential?
- Flanders: a client id for testing, or a user willing to run the check?
- Wales: the subscription key header name, and whether a bulk call exists.
