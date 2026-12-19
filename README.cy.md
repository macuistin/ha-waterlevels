<img src="docs/flags/gb.svg" alt="" height="14"> [English](README.md) · <img src="docs/flags/ie.svg" alt="" height="14"> [Gaeilge](README.ga.md) · <img src="docs/flags/gb-wls.svg" alt="" height="14"> **Cymraeg** · <img src="docs/flags/de.svg" alt="" height="14"> [Deutsch](README.de.md) · <img src="docs/flags/es.png" alt="" height="14"> [Español](README.es.md) · <img src="docs/flags/fr.svg" alt="" height="14"> [Français](README.fr.md) · <img src="docs/flags/it.svg" alt="" height="14"> [Italiano](README.it.md) · <img src="docs/flags/nl.svg" alt="" height="14"> [Nederlands](README.nl.md) · <img src="docs/flags/pl.svg" alt="" height="14"> [Polski](README.pl.md) · <img src="docs/flags/cz.svg" alt="" height="14"> [Čeština](README.cs.md) · <img src="docs/flags/se.svg" alt="" height="14"> [Svenska](README.sv.md)

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="custom_components/water_levels/brand/dark_logo.png">
    <img src="custom_components/water_levels/brand/logo.png" alt="Water Levels" height="96">
  </picture>
</p>

# Water Levels ar gyfer Home Assistant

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

Integreiddiad Home Assistant personol sy'n darllen data mesuryddion afonydd amser real o wasanaethau cyhoeddus 23 gwlad a rhanbarth, o Iwerddon a'r Deyrnas Unedig i Colombia. Mae [Gorsafoedd â chymorth](docs/countries.md) yn nodi pwy sy'n cyhoeddi data pob gwlad.

