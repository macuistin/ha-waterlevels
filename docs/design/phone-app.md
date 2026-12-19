# Design: a standalone phone app

Status: proposal, scoping only. No repository, code or release exists for it. The Home Assistant
integration stays as it is.

This page is for maintainers. A phone app would be unofficial, like the integration. It is not made or
endorsed by the OPW (waterlevel.ie), the Environment Agency, SEPA or any other publisher named in
[Data & Attribution](../attribution.md).

## Recommendation

The app lives in its own **private repository**, separate from this one (see "Repository").

Build one **Flutter** app for iOS and Android. It **reads the public sources directly from the
phone**, with no server of ours in the middle. Version 1 covers the keyless countries whose licences
allow it, finds stations on a map, lets people follow stations, and sends **local alerts** from
background refresh. A small push server is a later, optional step, limited to permissively licensed
sources.

Why this combination:

- One codebase and one language for two stores. Flutter's map, list and chart widgets are mature
  and a river-level app needs little native code.
- Direct reads keep us out of the business of redistributing data. Several sources forbid that (see
  "Licences"). A phone calling a source is the same use as the integration on a user's own Home
  Assistant.
- Per-IP limits (SEPA's 5,000 credits a day, OPW's 15 minutes) are spread over the users' own
  addresses, not concentrated on one server.
- No backend means no running cost, no accounts, no personal data, and a simple privacy label.

## 1. Platforms and build

| Option | For | Against |
| --- | --- | --- |
| **Flutter** (recommended) | One codebase, consistent UI, good offline storage and map packages, fast to ship two stores. Dart ports the parsers cleanly | Dart is new to this repo. Background work on iOS needs a plugin (`workmanager`) |
| React Native | JavaScript/TypeScript, large ecosystem | More native-module upgrades to keep up with; the map and background story is no simpler |
| Native (Swift and Kotlin) | Best background and widget support | Two codebases and two sets of parsers, about double the effort for a hobby-scale app |
| Home Assistant companion app | Free | Needs a Home Assistant install, which is what this app is meant to avoid |

Suggested stack: Flutter, `flutter_map` with OpenStreetMap tiles (check the tile policy, or use a
free tile provider with attribution), `drift` (SQLite) for followed stations and kept readings,
`dio` for requests, `flutter_local_notifications`, `workmanager` for background refresh, `fl_chart`
for the history graph, and ARB files for translations.

## 2. Reuse of the integration

The providers are Python, so the code cannot run on a phone. What can be reused:

- **The knowledge.** Each `*_api.py` records the real endpoints, units, time zones, quirks and
  threshold rules. The Dart clients are ports of the pure `parse_*` functions.
- **The test fixtures.** Saved responses and expected values from `tests/` become the Dart
  tests, so both implementations are held to the same answers.
- **The data model.** Station, reading, thresholds, trend, flood stage, stale after N hours. The
  names and meanings stay the same so the app and integration agree.
- **The attribution table and the translations.** Strings can be copied across.

Not recommended: a Python backend wrapping the providers so the app talks to one API. It is less
work per country, but it redistributes the data (a problem for several sources), needs hosting and
turns every user into traffic on our server.

Because the integration is MIT licensed and public, the private app repo may copy its fixtures,
endpoint notes and strings freely, and may track it as a read-only git submodule or a scripted
copy. Nothing flows the other way: the integration never depends on the app.

Keep the two in step by treating `docs/attribution.md` and `docs/countries.md` as the source of
truth for licences and limits, and by adding a short checklist to the app repo that points at them.

## Repository

A new private repository, for example `water-levels-app`, owned by the same account.

- **Set-up.** Flutter project with `ruff`-style discipline ported as `dart analyze` and `dart format`,
  tests in CI, branch protection on `main`, and the same working rules as this repo (tests with every
  behaviour change, Conventional Commits, no force-push on open PRs, changelog, UK English).
  A `CLAUDE.md` should carry those rules and point at this repo's `docs/attribution.md` and
  `docs/countries.md` for licences. Signing keys, the Play upload key and App Store Connect keys go
  in repository secrets, never in the tree.
- **CI cost.** Private repositories get a monthly allowance of free Actions minutes. iOS builds run
  on macOS runners that use ten times the minutes. Run tests on Linux for every PR and build iOS
  only on release branches, or build iOS locally with Xcode.
- **Access for assistants.** Claude sessions here can reach only `macuistin/ha-waterlevels`.
  Working in the private repo needs it added to the project and the GitHub app installed on it.
  This is a step for Kevin, and nothing is created until he asks.
- **What private does and does not change.** The source stays closed, but the shipped app is public,
  so every credit, disclaimer and licence duty in section 5 applies in full. Closed source also makes
  share-alike sources (Lithuania, Colombia) a question only if the app redistributes data, which
  direct reads do not. If the app is open-sourced later, check dependency licences first.
- **Releases.** The app has its own versions and store releases. It never touches this repo's
  release workflow or `manifest.json`.
- **Docs.** The public integration docs need no change. Public mention of the app waits until it is
  published.

## 3. Finding and following stations

- **Find.** Open on a map centred on the user's location (asked for with "while using" permission,
  with a manual place search as the fallback). A station list sits under the map, nearest first.
  Search by name or river. Each country exposes its station list the way the integration's
  `async_search` does. Large lists (Canada, the United States) are fetched by area.
- **Follow.** Tap a station to see the level, trend, flood stage, discharge where measured, a
  graph and the time of the last reading. A star follows it. Followed stations are stored on the
  device, with the last good reading kept through an outage and flagged as stale, as the
  integration does.
