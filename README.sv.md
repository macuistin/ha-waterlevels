<img src="docs/flags/gb.svg" alt="" height="14"> [English](README.md) · <img src="docs/flags/de.svg" alt="" height="14"> [Deutsch](README.de.md) · <img src="docs/flags/es.png" alt="" height="14"> [Español](README.es.md) · <img src="docs/flags/fr.svg" alt="" height="14"> [Français](README.fr.md) · <img src="docs/flags/it.svg" alt="" height="14"> [Italiano](README.it.md) · <img src="docs/flags/nl.svg" alt="" height="14"> [Nederlands](README.nl.md) · <img src="docs/flags/pl.svg" alt="" height="14"> [Polski](README.pl.md) · <img src="docs/flags/cz.svg" alt="" height="14"> [Čeština](README.cs.md) · <img src="docs/flags/se.svg" alt="" height="14"> **Svenska**

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="custom_components/water_levels/brand/dark_logo.png">
    <img src="custom_components/water_levels/brand/logo.png" alt="Water Levels" height="96">
  </picture>
</p>

# Water Levels för Home Assistant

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

En anpassad Home Assistant-integration som läser vattenståndsdata i realtid från floder via de offentliga tjänsterna i mer än 30 länder, från Irland och Storbritannien till Japan och Nya Zeeland. I omkring 100 till visar den nivåer i stora floder som en satellit mäter. De är dagar eller veckor gamla. [Stöd för stationer](docs/countries.md#all-countries) visar vem som publicerar varje lands data.

> **Inofficiell.** Det här är en integration byggd av communityn. Den är inte gjord, godkänd eller stödd av waterlevel.ie, the Office of Public Works, the Environment Agency, SEPA, the WSV (PEGELONLINE), IMGW-PIB, Environment and Climate Change Canada, Hub'Eau (Eaufrance), USGS, NOAA, ČHMÚ, the Administration de la gestion de l'eau, the Lithuanian Hydrometeorological Service, SYKE, Rijkswaterstaat, SMHI, the Federal Office for the Environment FOEN, Danmarks Miljøportal, NVE, Natural Resources Wales, Waterinfo.be, the Service public de Wallonie, the Slovenian Environment Agency, ARPA Lombardia, IDEAM; den läser bara de öppna data de publicerar. Rapportera problem med integrationen i det här förrådets [ärendehantering](https://github.com/macuistin/ha-waterlevels/issues), inte till dem.

Varje mätstation blir en **enhet** i Home Assistant, med alla sina sensorer, översvämningslarm och tröskelreglage grupperade under sig.

> [!WARNING]
> **Det här är inte en översvämningsvarningstjänst.** Avläsningar kan vara sena, saknas eller vara fel, och översvämningsnivåerna här kommer från trösklar som du själv anger (eller som föreslås utifrån tidigare data), inte från en officiell bedömning. För översvämningsvarningar, använd ditt lands officiella tjänst (länkad under [Stöd för stationer](docs/countries.md)) och följ råd från din lokala myndighet.

## Användningsområden

- Få en notis i mobilen när älven nära ditt hem, din gård eller ditt företag passerar en nivå du väljer.
- Kolla om en å är säker att paddla, fiska eller promenera längs innan du ger dig av.
- Rita upp vattennivåer bredvid nederbörd från en väderintegration för att se hur snabbt ett avrinningsområde reagerar.
- Visa stationer på ett kartkort, eller håll koll på batteriet och signalen hos en avlägsen station.

## Funktioner

- Lägg till mätstationer från mer än 30 länder, från Irland och Storbritannien till Japan, Brasilien och Nya Zeeland. Nya länder dyker upp på kartan utan uppdatering
- Hitta stationer på kartan, nära ditt hem eller var som helst, eller ange ett irländskt stationsnummer direkt
- Identifierar automatiskt vilka sensorer som finns för varje station
- Sensorerna uppdateras var 15:e minut där källan tillåter det, och en delad fil eller förfrågan läses för alla dina stationer där källan erbjuder det, för att hålla nere antalet anrop
- Lägg till upp till 10 stationer, varje station blir en egen enhet. Stationer du redan har behålls alla
- Ingen YAML-konfiguration behövs
- Inställning, entitetsnamn och kort på 24 språk (alla utom engelska är maskinöversatta utkast som behöver granskas av en modersmålstalare)

## Dokumentation

| Sida | Läs den för |
| --- | --- |
| [Entiteter](docs/entities.md) | Varje sensor, översvämningslarm och tröskelvärde, och hur standardtrösklarna väljs |
| [Stöd för stationer](docs/countries.md) | Varje lands stationer, uppdateringstakt, trösklar och begränsningar |
| [Konfiguration](docs/configuration.md) | Varje inställningsfält och alternativ |
| [Instrumentpanelskort](docs/dashboard-cards.md) | Lägga till flodkortet eller listan över floder och använda den fullständiga vyn (på engelska) |
| [Instrumentpaneler och automationer](docs/automations.md) | Ett instrumentpanelskort, översvämningsvarningens blueprint och automationsexempel |
| [Uppdateringar, begränsningar och felsökning](docs/troubleshooting.md) | Hur data uppdateras, kända begränsningar och lösningar på vanliga problem |
| [Data och källhänvisning](docs/attribution.md) | Varje leverantörs licens, källhänvisning och anropsgränser |

## Installation

### Via HACS (rekommenderas)

1. Öppna **HACS** i Home Assistant och sök efter ”Water Levels”.
2. Öppna den och välj **Ladda ner**.
3. Starta om Home Assistant.

I Home Assistant 2026.11 och senare kan du också hitta den i Home Assistant Marketplace.

### Via HACS som anpassat förråd

Använd detta om integrationen inte visas i HACS-sökningen.

1. Öppna **HACS → Integrationer** i Home Assistant
2. Klicka på trepunktsmenyn → **Anpassade förråd**
3. Lägg till `https://github.com/macuistin/ha-waterlevels` som **Integration**
4. Sök efter ”Water Levels” och installera den
5. Starta om Home Assistant

### Manuellt

1. Ladda ner eller klona det här förrådet
2. Kopiera mappen `custom_components/water_levels/` till din HA-katalog `config/custom_components/`
3. Starta om Home Assistant

## Konfiguration

1. Gå till **Inställningar → Enheter och tjänster → Lägg till integration** och sök efter **Water Levels**.
2. Dra nålen eller ändra radien. Alla länder som cirkeln når genomsöks.
3. Kryssa i de stationer du vill ha.
4. Integrationen identifierar varje stations sensorer och skapar en enhet för den.

För att lägga till fler stationer senare, använd **Lägg till station** på posten Water Levels. Trösklarna ställer du in på varje enhets sida. [Konfiguration](docs/configuration.md) har varje inställningsfält och alternativ.

## Entiteter

Varje station har Vattenstånd, Vattenståndstrend, Översvämningsnivå, Översvämningslarm, tre justerbara tröskelvärden, Stationsinformation, Senaste avläsning, Dataålder och Data inaktuella, plus Flöde, temperatur och andra avläsningar där stationen mäter dem. Inte varje station har varje sensor, och vissa sensorer är avstängda som standard. Se [Entiteter](docs/entities.md) för hela listan.

## Stöd för stationer

Länderna och regionerna nedan leder till sidan [Stöd för stationer](docs/countries.md), som anger varje lands stationer, uppdateringstakt, trösklar, begränsningar och officiella översvämningsvarningstjänst.

<img src="docs/flags/ie.svg" alt="" height="14"> [Irland](docs/countries.md#ireland) · <img src="docs/flags/gb-eng.svg" alt="" height="14"> [England](docs/countries.md#england) · <img src="docs/flags/gb-sct.svg" alt="" height="14"> [Skottland](docs/countries.md#scotland) · <img src="docs/flags/gb-wls.svg" alt="" height="14"> [Wales](docs/countries.md#wales) · <img src="docs/flags/de.svg" alt="" height="14"> [Tyskland](docs/countries.md#germany) · <img src="docs/flags/pl.svg" alt="" height="14"> [Polen](docs/countries.md#poland) · <img src="docs/flags/ca.svg" alt="" height="14"> [Kanada](docs/countries.md#canada) · <img src="docs/flags/fr.svg" alt="" height="14"> [Frankrike](docs/countries.md#france) · <img src="docs/flags/us.svg" alt="" height="14"> [USA](docs/countries.md#united-states) · <img src="docs/flags/cz.svg" alt="" height="14"> [Tjeckien](docs/countries.md#czechia) · <img src="docs/flags/lu.svg" alt="" height="14"> [Luxemburg](docs/countries.md#luxembourg) · <img src="docs/flags/lt.svg" alt="" height="14"> [Litauen](docs/countries.md#lithuania) · <img src="docs/flags/fi.svg" alt="" height="14"> [Finland](docs/countries.md#finland) · <img src="docs/flags/nl.svg" alt="" height="14"> [Nederländerna](docs/countries.md#netherlands) · <img src="docs/flags/se.svg" alt="" height="14"> [Sverige](docs/countries.md#sweden) · <img src="docs/flags/ch.svg" alt="" height="14"> [Schweiz](docs/countries.md#switzerland) · <img src="docs/flags/dk.svg" alt="" height="14"> [Danmark](docs/countries.md#denmark) · <img src="docs/flags/no.svg" alt="" height="14"> [Norge](docs/countries.md#norway) · <img src="docs/flags/be.svg" alt="" height="14"> [Flandern](docs/countries.md#flanders) · <img src="docs/flags/be.svg" alt="" height="14"> [Vallonien](docs/countries.md#wallonia) · <img src="docs/flags/si.svg" alt="" height="14"> [Slovenien](docs/countries.md#slovenia) · <img src="docs/flags/it.svg" alt="" height="14"> [Lombardiet](docs/countries.md#lombardy) · <img src="docs/flags/co.svg" alt="" height="14"> [Colombia](docs/countries.md#colombia)

## Instrumentpanelskort

![Flodkort från minikort till väggstorlek, med påhittade floder](docs/images/river-card-sizes.png)

Integrationen har två egna kort: **Water Levels: river** ritar en station och **Water Levels: list of rivers** visar en rad per station. Så lägger du till ett:

1. Öppna en instrumentpanel och välj pennan för att redigera den.
2. Välj **+** och sedan val efter kort, inte efter entitet.
3. Sök efter "Water Levels" och välj ett kort.
4. Välj din station och en storlek, från ett minikort till en surfplatta på väggen, och spara.

**Du kan när som helst ändra storleken på ett flodkort:** redigera kortet och välj en annan storlek, se [stegen](docs/dashboard-cards.md#resize-a-river-card) (på engelska).

![Inställningarna för ett flodkort med dess nio storlekar, med en påhittad flod](docs/images/card-size.png)

Tryck på ett kort för att öppna den fullständiga vyn med listan över alla dina stationer. Alla inställningar finns på [Instrumentpanelskort](docs/dashboard-cards.md) (på engelska).

## Instrumentpaneler och automationer

Ett historikdiagramkort, en färdig blueprint som varnar dig när en flod stiger och exempel på larm, stigande floder och stationer som är offline finns i [Instrumentpaneler och automationer](docs/automations.md).

[![Open your Home Assistant instance and show the blueprint import dialog with this blueprint pre-filled.](https://my.home-assistant.io/badges/blueprint_import.svg)](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https%3A%2F%2Fgithub.com%2Fmacuistin%2Fha-waterlevels%2Fblob%2Fmain%2Fblueprints%2Fautomation%2Fwater_levels%2Friver_rising.yaml)

## Hur data uppdateras

Varje land läses så ofta som utgivaren tillåter, högst var 15:e minut. Om en station slutar rapportera behåller sensorerna sin senaste avläsning och markeras som inaktuella. Se [Hur data uppdateras](docs/troubleshooting.md#how-the-data-is-updated). De flesta stationer läses genom [tjänsten Water Levels](docs/service.md), som ser din internetadress och de stationer som läses. Inget konto behövs.

## Kända begränsningar

Nivåer är relativa till varje stations eget nollplan, och föreslagna trösklar är statistik, inte varningar. Se [Kända begränsningar](docs/troubleshooting.md#known-limitations).

## Felsökning

Frusna värden, en saknad sensor eller en nekad API-nyckel: se [Felsökning](docs/troubleshooting.md#troubleshooting).

## Ta bort integrationen

1. Gå till **Inställningar → Enheter och tjänster → Water Levels**.
2. Öppna menyn **⋮** för varje station och välj **Ta bort**. Det tar bort stationens enhet och entiteter.
3. För att ta bort koden också, avinstallera **Water Levels** i HACS (eller ta bort `config/custom_components/water_levels/` vid manuell installation) och starta om Home Assistant.

## Data och källhänvisning

Alla avläsningar kommer från offentliga tjänster som drivs av andra. Den här integrationen är inofficiell och använder ingen av deras logotyper. Varje leverantörs licens, källhänvisning och anropsgränser finns på sidan [Data och källhänvisning](docs/attribution.md).

## Ändringar

Vad varje version ändrade finns i [CHANGELOG.md](CHANGELOG.md).

## Förslag

Känner du till en källa för flod- eller vattenståndsdata som vi inte täcker än? [Föreslå en datakälla](https://github.com/macuistin/ha-waterlevels/issues/new?template=new-data-source.yml) eller [begär en funktion](https://github.com/macuistin/ha-waterlevels/issues/new?template=feature-request.yml).

## Stöd projektet

Integrationen är gratis och fungerar likadant utan detta. Om den är till nytta för dig kan du stödja utvecklingen via [Buy Me a Coffee](https://buymeacoffee.com/macuistin).

[![Buy Me a Coffee](https://cdn.buymeacoffee.com/buttons/v2/default-yellow.png)](https://buymeacoffee.com/macuistin)
