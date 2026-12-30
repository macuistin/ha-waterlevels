<img src="docs/flags/gb.svg" alt="" height="14"> [English](README.md) · <img src="docs/flags/de.svg" alt="" height="14"> [Deutsch](README.de.md) · <img src="docs/flags/es.png" alt="" height="14"> [Español](README.es.md) · <img src="docs/flags/fr.svg" alt="" height="14"> [Français](README.fr.md) · <img src="docs/flags/it.svg" alt="" height="14"> [Italiano](README.it.md) · <img src="docs/flags/nl.svg" alt="" height="14"> **Nederlands** · <img src="docs/flags/pl.svg" alt="" height="14"> [Polski](README.pl.md) · <img src="docs/flags/cz.svg" alt="" height="14"> [Čeština](README.cs.md) · <img src="docs/flags/se.svg" alt="" height="14"> [Svenska](README.sv.md)

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="custom_components/water_levels/brand/dark_logo.png">
    <img src="custom_components/water_levels/brand/logo.png" alt="Water Levels" height="96">
  </picture>
</p>

# Water Levels voor Home Assistant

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

Een aangepaste Home Assistant-integratie die realtime peilgegevens van rivieren leest uit de openbare diensten van meer dan 30 landen, van Ierland en het Verenigd Koninkrijk tot Japan en Nieuw-Zeeland. In ongeveer 100 andere landen toont ze de standen van grote rivieren die een satelliet meet. Die zijn dagen of weken oud. [Ondersteunde stations](docs/countries.md#all-countries) laat zien wie de gegevens van elk land publiceert.

> **Onofficieel.** Dit is een door de community gemaakte integratie. Ze wordt niet gemaakt, onderschreven of ondersteund door waterlevel.ie, the Office of Public Works, the Environment Agency, SEPA, the WSV (PEGELONLINE), IMGW-PIB, Environment and Climate Change Canada, Hub'Eau (Eaufrance), USGS, NOAA, ČHMÚ, the Administration de la gestion de l'eau, the Lithuanian Hydrometeorological Service, SYKE, Rijkswaterstaat, SMHI, the Federal Office for the Environment FOEN, Danmarks Miljøportal, NVE, Natural Resources Wales, Waterinfo.be, the Service public de Wallonie, the Slovenian Environment Agency, ARPA Lombardia, IDEAM; ze leest alleen de open data die zij publiceren. Meld problemen met de integratie via de [issuetracker](https://github.com/macuistin/ha-waterlevels/issues) van deze repository, niet bij hen.

Elk peilstation wordt een **apparaat** in Home Assistant, met al zijn sensoren, overstromingsmeldingen en drempelinstellingen eronder gegroepeerd.

> [!WARNING]
> **Dit is geen overstromingswaarschuwingsdienst.** Metingen kunnen te laat, afwezig of onjuist zijn, en de overstromingsniveaus hier komen van drempels die u zelf instelt (of die uit eerdere gegevens worden voorgesteld), niet van een officiële beoordeling. Gebruik voor overstromingswaarschuwingen de officiële dienst van uw land (gelinkt onder [Ondersteunde stations](docs/countries.md)) en volg het advies van uw lokale overheid.

## Toepassingen

- Ontvang een melding op uw telefoon wanneer de rivier bij uw huis, boerderij of bedrijf een door u gekozen niveau overschrijdt.
- Controleer of een rivier veilig is om te kanoën, te vissen of langs te wandelen voordat u vertrekt.
- Zet rivierstanden naast neerslag uit een weerintegratie om te zien hoe snel een stroomgebied reageert.
- Toon stations op een kaartkaart, of houd de batterij en het signaal van een afgelegen station in de gaten.

## Functies

- Voeg peilstations toe uit meer dan 30 landen, van Ierland en het Verenigd Koninkrijk tot Japan, Brazilië en Nieuw-Zeeland. Nieuwe landen verschijnen zonder update op de kaart
- Vind stations op de kaart, bij u in de buurt of op een willekeurige plek, of voer direct een Iers stationsnummer in
- Detecteert automatisch welke sensoren beschikbaar zijn voor elk station
- Sensoren worden elke 15 minuten opgevraagd waar de bron dat toelaat, waarbij één gedeeld bestand of één gedeeld verzoek voor al uw stations wordt gelezen als de bron dat biedt, om het aantal verzoeken laag te houden
- Voeg tot 10 stations toe, elk wordt een eigen apparaat. Stations die u al had blijven allemaal behouden
- Geen YAML-configuratie nodig
- Installatie, entiteitsnamen en kaarten in 24 talen (alles behalve Engels is machinaal opgesteld en moet door een moedertaalspreker worden nagekeken)

## Documentatie

| Pagina | Lees het voor |
| --- | --- |
| [Entiteiten](docs/entities.md) | Elke sensor, overstromingsmelding en drempelwaarde, en hoe standaarddrempels worden gekozen |
| [Ondersteunde stations](docs/countries.md) | De stations, updatefrequentie, drempels en beperkingen van elk land |
| [Configuratie](docs/configuration.md) | Elk installatieveld en elke optie |
| [Dashboardkaarten](docs/dashboard-cards.md) | De rivierkaart of de lijst met rivieren toevoegen en de volledige peilweergave gebruiken (in het Engels) |
| [Dashboards en automatiseringen](docs/automations.md) | Een dashboardkaart, de blueprint voor overstromingswaarschuwingen en voorbeelden van automatiseringen |
| [Updates, beperkingen en probleemoplossing](docs/troubleshooting.md) | Hoe gegevens worden bijgewerkt, bekende beperkingen en oplossingen voor veelvoorkomende problemen |
| [Gegevens en bronvermelding](docs/attribution.md) | De licentie, bronvermelding en verzoeklimieten van elke aanbieder |

## Installatie

### Via HACS (aanbevolen)

1. Open in Home Assistant **HACS** en zoek naar "Water Levels".
2. Open het en kies **Downloaden**.
3. Start Home Assistant opnieuw op.

Op Home Assistant 2026.11 en later kunt u het ook vinden in de Home Assistant Marketplace.

### Via HACS als aangepaste repository

Gebruik dit als de integratie niet in de HACS-zoekresultaten verschijnt.

1. Open in Home Assistant **HACS → Integraties**
2. Klik op het menu met drie puntjes → **Aangepaste repositories**
3. Voeg `https://github.com/macuistin/ha-waterlevels` toe als **Integratie**
4. Zoek naar "Water Levels" en installeer het
5. Start Home Assistant opnieuw op

### Handmatig

1. Download of kloon deze repository
2. Kopieer de map `custom_components/water_levels/` naar uw HA-map `config/custom_components/`
3. Start Home Assistant opnieuw op

## Configuratie

1. Ga naar **Instellingen → Apparaten & diensten → Integratie toevoegen** en zoek naar **Water Levels**.
2. Sleep de pin of wijzig de straal. Alle landen die de cirkel raakt worden doorzocht.
3. Vink de gewenste stations aan.
4. De integratie detecteert de sensoren van elk station en maakt er een apparaat voor aan.

Om later meer stations toe te voegen, gebruikt u **Station toevoegen** bij het item Water Levels. De drempels stelt u in op de pagina van elk apparaat. [Configuratie](docs/configuration.md) bevat elk installatieveld en elke optie.

## Entiteiten

Elk station heeft Waterstand, Waterstandtrend, Overstromingsniveau, Overstromingsmelding, drie instelbare drempelwaarden, Stationsinformatie, Laatste meting, Leeftijd van gegevens en Gegevens verouderd, plus Afvoer, temperatuur en andere metingen waar het station ze meet. Niet elk station heeft elke sensor, en sommige sensoren staan standaard uit. Zie [Entiteiten](docs/entities.md) voor de volledige lijst.

## Ondersteunde stations

De landen en regio's hieronder leiden naar de pagina [Ondersteunde stations](docs/countries.md), met per land de stations, updatefrequentie, drempels, beperkingen en de officiële overstromingswaarschuwingsdienst.

<img src="docs/flags/ie.svg" alt="" height="14"> [Ierland](docs/countries.md#ireland) · <img src="docs/flags/gb-eng.svg" alt="" height="14"> [Engeland](docs/countries.md#england) · <img src="docs/flags/gb-sct.svg" alt="" height="14"> [Schotland](docs/countries.md#scotland) · <img src="docs/flags/gb-wls.svg" alt="" height="14"> [Wales](docs/countries.md#wales) · <img src="docs/flags/de.svg" alt="" height="14"> [Duitsland](docs/countries.md#germany) · <img src="docs/flags/pl.svg" alt="" height="14"> [Polen](docs/countries.md#poland) · <img src="docs/flags/ca.svg" alt="" height="14"> [Canada](docs/countries.md#canada) · <img src="docs/flags/fr.svg" alt="" height="14"> [Frankrijk](docs/countries.md#france) · <img src="docs/flags/us.svg" alt="" height="14"> [Verenigde Staten](docs/countries.md#united-states) · <img src="docs/flags/cz.svg" alt="" height="14"> [Tsjechië](docs/countries.md#czechia) · <img src="docs/flags/lu.svg" alt="" height="14"> [Luxemburg](docs/countries.md#luxembourg) · <img src="docs/flags/lt.svg" alt="" height="14"> [Litouwen](docs/countries.md#lithuania) · <img src="docs/flags/fi.svg" alt="" height="14"> [Finland](docs/countries.md#finland) · <img src="docs/flags/nl.svg" alt="" height="14"> [Nederland](docs/countries.md#netherlands) · <img src="docs/flags/se.svg" alt="" height="14"> [Zweden](docs/countries.md#sweden) · <img src="docs/flags/ch.svg" alt="" height="14"> [Zwitserland](docs/countries.md#switzerland) · <img src="docs/flags/dk.svg" alt="" height="14"> [Denemarken](docs/countries.md#denmark) · <img src="docs/flags/no.svg" alt="" height="14"> [Noorwegen](docs/countries.md#norway) · <img src="docs/flags/be.svg" alt="" height="14"> [Vlaanderen](docs/countries.md#flanders) · <img src="docs/flags/be.svg" alt="" height="14"> [Wallonië](docs/countries.md#wallonia) · <img src="docs/flags/si.svg" alt="" height="14"> [Slovenië](docs/countries.md#slovenia) · <img src="docs/flags/it.svg" alt="" height="14"> [Lombardije](docs/countries.md#lombardy) · <img src="docs/flags/co.svg" alt="" height="14"> [Colombia](docs/countries.md#colombia)

## Dashboardkaarten

![Rivierkaarten van mini tot wandformaat, met verzonnen rivieren](docs/images/river-card-sizes.png)

De integratie brengt twee kaarten mee: **Water Levels: river** tekent één station en **Water Levels: list of rivers** toont een regel per station. Zo voegt u er een toe:

1. Open een dashboard en selecteer het potlood om het te bewerken.
2. Selecteer **+** en kies op kaart in plaats van op entiteit.
3. Zoek naar "Water Levels" en kies een kaart.
4. Kies uw station en een grootte, van een minitegel tot een tablet aan de muur, en sla op.

**U kunt de grootte van een rivierkaart altijd wijzigen:** bewerk de kaart en kies een andere grootte, zie [de stappen](docs/dashboard-cards.md#resize-a-river-card) (in het Engels).

![De instellingen van een rivierkaart met de negen formaten, met een verzonnen rivier](docs/images/card-size.png)

Tik op een kaart om de volledige peilweergave te openen, met de lijst van al uw stations. Alle instellingen staan op [Dashboardkaarten](docs/dashboard-cards.md) (in het Engels).

## Dashboards en automatiseringen

Een geschiedenisgrafiekkaart, een kant-en-klare blueprint die u waarschuwt als een rivier stijgt, en voorbeelden voor meldingen, stijgende rivieren en offline stations staan in [Dashboards en automatiseringen](docs/automations.md).

[![Open your Home Assistant instance and show the blueprint import dialog with this blueprint pre-filled.](https://my.home-assistant.io/badges/blueprint_import.svg)](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https%3A%2F%2Fgithub.com%2Fmacuistin%2Fha-waterlevels%2Fblob%2Fmain%2Fblueprints%2Fautomation%2Fwater_levels%2Friver_rising.yaml)

## Hoe de gegevens worden bijgewerkt

Elk land wordt zo vaak gelezen als de uitgever toestaat, ten hoogste elke 15 minuten. Als een station niets meer meldt, houden de sensoren hun laatste meting en worden ze als verouderd gemarkeerd. Zie [Hoe de gegevens worden bijgewerkt](docs/troubleshooting.md#how-the-data-is-updated). De meeste stations worden gelezen via de [Water Levels-dienst](docs/service.md), die uw internetadres en de gelezen stations ziet. Een account is niet nodig.

## Bekende beperkingen

Niveaus zijn relatief aan het eigen nulpunt van elk station, en voorgestelde drempels zijn statistieken, geen waarschuwingen. Zie [Bekende beperkingen](docs/troubleshooting.md#known-limitations).

## Probleemoplossing

Vastgelopen waarden, een ontbrekende sensor of een geweigerde API-sleutel: zie [Probleemoplossing](docs/troubleshooting.md#troubleshooting).

## De integratie verwijderen

1. Ga naar **Instellingen → Apparaten & diensten → Water Levels**.
2. Open voor elk station het menu **⋮** en kies **Verwijderen**. Hiermee verdwijnen het apparaat en de entiteiten van het station.
3. Om ook de code te verwijderen, deïnstalleert u **Water Levels** in HACS (of verwijdert u `config/custom_components/water_levels/` bij een handmatige installatie) en start u Home Assistant opnieuw op.

## Gegevens en bronvermelding

Alle metingen komen van openbare diensten van anderen. Deze integratie is onofficieel en gebruikt geen van hun logo's. De licentie, bronvermelding en verzoeklimieten van elke aanbieder staan op de pagina [Gegevens en bronvermelding](docs/attribution.md).

## Wijzigingen

Wat elke release heeft gewijzigd, staat in [CHANGELOG.md](CHANGELOG.md).

## Suggesties

Kent u een bron van rivier- of waterstandsgegevens die we nog niet dekken? [Stel een gegevensbron voor](https://github.com/macuistin/ha-waterlevels/issues/new?template=new-data-source.yml) of [vraag een functie aan](https://github.com/macuistin/ha-waterlevels/issues/new?template=feature-request.yml).

## Steun het project

De integratie is gratis en werkt hetzelfde zonder dit. Als ze nuttig voor u is, kunt u de ontwikkeling steunen via [Buy Me a Coffee](https://buymeacoffee.com/macuistin).

[![Buy Me a Coffee](https://cdn.buymeacoffee.com/buttons/v2/default-yellow.png)](https://buymeacoffee.com/macuistin)