- **Home view.** The followed stations, each with level, trend arrow and stage colour, plus
  "updated 12 minutes ago".
- **Thresholds.** Use the source's published levels where they exist, as the integration does.
  Otherwise let the user set their own level per station.
- **Widgets.** A home screen widget for one followed station is a good phase 2 item.

## 4. Alerts

Alerts are the one feature that pulls toward a server, so it is a choice (see "Open choices").

| Approach | How it works | Trade-off |
| --- | --- | --- |
| **Local alerts** (recommended for v1) | Background refresh wakes the app about every 15 to 60 minutes, reads the followed stations, and posts a notification when a level crosses the user's threshold or the stage rises | No server and no personal data. iOS decides when background work runs, so timing is best effort and can be hours late. Android is more reliable |
| **Push server** | A small service polls the permitted sources once and sends push messages (APNs and FCM) to subscribers | Reliable and timely. Needs hosting, a device-token store (personal data) and a privacy policy. It redistributes data, so only sources whose licence allows it can be included |

Alerts must carry the same disclaimer as the integration: this is not an official flood warning.
Czechia's terms forbid use to issue warnings, so no alerts for Czech stations. The app should link to
each country's official warning service, as `docs/countries.md` does.

## 5. Licences and store listings

The same sources, the same terms, so the same credit lines as `docs/attribution.md`. For an app:

- **Credit in the app.** An About screen lists every source with its sentence from the attribution
  table, and each station screen shows its source's credit line (required for Poland, Sweden,
  Denmark, Norway and others).
- **Unofficial notice.** In the app, the store description and the privacy page. Never use a
  publisher's name in the app title or icon, and never copy their logos. Use original artwork
  (`brand/` has the integration's icon as a starting point).
- **Store listing.** App Store and Google Play reviewers like a plain statement: "Unofficial.
  Uses public data from [list]. Not an emergency or flood warning service." Name the publishers only
  to say where data comes from. Mention the data is provisional where the source says so.
- **Privacy.** With direct reads and local alerts the app collects nothing. Say so (Apple's
  "Data Not Collected" label, Google's data safety form). Location stays on the device. Note that
  the publishers see the user's IP address when the app calls them, as for any website.
- **Not safety critical.** Add a short disclaimer on first run and in the listing.

Source-by-source blockers for a public app:

| Source | Issue | Plan |
| --- | --- | --- |
| Wallonia (SPW) | Data may not be passed on without written agreement. Direct reads by the user's own phone are likely fine, but a store app is wider than a personal install | Ask the SPW, or leave out of v1 |
| Switzerland | Free for non-commercial use through the unofficial Existenz mirror, which says it is not an official service | Leave out of v1. Revisit with the FOEN's own API |
| Czechia | No use to issue warnings | Include with no alerts, or leave out of v1 |
| Lithuania, Colombia | CC BY-SA 4.0 (share-alike) applies to data we share on. A direct read shares nothing | Fine for direct reads. Revisit for a push server |
| Poland | Must say the data is processed | Already in the credit line |
| Norway, Wales | Need a per-user API key | Needs a key entry screen and secure storage. Phase 2, or never, because a key is a barrier for casual users |
| Scotland | 5,000 credits a day per IP address | Fine per phone, since each user has their own address. Mind the 30-minute floor |
| Ireland | Poll at most every 15 minutes | Fine. Respect it in background refresh |
| Slovenia, Lombardy, Flanders | Licence text is general or about re-use | Re-read the terms before shipping |

A person should read each licence once more before the first store submission. This table is a
working summary, not legal advice.

**Developer accounts.** Apple Developer Program (about 99 USD a year) and Google Play (one-off
25 USD). Apple review often asks for a working demo and a privacy policy URL. A GitHub Pages page
is enough for the policy.

## 6. Scope and effort

Rough effort for one developer working with an AI assistant, in working days. These are estimates,
not measured.

| Phase | Contents | Days |
| --- | --- | --- |
| 0. Setup | Repository, CI, signing, brand, store accounts, privacy page | 3 to 5 |
| 1. Core | Data model, storage, map and list, station screen, follow, stale handling | 8 to 12 |
| 2. First sources | Ireland, England, Germany, France, United States (keyless, clear licences). About 1 to 2 days each, with fixtures ported from the integration | 7 to 10 |
| 3. Alerts | Local notifications and background refresh, per-station thresholds, disclaimers | 4 to 6 |
| 4. Polish and release | Translations (English plus a few), accessibility, dark mode, store listing and screenshots, review rounds | 7 to 10 |
| **Total for v1** | Five countries, local alerts | **about 30 to 45 days** |

Later: each further keyless country is 1 to 2 days, a widget 3 to 5, a push server 8 to 12 plus
hosting and a privacy policy, and key-based countries 3 to 4 once there is a key screen.

Main risks: iOS background timing makes alerts unreliable, store review for anything that sounds
like a flood warning, a source changing its API, and ongoing maintenance of two code bases (the
integration and the app) that parse the same sources.

## Open choices

1. **Go ahead at all?** The Home Assistant integration already covers 22 sources. A phone app is a
   separate product to keep running.
2. **Alerts: local only, or a push server?** Recommended: local only for v1.
3. **Which countries first?** Recommended: Ireland, England, Germany, France and the United States.
4. **Free or paid, and who publishes it?** Under a personal or an organisation developer account.
   Non-commercial is simplest for licence reasons (Switzerland, Wallonia).
5. **Name.** The app needs its own name that is not a publisher's. The repository is decided:
   new and private.
6. **Which languages?** The integration has eleven translations. The app could start with English
   and add the same ones later.
