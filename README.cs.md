<img src="docs/flags/gb.svg" alt="" height="14"> [English](README.md) · <img src="docs/flags/de.svg" alt="" height="14"> [Deutsch](README.de.md) · <img src="docs/flags/es.png" alt="" height="14"> [Español](README.es.md) · <img src="docs/flags/fr.svg" alt="" height="14"> [Français](README.fr.md) · <img src="docs/flags/it.svg" alt="" height="14"> [Italiano](README.it.md) · <img src="docs/flags/nl.svg" alt="" height="14"> [Nederlands](README.nl.md) · <img src="docs/flags/pl.svg" alt="" height="14"> [Polski](README.pl.md) · <img src="docs/flags/cz.svg" alt="" height="14"> **Čeština** · <img src="docs/flags/se.svg" alt="" height="14"> [Svenska](README.sv.md)

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="custom_components/water_levels/brand/dark_logo.png">
    <img src="custom_components/water_levels/brand/logo.png" alt="Water Levels" height="96">
  </picture>
</p>

# Water Levels pro Home Assistant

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

Vlastní integrace Home Assistantu, která čte data z říčních vodoměrných stanic v reálném čase z veřejných služeb více než 30 zemí, od Irska a Spojeného království po Japonsko a Nový Zéland. V asi 100 dalších ukazuje hladiny velkých řek měřené družicí, které jsou staré dny až týdny. [Podporované stanice](docs/countries.md#all-countries) uvádějí, kdo data jednotlivých zemí zveřejňuje.

> **Neoficiální.** Toto je integrace vytvořená komunitou. Není vytvořena, schválena ani podporována organizacemi waterlevel.ie, the Office of Public Works, the Environment Agency, SEPA, the WSV (PEGELONLINE), IMGW-PIB, Environment and Climate Change Canada, Hub'Eau (Eaufrance), USGS, NOAA, ČHMÚ, the Administration de la gestion de l'eau, the Lithuanian Hydrometeorological Service, SYKE, Rijkswaterstaat, SMHI, the Federal Office for the Environment FOEN, Danmarks Miljøportal, NVE, Natural Resources Wales, Waterinfo.be, the Service public de Wallonie, the Slovenian Environment Agency, ARPA Lombardia, IDEAM; čte pouze otevřená data, která zveřejňují. Problémy s integrací hlaste v [systému hlášení problémů](https://github.com/macuistin/ha-waterlevels/issues) tohoto repozitáře, ne jim.

Každá vodoměrná stanice se v Home Assistantu stane **zařízením** a všechny její senzory, povodňové výstrahy a nastavení prahů jsou seskupeny pod ním.

> [!WARNING]
> **Toto není služba varování před povodněmi.** Naměřené hodnoty mohou být opožděné, chybějící nebo nesprávné a zdejší povodňové stupně vycházejí z prahů, které si nastavíte (nebo které jsou navrženy z dřívějších dat), nikoli z oficiálního hodnocení. Varování před povodněmi hledejte u oficiální služby své země (odkazy v [Podporované stanice](docs/countries.md)) a řiďte se pokyny místních úřadů.

## Využití

- Dostaňte oznámení do telefonu, když řeka u vašeho domu, farmy nebo firmy překročí vámi zvolenou úroveň.
- Před odchodem zkontrolujte, zda je řeka bezpečná pro pádlování, rybaření nebo procházku podél ní.
- Vykreslete hladiny řek vedle srážek z meteorologické integrace a uvidíte, jak rychle reaguje povodí.
- Zobrazte stanice na kartě mapy nebo sledujte baterii a signál vzdálené stanice.

## Funkce

- Přidávejte říční stanice z více než 30 zemí, od Irska a Spojeného království po Japonsko, Brazílii a Nový Zéland. Nové země se na mapě objeví bez aktualizace
- Najděte stanice na mapě, poblíž svého domova nebo kdekoli jinde, nebo zadejte přímo číslo irské stanice
- Automaticky zjistí, které senzory jsou pro každou stanici dostupné
- Senzory se dotazují každých 15 minut, kde to zdroj umožňuje; pokud zdroj nabízí jeden sdílený soubor nebo požadavek pro všechny vaše stanice, čte se ten, aby počet požadavků zůstal nízký
- Přidejte až 10 stanic, každá se stane samostatným zařízením. Stanice, které už máte, zůstanou všechny
- Není potřeba žádná konfigurace v YAML
- Nastavení, názvy entit a karty ve 24 jazycích (vše kromě angličtiny je strojově předpřipravené a vyžaduje kontrolu rodilým mluvčím)

## Dokumentace

| Stránka | Přečtěte si ji kvůli |
| --- | --- |
| [Entity](docs/entities.md) | Každý senzor, povodňová výstraha a číselný práh a jak se volí výchozí prahy |
| [Podporované stanice](docs/countries.md) | Stanice, četnost aktualizací, prahy a omezení každé země |
| [Konfigurace](docs/configuration.md) | Každé pole nastavení a každá volba |
| [Karty dashboardu](docs/dashboard-cards.md) | Jak přidat kartu řeky nebo seznam řek a používat úplné zobrazení (anglicky) |
| [Dashboardy a automatizace](docs/automations.md) | Karta dashboardu, blueprint povodňové výstrahy a příklady automatizací |
| [Aktualizace, omezení a řešení potíží](docs/troubleshooting.md) | Jak se data aktualizují, známá omezení a řešení běžných potíží |
| [Data a uvedení zdroje](docs/attribution.md) | Licence, požadované uvedení zdroje a limity požadavků každého poskytovatele |

## Instalace

### Přes HACS (doporučeno)

1. V Home Assistantu otevřete **HACS** a vyhledejte „Water Levels“.
2. Otevřete ji a vyberte **Stáhnout**.
3. Restartujte Home Assistant.

V Home Assistantu 2026.11 a novějším ji najdete také v Home Assistant Marketplace.

### Přes HACS jako vlastní repozitář

Použijte, pokud se integrace ve vyhledávání HACS nezobrazuje.

1. V Home Assistantu otevřete **HACS → Integrace**
2. Klikněte na nabídku se třemi tečkami → **Vlastní repozitáře**
3. Přidejte `https://github.com/macuistin/ha-waterlevels` jako **Integraci**
4. Vyhledejte „Water Levels“ a nainstalujte ji
5. Restartujte Home Assistant

### Ručně

1. Stáhněte nebo naklonujte tento repozitář
2. Zkopírujte složku `custom_components/water_levels/` do adresáře `config/custom_components/` vašeho HA
3. Restartujte Home Assistant

## Konfigurace

1. Přejděte do **Nastavení → Zařízení a služby → Přidat integraci** a vyhledejte **Water Levels**.
2. Přetáhněte špendlík nebo změňte poloměr. Prohledají se všechny země, kterých se kruh dotýká.
3. Zaškrtněte stanice, které chcete.
4. Integrace zjistí senzory každé stanice a vytvoří pro ni zařízení.

Chcete-li později přidat další stanice, použijte **Přidat stanici** u položky Water Levels. Prahy se nastavují na stránce každého zařízení. [Konfigurace](docs/configuration.md) uvádí každé pole a volbu.

## Entity

Každá stanice má Hladinu vody, Trend hladiny vody, Povodňový stupeň, Povodňovou výstrahu, tři nastavitelné prahy, Informace o stanici, Poslední odečet, Stáří dat a Data zastaralá, dále Průtok, teplotu a další hodnoty, pokud je stanice měří. Ne každá stanice má každý senzor a některé senzory jsou ve výchozím stavu vypnuté. Úplný seznam je v [Entity](docs/entities.md).

## Podporované stanice

Níže uvedené země a regiony vedou na stránku [Podporované stanice](docs/countries.md), která u každé země uvádí stanice, četnost aktualizací, prahy, omezení a oficiální službu varování před povodněmi.

<img src="docs/flags/ie.svg" alt="" height="14"> [Irsko](docs/countries.md#ireland) · <img src="docs/flags/gb-eng.svg" alt="" height="14"> [Anglie](docs/countries.md#england) · <img src="docs/flags/gb-sct.svg" alt="" height="14"> [Skotsko](docs/countries.md#scotland) · <img src="docs/flags/gb-wls.svg" alt="" height="14"> [Wales](docs/countries.md#wales) · <img src="docs/flags/de.svg" alt="" height="14"> [Německo](docs/countries.md#germany) · <img src="docs/flags/pl.svg" alt="" height="14"> [Polsko](docs/countries.md#poland) · <img src="docs/flags/ca.svg" alt="" height="14"> [Kanada](docs/countries.md#canada) · <img src="docs/flags/fr.svg" alt="" height="14"> [Francie](docs/countries.md#france) · <img src="docs/flags/us.svg" alt="" height="14"> [Spojené státy](docs/countries.md#united-states) · <img src="docs/flags/cz.svg" alt="" height="14"> [Česko](docs/countries.md#czechia) · <img src="docs/flags/lu.svg" alt="" height="14"> [Lucembursko](docs/countries.md#luxembourg) · <img src="docs/flags/lt.svg" alt="" height="14"> [Litva](docs/countries.md#lithuania) · <img src="docs/flags/fi.svg" alt="" height="14"> [Finsko](docs/countries.md#finland) · <img src="docs/flags/nl.svg" alt="" height="14"> [Nizozemsko](docs/countries.md#netherlands) · <img src="docs/flags/se.svg" alt="" height="14"> [Švédsko](docs/countries.md#sweden) · <img src="docs/flags/ch.svg" alt="" height="14"> [Švýcarsko](docs/countries.md#switzerland) · <img src="docs/flags/dk.svg" alt="" height="14"> [Dánsko](docs/countries.md#denmark) · <img src="docs/flags/no.svg" alt="" height="14"> [Norsko](docs/countries.md#norway) · <img src="docs/flags/be.svg" alt="" height="14"> [Flandry](docs/countries.md#flanders) · <img src="docs/flags/be.svg" alt="" height="14"> [Valonsko](docs/countries.md#wallonia) · <img src="docs/flags/si.svg" alt="" height="14"> [Slovinsko](docs/countries.md#slovenia) · <img src="docs/flags/it.svg" alt="" height="14"> [Lombardsko](docs/countries.md#lombardy) · <img src="docs/flags/co.svg" alt="" height="14"> [Kolumbie](docs/countries.md#colombia)

## Karty dashboardu

![Karty řek od malé dlaždice po nástěnnou, s vymyšlenými řekami](docs/images/river-card-sizes.png)

Integrace přináší dvě karty: **Water Levels: river** kreslí jednu stanici a **Water Levels: list of rivers** ukazuje řádek pro každou stanici. Kartu přidáte takto:

1. Otevřete dashboard a vyberte tužku, abyste ho mohli upravit.
2. Vyberte **+** a pak výběr podle karty, ne podle entity.
3. Vyhledejte „Water Levels“ a vyberte kartu.
4. Vyberte svou stanici a velikost, od malé dlaždice po tablet na zdi, a uložte.

**Velikost karty řeky můžete kdykoli změnit:** upravte kartu a vyberte jinou velikost, viz [postup](docs/dashboard-cards.md#resize-a-river-card) (anglicky).

![Nastavení karty řeky s devíti velikostmi, s vymyšlenou řekou](docs/images/card-size.png)

Klepnutím na kartu otevřete úplné zobrazení se seznamem všech stanic. Všechna nastavení popisuje stránka [Karty dashboardu](docs/dashboard-cards.md) (anglicky).

## Dashboardy a automatizace

Karta s grafem historie, hotový blueprint, který vás upozorní, když řeka stoupá, a příklady upozornění, stoupajících řek a stanic offline najdete v [Dashboardy a automatizace](docs/automations.md).

[![Open your Home Assistant instance and show the blueprint import dialog with this blueprint pre-filled.](https://my.home-assistant.io/badges/blueprint_import.svg)](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https%3A%2F%2Fgithub.com%2Fmacuistin%2Fha-waterlevels%2Fblob%2Fmain%2Fblueprints%2Fautomation%2Fwater_levels%2Friver_rising.yaml)

## Jak se data aktualizují

Každá země se čte tak často, jak vydavatel dovoluje, nejvýše každých 15 minut. Pokud stanice přestane hlásit, senzory si ponechají poslední hodnotu a označí se jako zastaralé. Viz [Jak se data aktualizují](docs/troubleshooting.md#how-the-data-is-updated). Většina stanic se čte prostřednictvím [služby Water Levels](docs/service.md), která vidí vaši internetovou adresu a čtené stanice. Účet není potřeba.

## Známá omezení

Hladiny se vztahují k vlastní nule každé stanice a navrhované prahy jsou statistiky, nikoli varování. Viz [Známá omezení](docs/troubleshooting.md#known-limitations).

## Řešení potíží

Zamrzlé hodnoty, chybějící senzor nebo odmítnutý klíč API: viz [Řešení potíží](docs/troubleshooting.md#troubleshooting).

## Odebrání integrace

1. Přejděte do **Nastavení → Zařízení a služby → Water Levels**.
2. U každé stanice otevřete nabídku **⋮** a zvolte **Smazat**. Tím se odstraní zařízení a entity stanice.
3. Chcete-li odstranit i kód, odinstalujte **Water Levels** v HACS (nebo při ruční instalaci smažte `config/custom_components/water_levels/`) a restartujte Home Assistant.

## Data a uvedení zdroje

Všechna měření pocházejí z veřejných služeb provozovaných jinými. Tato integrace je neoficiální a nepoužívá žádné jejich logo. Licence, požadované uvedení zdroje a limity požadavků každého poskytovatele jsou na stránce [Data a uvedení zdroje](docs/attribution.md).

## Změny

Co se v každém vydání změnilo, je v [CHANGELOG.md](CHANGELOG.md).

## Návrhy

Znáte zdroj dat o řekách nebo vodních hladinách, který zatím nepokrýváme? [Navrhněte zdroj dat](https://github.com/macuistin/ha-waterlevels/issues/new?template=new-data-source.yml) nebo [požádejte o funkci](https://github.com/macuistin/ha-waterlevels/issues/new?template=feature-request.yml).

## Podpořte projekt

Integrace je zdarma a bez toho funguje stejně. Pokud vám je užitečná, můžete podpořit její vývoj přes [Buy Me a Coffee](https://buymeacoffee.com/macuistin).

[![Buy Me a Coffee](https://cdn.buymeacoffee.com/buttons/v2/default-yellow.png)](https://buymeacoffee.com/macuistin)
