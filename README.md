<img src="docs/flags/gb.svg" alt="" height="14"> **English** · <img src="docs/flags/de.svg" alt="" height="14"> [Deutsch](README.de.md) · <img src="docs/flags/es.png" alt="" height="14"> [Español](README.es.md) · <img src="docs/flags/fr.svg" alt="" height="14"> [Français](README.fr.md) · <img src="docs/flags/it.svg" alt="" height="14"> [Italiano](README.it.md) · <img src="docs/flags/nl.svg" alt="" height="14"> [Nederlands](README.nl.md) · <img src="docs/flags/pl.svg" alt="" height="14"> [Polski](README.pl.md) · <img src="docs/flags/cz.svg" alt="" height="14"> [Čeština](README.cs.md) · <img src="docs/flags/se.svg" alt="" height="14"> [Svenska](README.sv.md)

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="custom_components/water_levels/brand/dark_logo.png">
    <img src="custom_components/water_levels/brand/logo.png" alt="Water Levels" height="96">
  </picture>
</p>

# Water Levels for Home Assistant

[![HACS][hacs-badge]](https://github.com/hacs/integration)
![Installs][analytics-badge]
[![Release][release-badge]](https://github.com/macuistin/ha-waterlevels/releases)
[![Commit activity][commits-badge]](https://github.com/macuistin/ha-waterlevels/commits/main)
[![Licence][licence-badge]](LICENSE)

[hacs-badge]: https://img.shields.io/badge/HACS-Default-41BDF5.svg
[analytics-badge]: https://img.shields.io/badge/dynamic/json?color=41BDF5&logo=home-assistant&label=integration%20usage&suffix=%20installs&cacheSeconds=15600&url=https://analytics.home-assistant.io/custom_integrations.json&query=$.water_levels.total
[release-badge]: https://img.shields.io/github/v/release/macuistin/ha-waterlevels
[commits-badge]: https://img.shields.io/github/commit-activity/y/macuistin/ha-waterlevels
[licence-badge]: https://img.shields.io/github/license/macuistin/ha-waterlevels

A custom Home Assistant integration that shows real-time river gauge data published by the public services of more than 30 countries, from Ireland and the United Kingdom to Japan and New Zealand. In about 100 more it shows the levels of large rivers that a satellite measures, which are days or weeks old. Most of it is read through the [Water Levels service](docs/service.md), so you need no account and no API key. [All countries](docs/countries.md#all-countries) names each one and who publishes its data.

> **Unofficial.** This is a community-built integration. It is not made, endorsed or supported by waterlevel.ie, the Office of Public Works, the Environment Agency, SEPA, the WSV (PEGELONLINE), IMGW-PIB, Environment and Climate Change Canada or Hub'Eau (Eaufrance), USGS, NOAA, ČHMÚ, the Administration de la gestion de l'eau, the Lithuanian Hydrometeorological Service, SYKE, Rijkswaterstaat, SMHI, the Federal Office for the Environment FOEN, Danmarks Miljøportal, NVE, Natural Resources Wales, Waterinfo.be, the Service public de Wallonie, the Slovenian Environment Agency, ARPA Lombardia or IDEAM; it only reads the open data they publish. Report problems with the integration on this repository's [issue tracker](https://github.com/macuistin/ha-waterlevels/issues), not to them.

Each gauge station becomes a **device** in Home Assistant with all its sensors, flood alerts, and threshold controls grouped underneath.

> [!WARNING]
> **This is not a flood warning service.** Readings can be late, missing or wrong, and the flood stages here come from thresholds you set (or ones suggested from past data), not from any official assessment. For flood warnings, use your country's official service (linked under [Supported stations](docs/countries.md)) and follow advice from your local authority.

## Use cases

- Get a phone notification when the river near your home, farm or business passes a level you choose.
- See how high a river is, and where it is heading, before you set off to paddle, fish or walk beside it.
- Chart river levels next to rainfall from a weather integration to see how fast a catchment responds.
- Put a picture of your river on a dashboard, with its level, trend and your own flood levels.
- Show gauges on a map card, or watch a remote gauge's battery and signal.

## Features

- Add river gauges in more than 30 countries, from Ireland and the United Kingdom to Japan, Brazil and New Zealand, and large rivers in about 100 more by satellite. See [all countries](docs/countries.md#all-countries)
- Find stations three ways: the nearest to your home, by the name of a river or place, or on the map. There is no country to choose, and you can add several at once
- A country added to the [Water Levels service](docs/service.md) is on the map without an update of the integration
- Auto-detects which sensors are available for each station
- Sensors poll every 15 minutes where the source allows it, asking for all your stations together, to keep requests low
- Up to 10 stations kept up to date, each its own device. Stations you had before version 2 are all kept, also when you have more
- No YAML configuration required
- Setup, entity names and dashboard cards in 24 languages (all but English are machine-drafted and need review by a fluent speaker)

## Documentation

| Page | Read it for |
| --- | --- |
| [Entities](docs/entities.md) | Every sensor, flood alert and threshold number, and how default thresholds are chosen |
| [Official warnings](docs/official-warnings.md) | The flood and weather warnings of the authorities at your stations, and where there are any |
| [Supported stations](docs/countries.md) | Every country, who publishes its data, and the stations, update rate, thresholds and limits |
| [Configuration](docs/configuration.md) | Every setup field and option |
| [The Water Levels service](docs/service.md) | What the service does, what it sees of your home, and its limits |
| [Dashboard cards](docs/dashboard-cards.md) | How to add the river card and the list of rivers, what they show, and the full gauge a tap opens |
| [Dashboards and automations](docs/automations.md) | A dashboard card, the flood warning blueprint and automation examples |
| [Updates, limitations and troubleshooting](docs/troubleshooting.md) | How data is updated, known limitations and fixes for common problems |
| [Data & Attribution](docs/attribution.md) | Each provider's licence, credit line and request limits |

## Installation

### Via HACS (recommended)

1. In Home Assistant, open **HACS** and search for "Water Levels".
2. Open it and select **Download**.
3. Restart Home Assistant.

On Home Assistant 2026.11 and later you can also find it in the Home Assistant Marketplace.

### Via HACS as a custom repository

Use this if the integration doesn't appear in the HACS search.

1. In Home Assistant, open **HACS → Integrations**
2. Click the three-dot menu → **Custom repositories**
3. Add `https://github.com/macuistin/ha-waterlevels` as an **Integration**
4. Search for "Water Levels" and install it
5. Restart Home Assistant

### Manual

1. Download or clone this repository
2. Copy the `custom_components/water_levels/` folder into your HA `config/custom_components/` directory
3. Restart Home Assistant

## Configuration

1. Go to **Settings → Devices & Services → Add Integration** and search for **Water Levels**.
2. Choose how to find a gauge: **Nearest to my home**, **Search by name** or **Choose on the map**.
3. Tick the stations you want.
4. The integration detects each station's sensors and creates a device for it.

To add more stations later, open **Configure** (the cog) on the Water Levels entry: it offers the same three ways. The thresholds are set on each device's page. [Configuration](docs/configuration.md) has every setup field and option.

## Entities

Each station has a Water Level, Water Level Trend, Flood Stage, Flood Alert, three adjustable threshold numbers, Station Information, Last Reading, Data Age and Data Stale, and in many countries the [official warnings](docs/official-warnings.md) there, plus Discharge, temperature and other readings where the gauge measures them. Not every station has every sensor, and some sensors are disabled by default. See [Entities](docs/entities.md) for the full list.

## Supported stations

[Supported stations](docs/countries.md) gives each country's stations, update rate, thresholds, limits and official flood warning service.

<img src="docs/flags/ie.svg" alt="" height="14"> [Ireland](docs/countries.md#ireland) · <img src="docs/flags/gb-eng.svg" alt="" height="14"> [England](docs/countries.md#england) · <img src="docs/flags/gb-sct.svg" alt="" height="14"> [Scotland](docs/countries.md#scotland) · <img src="docs/flags/gb-wls.svg" alt="" height="14"> [Wales](docs/countries.md#wales) · <img src="docs/flags/de.svg" alt="" height="14"> [Germany](docs/countries.md#germany) · <img src="docs/flags/pl.svg" alt="" height="14"> [Poland](docs/countries.md#poland) · <img src="docs/flags/ca.svg" alt="" height="14"> [Canada](docs/countries.md#canada) · <img src="docs/flags/fr.svg" alt="" height="14"> [France](docs/countries.md#france) · <img src="docs/flags/us.svg" alt="" height="14"> [United States](docs/countries.md#united-states) · <img src="docs/flags/cz.svg" alt="" height="14"> [Czechia](docs/countries.md#czechia) · <img src="docs/flags/lu.svg" alt="" height="14"> [Luxembourg](docs/countries.md#luxembourg) · <img src="docs/flags/lt.svg" alt="" height="14"> [Lithuania](docs/countries.md#lithuania) · <img src="docs/flags/fi.svg" alt="" height="14"> [Finland](docs/countries.md#finland) · <img src="docs/flags/nl.svg" alt="" height="14"> [Netherlands](docs/countries.md#netherlands) · <img src="docs/flags/se.svg" alt="" height="14"> [Sweden](docs/countries.md#sweden) · <img src="docs/flags/ch.svg" alt="" height="14"> [Switzerland](docs/countries.md#switzerland) · <img src="docs/flags/dk.svg" alt="" height="14"> [Denmark](docs/countries.md#denmark) · <img src="docs/flags/no.svg" alt="" height="14"> [Norway](docs/countries.md#norway) · <img src="docs/flags/be.svg" alt="" height="14"> [Flanders](docs/countries.md#flanders) · <img src="docs/flags/be.svg" alt="" height="14"> [Wallonia](docs/countries.md#wallonia) · <img src="docs/flags/si.svg" alt="" height="14"> [Slovenia](docs/countries.md#slovenia) · <img src="docs/flags/it.svg" alt="" height="14"> [Lombardy](docs/countries.md#lombardy) · <img src="docs/flags/co.svg" alt="" height="14"> [Colombia](docs/countries.md#colombia) · [and more](docs/countries.md#more-countries)

## Dashboard cards

![River cards from a mini tile to a wall, with made-up rivers](docs/images/river-card-sizes.png)

The integration brings two cards, with nothing else to install: **Water Levels: river** draws one station, and **Water Levels: list of rivers** has a line for each. There is also a badge for the top of a dashboard. To add a card:

1. Open a dashboard and select the pencil to edit it.
2. Select **+** (**Add card**), then the **By card** tab.
3. Search for "Water Levels" and pick a card.
4. Choose your station and a **Size**, from a mini tile to one for a tablet on the wall, and select **Save**.

**You can resize a river card** at any time: edit it and pick another **Size**, or drag the sliders on its **Layout** tab. [How to resize a card](docs/dashboard-cards.md#resize-a-river-card) shows each step.

![The settings of a river card with its nine sizes, with a made-up river](docs/images/card-size.png)

Tap a card to open the full gauge, with a replay of the last 24 hours, a chart of up to 30 days, your levels, and a list of all your stations. [Dashboard cards](docs/dashboard-cards.md) explains what the pictures show, the sizes and every setting.

## Dashboards and automations

A history graph card, a ready-made blueprint that notifies you when a river rises, and examples for alerts, rising rivers and offline gauges are in [Dashboards and automations](docs/automations.md).

[![Open your Home Assistant instance and show the blueprint import dialog with this blueprint pre-filled.](https://my.home-assistant.io/badges/blueprint_import.svg)](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https%3A%2F%2Fgithub.com%2Fmacuistin%2Fha-waterlevels%2Fblob%2Fmain%2Fblueprints%2Fautomation%2Fwater_levels%2Friver_rising.yaml)

## How the data is updated

Most stations are read through the [Water Levels service](docs/service.md), which sees your home's internet address and the stations you read, and saves neither. Each country is read as often as its publisher allows, at most every 15 minutes. If a gauge stops reporting, sensors keep their last reading and are flagged stale. See [How the data is updated](docs/troubleshooting.md#how-the-data-is-updated).

## Known limitations

Levels are relative to each station's own datum, and suggested thresholds are statistics, not warnings. See [Known limitations](docs/troubleshooting.md#known-limitations).

## Troubleshooting

Values frozen, a missing sensor: see [Troubleshooting](docs/troubleshooting.md#troubleshooting).

## Removing the integration

1. Go to **Settings → Devices & Services → Water Levels**.
2. Open the **⋮** menu of the **Water Levels** entry and choose **Delete**. This removes every station with its device and entities. To remove one station only, open its own **⋮** menu and choose **Remove device**.
3. To remove the code as well, uninstall **Water Levels** in HACS (or delete `config/custom_components/water_levels/` for a manual install), then restart Home Assistant.

## Data & Attribution

All readings come from public services run by others. This integration is unofficial and uses none of their logos. Each provider's licence, credit line and request limits are on the [Data & Attribution](docs/attribution.md) page.

## Changes

What each release changed is in [CHANGELOG.md](CHANGELOG.md).

## Suggestions

Do you know a river or water level data source we don't cover yet? [Suggest a data source](https://github.com/macuistin/ha-waterlevels/issues/new?template=new-data-source.yml), or [request a feature](https://github.com/macuistin/ha-waterlevels/issues/new?template=feature-request.yml).

## Support the project

The integration is free and works the same without this. If it is useful to you, you can support its development through [Buy Me a Coffee](https://buymeacoffee.com/macuistin).

[![Buy Me a Coffee](https://cdn.buymeacoffee.com/buttons/v2/default-yellow.png)](https://buymeacoffee.com/macuistin)