> **Answyddogol.** Integreiddiad a adeiladwyd gan y gymuned yw hwn. Nid yw wedi'i wneud, ei gymeradwyo na'i gefnogi gan waterlevel.ie, the Office of Public Works, the Environment Agency, SEPA, the WSV (PEGELONLINE), IMGW-PIB, Environment and Climate Change Canada, Hub'Eau (Eaufrance), USGS, NOAA, ČHMÚ, the Administration de la gestion de l'eau, the Lithuanian Hydrometeorological Service, SYKE, Rijkswaterstaat, SMHI, the Federal Office for the Environment FOEN, Danmarks Miljøportal, NVE, Natural Resources Wales, Waterinfo.be, the Service public de Wallonie, the Slovenian Environment Agency, ARPA Lombardia, IDEAM; dim ond y data agored y maent yn ei gyhoeddi y mae'n ei ddarllen. Rhowch wybod am broblemau gyda'r integreiddiad ar [traciwr materion](https://github.com/macuistin/ha-waterlevels/issues) y storfa hon, nid iddynt hwy.

Mae pob gorsaf fesur yn dod yn **ddyfais** yn Home Assistant, gyda'i holl synwyryddion, rhybuddion llifogydd a rheolyddion trothwy wedi'u grwpio oddi tani.

> [!WARNING]
> **Nid gwasanaeth rhybuddio llifogydd yw hwn.** Gall darlleniadau fod yn hwyr, ar goll neu'n anghywir, ac mae'r lefelau llifogydd yma'n dod o drothwyon rydych chi'n eu gosod (neu rai a awgrymir o ddata'r gorffennol), nid o asesiad swyddogol. Ar gyfer rhybuddion llifogydd, defnyddiwch wasanaeth swyddogol eich gwlad (dolen o dan [Gorsafoedd â chymorth](docs/countries.md)) a dilynwch gyngor eich awdurdod lleol.

## Achosion defnydd

- Cael hysbysiad ar eich ffôn pan fydd yr afon ger eich cartref, eich fferm neu'ch busnes yn mynd heibio lefel a ddewiswch.
- Gwirio a yw afon yn ddiogel i badlo, pysgota neu gerdded wrth ei hymyl cyn i chi fynd.
- Dangos lefelau afonydd ochr yn ochr â glawiad o integreiddiad tywydd i weld pa mor gyflym y mae dalgylch yn ymateb.
- Dangos gorsafoedd ar gerdyn map, neu wylio batri a signal gorsaf bell.

## Nodweddion

- Ychwanegu gorsafoedd afon o 23 gwlad a rhanbarth: Iwerddon, Lloegr, Yr Alban, Cymru, Yr Almaen, Gwlad Pwyl, Canada, Ffrainc, Unol Daleithiau, Tsiecia, Lwcsembwrg, Lithwania, Y Ffindir, Yr Iseldiroedd, Sweden, y Swistir, Denmarc, Norwy, Fflandrys, Walonia, Slofenia, Lombardia, Colombia. Mae Norwy a Chymru angen eich allwedd API rhad ac am ddim eich hun
- Dod o hyd i orsafoedd ger eich cartref (neu unrhyw leoliad), chwilio yn ôl afon (Barrow, Shannon, Boyne, ac ati) yna dewis gorsaf, neu roi rhif gorsaf yn uniongyrchol
- Canfod yn awtomatig pa synwyryddion sydd ar gael ar gyfer pob gorsaf
- Mae synwyryddion yn pleidleisio bob 15 munud lle mae'r ffynhonnell yn caniatáu, gan ddarllen un ffeil neu gais a rennir ar gyfer eich holl orsafoedd lle mae'r ffynhonnell yn cynnig hynny, i gadw ceisiadau'n isel
- Ychwanegu cymaint o orsafoedd ag y dymunwch, mae pob un yn dod yn ddyfais ei hun
- Dim cyfluniad YAML
- Gosod a henwau endidau yn Saesneg, Gwyddeleg, Cymraeg, Almaeneg, Pwyleg, Ffrangeg, Sbaeneg, Eidaleg, Iseldireg, Tsieceg a Swedeg (mae pob un ac eithrio Saesneg wedi'i drafftio gan beiriant ac mae angen i siaradwr rhugl eu hadolygu)

## Dogfennaeth

| Tudalen | Darllenwch hi ar gyfer |
| --- | --- |
| [Endidau](docs/entities.md) | Pob synhwyrydd, rhybudd llifogydd a rhif trothwy, a sut mae trothwyon rhagosodedig yn cael eu dewis |
| [Gorsafoedd â chymorth](docs/countries.md) | Gorsafoedd, cyfradd diweddaru, trothwyon a therfynau pob gwlad |
| [Cyfluniad](docs/configuration.md) | Pob maes gosod a dewis |
| [Dangosfyrddau ac awtomeiddio](docs/automations.md) | Cerdyn dangosfwrdd, y blueprint rhybudd llifogydd ac enghreifftiau awtomeiddio |
| [Diweddariadau, cyfyngiadau a datrys problemau](docs/troubleshooting.md) | Sut mae data'n cael ei ddiweddaru, cyfyngiadau hysbys ac atebion i broblemau cyffredin |
| [Data ac priodoli](docs/attribution.md) | Trwydded, llinell glod a therfynau ceisiadau pob darparwr |

## Gosod

### Trwy HACS (argymhellir)

1. Yn Home Assistant, agorwch **HACS** a chwiliwch am „Water Levels“.
2. Agorwch ef a dewiswch **Lawrlwytho**.
3. Ailgychwynnwch Home Assistant.

Ar Home Assistant 2026.11 ac ar ôl hynny gallwch hefyd ddod o hyd iddo ym Marchnad Home Assistant.

### Trwy HACS fel storfa wedi'i haddasu

Defnyddiwch hyn os nad yw'r integreiddiad yn ymddangos yn chwiliad HACS.

1. Yn Home Assistant, agorwch **HACS → Integreiddiadau**
2. Cliciwch ar y ddewislen tri dot → **Storfeydd wedi'u haddasu**
3. Ychwanegwch `https://github.com/macuistin/ha-waterlevels` fel **Integreiddiad**
4. Chwiliwch am „Water Levels“ a'i osod
5. Ailgychwynnwch Home Assistant

### â llaw

1. Lawrlwythwch neu clonio'r storfa hon
2. Copïwch y ffolder `custom_components/water_levels/` i'ch cyfeiriadur HA `config/custom_components/`
3. Ailgychwynnwch Home Assistant

## Cyfluniad

1. Ewch i **Gosodiadau → Dyfeisiau a gwasanaethau → Ychwanegu integreiddiad** a chwiliwch am **Water Levels**.
2. Dewiswch **Dod o hyd i orsafoedd ar y map** (llusgwch y pin neu newidiwch y radiws; chwilir pob gwlad y mae'r cylch yn ei chyrraedd) neu **Dewis gwlad**.
3. Ticiwch y gorsafoedd rydych eu heisiau. Mae Norwy a Chymru yn gofyn am eich allwedd API rhad ac am ddim eich hun yn gyntaf.
4. Mae'r integreiddiad yn canfod synwyryddion pob gorsaf ac yn creu dyfais ar ei chyfer.

I ychwanegu mwy o orsafoedd yn nes ymlaen, defnyddiwch **Ychwanegu gorsaf** ar gofnod y wlad. Gosodir y trothwyon ar dudalen pob dyfais. Mae [Cyfluniad](docs/configuration.md) yn rhestru pob maes gosod a dewis, ac yn egluro sut mae camau Iwerddon i bori yn ôl afon a rhoi rhif gorsaf yn gweithio.

## Endidau

Mae gan bob gorsaf Lefel Dŵr, Tuedd Lefel Dŵr, Cam Llifogydd, Rhybudd Llifogydd, tri rhif trothwy addasadwy, Gwybodaeth Gorsaf, Darlleniad Olaf, Oed Data a Data Hen, ynghyd â Llif, tymheredd a darlleniadau eraill lle mae'r mesurydd yn eu mesur. Nid oes gan bob gorsaf bob synhwyrydd, ac mae rhai synwyryddion wedi'u hanalluogi yn ddiofyn. Gweler [Endidau](docs/entities.md) am y rhestr lawn.

## Gorsafoedd â chymorth

Mae'r gwledydd a'r rhanbarthau isod yn arwain at y dudalen [Gorsafoedd â chymorth](docs/countries.md), sy'n rhoi gorsafoedd, cyfradd diweddaru, trothwyon, terfynau a gwasanaeth rhybuddio llifogydd swyddogol pob gwlad.

<img src="docs/flags/ie.svg" alt="" height="14"> [Iwerddon](docs/countries.md#ireland) · <img src="docs/flags/gb-eng.svg" alt="" height="14"> [Lloegr](docs/countries.md#england) · <img src="docs/flags/gb-sct.svg" alt="" height="14"> [Yr Alban](docs/countries.md#scotland) · <img src="docs/flags/gb-wls.svg" alt="" height="14"> [Cymru](docs/countries.md#wales) · <img src="docs/flags/de.svg" alt="" height="14"> [Yr Almaen](docs/countries.md#germany) · <img src="docs/flags/pl.svg" alt="" height="14"> [Gwlad Pwyl](docs/countries.md#poland) · <img src="docs/flags/ca.svg" alt="" height="14"> [Canada](docs/countries.md#canada) · <img src="docs/flags/fr.svg" alt="" height="14"> [Ffrainc](docs/countries.md#france) · <img src="docs/flags/us.svg" alt="" height="14"> [Unol Daleithiau](docs/countries.md#united-states) · <img src="docs/flags/cz.svg" alt="" height="14"> [Tsiecia](docs/countries.md#czechia) · <img src="docs/flags/lu.svg" alt="" height="14"> [Lwcsembwrg](docs/countries.md#luxembourg) · <img src="docs/flags/lt.svg" alt="" height="14"> [Lithwania](docs/countries.md#lithuania) · <img src="docs/flags/fi.svg" alt="" height="14"> [Y Ffindir](docs/countries.md#finland) · <img src="docs/flags/nl.svg" alt="" height="14"> [Yr Iseldiroedd](docs/countries.md#netherlands) · <img src="docs/flags/se.svg" alt="" height="14"> [Sweden](docs/countries.md#sweden) · <img src="docs/flags/ch.svg" alt="" height="14"> [y Swistir](docs/countries.md#switzerland) · <img src="docs/flags/dk.svg" alt="" height="14"> [Denmarc](docs/countries.md#denmark) · <img src="docs/flags/no.svg" alt="" height="14"> [Norwy](docs/countries.md#norway) · <img src="docs/flags/be.svg" alt="" height="14"> [Fflandrys](docs/countries.md#flanders) · <img src="docs/flags/be.svg" alt="" height="14"> [Walonia](docs/countries.md#wallonia) · <img src="docs/flags/si.svg" alt="" height="14"> [Slofenia](docs/countries.md#slovenia) · <img src="docs/flags/it.svg" alt="" height="14"> [Lombardia](docs/countries.md#lombardy) · <img src="docs/flags/co.svg" alt="" height="14"> [Colombia](docs/countries.md#colombia)

## Dangosfyrddau ac awtomeiddio

Mae cerdyn graff hanes, blueprint parod sy'n eich hysbysu pan fydd afon yn codi, ac enghreifftiau o rybuddion, afonydd sy'n codi a mesuryddion all-lein yn [Dangosfyrddau ac awtomeiddio](docs/automations.md).

[![Open your Home Assistant instance and show the blueprint import dialog with this blueprint pre-filled.](https://my.home-assistant.io/badges/blueprint_import.svg)](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https%3A%2F%2Fgithub.com%2Fmacuistin%2Fha-waterlevels%2Fblob%2Fmain%2Fblueprints%2Fautomation%2Fwater_levels%2Friver_rising.yaml)

## Sut mae'r data'n cael ei ddiweddaru

Darllenir pob gwlad mor aml ag y mae ei chyhoeddwr yn caniatáu, bob 15 munud ar y mwyaf. Os bydd mesurydd yn peidio ag adrodd, mae'r synwyryddion yn cadw eu darlleniad olaf ac yn cael eu nodi fel hen. Gweler [Sut mae'r data'n cael ei ddiweddaru](docs/troubleshooting.md#how-the-data-is-updated).

## Cyfyngiadau hysbys

Mae lefelau'n gymharol â datwm pob gorsaf ei hun, ac ystadegau yw trothwyon a awgrymir, nid rhybuddion. Gweler [Cyfyngiadau hysbys](docs/troubleshooting.md#known-limitations).

## Datrys problemau

Gwerthoedd wedi rhewi, synhwyrydd ar goll neu allwedd API wedi'i gwrthod: gweler [Datrys problemau](docs/troubleshooting.md#troubleshooting).

## Dileu'r integreiddiad

1. Ewch i **Gosodiadau → Dyfeisiau a gwasanaethau → Water Levels**.
2. Ar gyfer pob gorsaf, agorwch y ddewislen **⋮** a dewiswch **Dileu**. Mae hyn yn dileu dyfais ac endidau'r orsaf.
3. I ddileu'r cod hefyd, dadosodwch **Water Levels** yn HACS (neu dilëwch `config/custom_components/water_levels/` ar gyfer gosodiad â llaw), yna ailgychwynnwch Home Assistant.

## Data ac priodoli

Daw pob darlleniad o wasanaethau cyhoeddus a redir gan eraill. Mae'r integreiddiad hwn yn answyddogol ac nid yw'n defnyddio unrhyw un o'u logos. Mae trwydded, llinell glod a therfynau ceisiadau pob darparwr ar y dudalen [Data ac priodoli](docs/attribution.md).

## Newidiadau

Mae'r hyn a newidiodd pob fersiwn yn [CHANGELOG.md](CHANGELOG.md).

## Awgrymiadau

Ydych chi'n gwybod am ffynhonnell data afonydd neu lefelau dŵr nad ydym yn ei chynnwys eto? [Awgrymu ffynhonnell data](https://github.com/macuistin/ha-waterlevels/issues/new?template=new-data-source.yml) neu [gofyn am nodwedd](https://github.com/macuistin/ha-waterlevels/issues/new?template=feature-request.yml).

## Cefnogi'r prosiect

Mae'r integreiddiad yn rhad ac am ddim ac yn gweithio'r un fath hebddo. Os yw'n ddefnyddiol i chi, gallwch gefnogi ei ddatblygiad trwy [Buy Me a Coffee](https://buymeacoffee.com/macuistin).

[![Buy Me a Coffee](https://cdn.buymeacoffee.com/buttons/v2/default-yellow.png)](https://buymeacoffee.com/macuistin)
