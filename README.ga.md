<img src="docs/flags/gb.svg" alt="" height="14"> [English](README.md) · <img src="docs/flags/ie.svg" alt="" height="14"> **Gaeilge** · <img src="docs/flags/gb-wls.svg" alt="" height="14"> [Cymraeg](README.cy.md) · <img src="docs/flags/de.svg" alt="" height="14"> [Deutsch](README.de.md) · <img src="docs/flags/es.png" alt="" height="14"> [Español](README.es.md) · <img src="docs/flags/fr.svg" alt="" height="14"> [Français](README.fr.md) · <img src="docs/flags/it.svg" alt="" height="14"> [Italiano](README.it.md) · <img src="docs/flags/nl.svg" alt="" height="14"> [Nederlands](README.nl.md) · <img src="docs/flags/pl.svg" alt="" height="14"> [Polski](README.pl.md) · <img src="docs/flags/cz.svg" alt="" height="14"> [Čeština](README.cs.md) · <img src="docs/flags/se.svg" alt="" height="14"> [Svenska](README.sv.md)

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="custom_components/water_levels/brand/dark_logo.png">
    <img src="custom_components/water_levels/brand/logo.png" alt="Water Levels" height="96">
  </picture>
</p>

# Water Levels do Home Assistant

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

Comhtháthú saincheaptha Home Assistant a léann sonraí fíor-ama ó thomhaiseoirí aibhneacha seirbhísí poiblí 23 tír agus réigiún, ó Éirinn agus ón Ríocht Aontaithe go dtí an Cholóim. Insíonn [Stáisiúin tacaithe](docs/countries.md) cé a fhoilsíonn sonraí gach tíre.

> **Neamhoifigiúil.** Is comhtháthú é seo a rinne an pobal. Ní dhéanann, ní fhormhuiníonn ná ní thacaíonn na heagraíochtaí seo leis: waterlevel.ie, the Office of Public Works, the Environment Agency, SEPA, the WSV (PEGELONLINE), IMGW-PIB, Environment and Climate Change Canada, Hub'Eau (Eaufrance), USGS, NOAA, ČHMÚ, the Administration de la gestion de l'eau, the Lithuanian Hydrometeorological Service, SYKE, Rijkswaterstaat, SMHI, the Federal Office for the Environment FOEN, Danmarks Miljøportal, NVE, Natural Resources Wales, Waterinfo.be, the Service public de Wallonie, the Slovenian Environment Agency, ARPA Lombardia, IDEAM; ní léann sé ach na sonraí oscailte a fhoilsíonn siad. Tuairiscigh fadhbanna leis an gcomhtháthú ar [rianaitheoir saincheisteanna](https://github.com/macuistin/ha-waterlevels/issues) an stórais seo, ní chuig na heagraíochtaí.

Bíonn gach stáisiún tomhais ina **ghléas** i Home Assistant, agus a braiteoirí, a rabhaidh tuilte agus a rialuithe tairsí go léir curtha le chéile faoi.

> [!WARNING]
> **Ní seirbhís rabhaidh tuilte í seo.** D'fhéadfadh léamha a bheith déanach, ar lár nó mícheart, agus ní as measúnú oifigiúil a thagann na céimeanna tuilte anseo ach as tairseacha a shocraíonn tú (nó a mholtar ó shonraí san am atá thart). Le haghaidh rabhaidh tuilte, úsáid seirbhís oifigiúil do thíre (nasctha faoi [Stáisiúin tacaithe](docs/countries.md)) agus lean comhairle d'údaráis áitiúil.

## Cásanna úsáide

- Faigh fógra ar do ghuthán nuair a théann an abhainn in aice le do theach, d'fheirm nó do ghnó thar leibhéal a roghnaíonn tú.
- Seiceáil an bhfuil abhainn sábháilte le paidléail, iascaireacht nó siúl cois uisce sula n-imíonn tú.
- Cuir leibhéil aibhneacha taobh le báisteach ó chomhtháthú aimsire chun a fheiceáil cé chomh tapa is a fhreagraíonn abhantrach.
- Taispeáin stáisiúin ar chárta léarscáile, nó coinnigh súil ar bhaisteoir agus comhartha stáisiúin iargúlta.

## Gnéithe

- Cuir stáisiúin aibhneacha ó 23 tír agus réigiún leis: Éire, Sasana, Albain, an Bhreatain Bheag, an Ghearmáin, an Pholainn, Ceanada, an Fhrainc, Stáit Aontaithe Mheiriceá, an tSeicia, Lucsamburg, an Liotuáin, an Fhionlainn, an Ísiltír, an tSualainn, an Eilvéis, an Danmhairg, an Iorua, Flóndras, an Vallúin, an tSlóivéin, an Lombairdi, an Cholóim. Teastaíonn d'eochair API saor in aisce féin don Iorua agus don Bhreatain Bheag
- Aimsigh stáisiúin in aice le do theach (nó aon áit eile), cuardaigh de réir aibhne (an Bheara, an tSionainn, an Bhóinn, etc.) agus roghnaigh stáisiún, nó cuir uimhir stáisiúin isteach go díreach
- Braitheann sé go huathoibríoch cé na braiteoirí atá ar fáil do gach stáisiún
- Déantar braiteoirí a thaghairm gach 15 nóiméad nuair a cheadaíonn an fhoinse é, ag léamh comhaid nó iarratais amháin roinnte do do stáisiúin go léir nuair a thairgeann an fhoinse é, chun iarratais a choinneáil íseal
- Cuir an oiread stáisiún agus is mian leat leis, bíonn gach ceann ina ghléas dá chuid féin
- Gan aon chumraíocht YAML
- Socrú agus ainmneacha eintiteas i mBéarla, i nGaeilge, i mBreatnais, i nGearmáinis, i bPolainnis, i bhFraincis, i Spáinnis, in Iodáilis, in Ollainnis, i Seicis agus i Sualainnis (is dréachtaí meaisín iad na teangacha seachas an Béarla agus ba cheart do chainteoir líofa iad a athbhreithniú)

## Doiciméadúchán

| Leathanach | Léigh é le haghaidh |
| --- | --- |
| [Eintitis](docs/entities.md) | Gach braiteoir, rabhadh tuilte agus uimhir tairsí, agus conas a roghnaítear tairseacha réamhshocraithe |
| [Stáisiúin tacaithe](docs/countries.md) | Stáisiúin, ráta nuashonraithe, tairseacha agus teorainneacha gach tíre |
| [Cumraíocht](docs/configuration.md) | Gach réimse socraithe agus rogha |
| [Painéil agus uathoibriú](docs/automations.md) | Cárta painéil, an blueprint rabhaidh tuilte agus samplaí uathoibrithe |
| [Nuashonruithe, teorainneacha agus fabhtcheartú](docs/troubleshooting.md) | Conas a nuashonraítear sonraí, teorainneacha ar eolas agus réitigh ar ghnáthfhadhbanna |
| [Sonraí agus ceadú](docs/attribution.md) | Ceadúnas, líne creidmheasa agus teorainneacha iarratas gach soláthraí |

## Suiteáil

### Trí HACS (molta)

1. I Home Assistant, oscail **HACS** agus cuardaigh „Water Levels“.
2. Oscail é agus roghnaigh **Íoslódáil**.
3. Atosaigh Home Assistant.

Ar Home Assistant 2026.11 agus níos déanaí is féidir é a aimsiú freisin i Marketplace Home Assistant.

### Trí HACS mar stóras saincheaptha

Úsáid é seo mura bhfuil an comhtháthú le feiceáil i gcuardach HACS.

1. I Home Assistant, oscail **HACS → Comhtháthaithe**
2. Cliceáil ar an roghchlár trí phonc → **Stórais shaincheaptha**
3. Cuir `https://github.com/macuistin/ha-waterlevels` leis mar **Chomhtháthú**
4. Cuardaigh „Water Levels“ agus suiteáil é
5. Atosaigh Home Assistant

### De láimh

1. Íoslódáil nó clónáil an stór seo
2. Cóipeáil an fillteán `custom_components/water_levels/` isteach i d'eolaire HA `config/custom_components/`
3. Atosaigh Home Assistant

## Cumraíocht

1. Téigh go **Socruithe → Gléasanna agus seirbhísí → Cuir comhtháthú leis** agus cuardaigh **Water Levels**.
2. Roghnaigh **Aimsigh stáisiúin ar an léarscáil** (tarraing an biorán nó athraigh an gathán; cuardaítear gach tír a shroicheann an ciorcal) nó **Roghnaigh tír**.
3. Tic na stáisiúin atá uait. Iarrann an Iorua agus an Bhreatain Bheag d'eochair API saor in aisce féin ar dtús.
4. Braitheann an comhtháthú braiteoirí gach stáisiúin agus cruthaíonn sé gléas dó.

Chun níos mó stáisiún a chur leis ar ball, úsáid **Cuir stáisiún leis** ar iontráil na tíre. Socraítear na tairseacha ar leathanach gach gléis. Tá gach réimse socraithe agus rogha in [Cumraíocht](docs/configuration.md), chomh maith le míniú ar chéimeanna na hÉireann chun brabhsáil de réir aibhne agus uimhir stáisiúin a chur isteach.

## Eintitis

Tá Leibhéal Uisce, Treocht Leibhéal Uisce, Céim Tuile, Rabhadh Tuile, trí uimhir tairsí inchoigeartaithe, Faisnéis Stáisiúin, Léamh Deireanach, Aois Sonraí agus Sonraí Seanchaite ag gach stáisiún, móide Sreabhadh, teocht agus léamha eile nuair a thomhaiseann an tomhaiseoir iad. Níl gach braiteoir ag gach stáisiún, agus tá roinnt braiteoirí díchumasaithe de réir réamhshocraithe. Féach [Eintitis](docs/entities.md) don liosta iomlán.

## Stáisiúin tacaithe

Treoraíonn na tíortha agus na réigiúin thíos chuig an leathanach [Stáisiúin tacaithe](docs/countries.md), a thugann stáisiúin, ráta nuashonraithe, tairseacha, teorainneacha agus seirbhís oifigiúil rabhaidh tuilte gach tíre.

<img src="docs/flags/ie.svg" alt="" height="14"> [Éire](docs/countries.md#ireland) · <img src="docs/flags/gb-eng.svg" alt="" height="14"> [Sasana](docs/countries.md#england) · <img src="docs/flags/gb-sct.svg" alt="" height="14"> [Albain](docs/countries.md#scotland) · <img src="docs/flags/gb-wls.svg" alt="" height="14"> [an Bhreatain Bheag](docs/countries.md#wales) · <img src="docs/flags/de.svg" alt="" height="14"> [an Ghearmáin](docs/countries.md#germany) · <img src="docs/flags/pl.svg" alt="" height="14"> [an Pholainn](docs/countries.md#poland) · <img src="docs/flags/ca.svg" alt="" height="14"> [Ceanada](docs/countries.md#canada) · <img src="docs/flags/fr.svg" alt="" height="14"> [an Fhrainc](docs/countries.md#france) · <img src="docs/flags/us.svg" alt="" height="14"> [Stáit Aontaithe Mheiriceá](docs/countries.md#united-states) · <img src="docs/flags/cz.svg" alt="" height="14"> [an tSeicia](docs/countries.md#czechia) · <img src="docs/flags/lu.svg" alt="" height="14"> [Lucsamburg](docs/countries.md#luxembourg) · <img src="docs/flags/lt.svg" alt="" height="14"> [an Liotuáin](docs/countries.md#lithuania) · <img src="docs/flags/fi.svg" alt="" height="14"> [an Fhionlainn](docs/countries.md#finland) · <img src="docs/flags/nl.svg" alt="" height="14"> [an Ísiltír](docs/countries.md#netherlands) · <img src="docs/flags/se.svg" alt="" height="14"> [an tSualainn](docs/countries.md#sweden) · <img src="docs/flags/ch.svg" alt="" height="14"> [an Eilvéis](docs/countries.md#switzerland) · <img src="docs/flags/dk.svg" alt="" height="14"> [an Danmhairg](docs/countries.md#denmark) · <img src="docs/flags/no.svg" alt="" height="14"> [an Iorua](docs/countries.md#norway) · <img src="docs/flags/be.svg" alt="" height="14"> [Flóndras](docs/countries.md#flanders) · <img src="docs/flags/be.svg" alt="" height="14"> [an Vallúin](docs/countries.md#wallonia) · <img src="docs/flags/si.svg" alt="" height="14"> [an tSlóivéin](docs/countries.md#slovenia) · <img src="docs/flags/it.svg" alt="" height="14"> [an Lombairdi](docs/countries.md#lombardy) · <img src="docs/flags/co.svg" alt="" height="14"> [an Cholóim](docs/countries.md#colombia)

## Painéil agus uathoibriú

Tá cárta graf staire, blueprint réidh a chuireann scéala chugat nuair a ardaíonn abhainn, agus samplaí de rabhaidh, aibhneacha ag ardú agus tomhaiseoirí as líne in [Painéil agus uathoibriú](docs/automations.md).

[![Open your Home Assistant instance and show the blueprint import dialog with this blueprint pre-filled.](https://my.home-assistant.io/badges/blueprint_import.svg)](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https%3A%2F%2Fgithub.com%2Fmacuistin%2Fha-waterlevels%2Fblob%2Fmain%2Fblueprints%2Fautomation%2Fwater_levels%2Friver_rising.yaml)

## Conas a nuashonraítear na sonraí

Léitear gach tír chomh minic is a cheadaíonn a foilsitheoir é, gach 15 nóiméad ar a mhéad. Má stopann tomhaiseoir ag tuairisciú, coinníonn na braiteoirí a léamh deireanach agus cuirtear marc seanchaite orthu. Féach [Conas a nuashonraítear na sonraí](docs/troubleshooting.md#how-the-data-is-updated).

## Teorainneacha ar eolas

Tá leibhéil coibhneasta le sonraí féin gach stáisiúin, agus is staitisticí iad na tairseacha molta, ní rabhaidh. Féach [Teorainneacha ar eolas](docs/troubleshooting.md#known-limitations).

## Fabhtcheartú

Luachanna reoite, braiteoir ar iarraidh nó eochair API diúltaithe: féach [Fabhtcheartú](docs/troubleshooting.md#troubleshooting).

## An comhtháthú a bhaint

1. Téigh go **Socruithe → Gléasanna agus seirbhísí → Water Levels**.
2. Do gach stáisiún, oscail an roghchlár **⋮** agus roghnaigh **Scrios**. Baineann sé seo gléas agus eintitis an stáisiúin.
3. Chun an cód a bhaint freisin, díshuiteáil **Water Levels** i HACS (nó scrios `config/custom_components/water_levels/` i gcás suiteála de láimh), ansin atosaigh Home Assistant.

## Sonraí agus ceadú

Tagann gach léamh ó sheirbhísí poiblí a reáchtálann daoine eile. Tá an comhtháthú seo neamhoifigiúil agus ní úsáideann sé aon cheann dá lógónna. Tá ceadúnas, líne creidmheasa agus teorainneacha iarratas gach soláthraí ar an leathanach [Sonraí agus ceadú](docs/attribution.md).

## Athruithe

Tá an méid a d'athraigh gach eisiúint in [CHANGELOG.md](CHANGELOG.md).

## Moltaí

An bhfuil eolas agat ar fhoinse sonraí aibhneacha nó leibhéal uisce nach gclúdaímid fós? [Mol foinse sonraí](https://github.com/macuistin/ha-waterlevels/issues/new?template=new-data-source.yml) nó [iarr gné](https://github.com/macuistin/ha-waterlevels/issues/new?template=feature-request.yml).

## Tacaigh leis an tionscadal

Tá an comhtháthú saor in aisce agus oibríonn sé mar an gcéanna gan seo. Má bhíonn sé úsáideach duit, is féidir tacú lena fhorbairt trí [Buy Me a Coffee](https://buymeacoffee.com/macuistin).

[![Buy Me a Coffee](https://cdn.buymeacoffee.com/buttons/v2/default-yellow.png)](https://buymeacoffee.com/macuistin)
