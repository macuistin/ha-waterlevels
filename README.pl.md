<img src="docs/flags/gb.svg" alt="" height="14"> [English](README.md) · <img src="docs/flags/de.svg" alt="" height="14"> [Deutsch](README.de.md) · <img src="docs/flags/es.png" alt="" height="14"> [Español](README.es.md) · <img src="docs/flags/fr.svg" alt="" height="14"> [Français](README.fr.md) · <img src="docs/flags/it.svg" alt="" height="14"> [Italiano](README.it.md) · <img src="docs/flags/nl.svg" alt="" height="14"> [Nederlands](README.nl.md) · <img src="docs/flags/pl.svg" alt="" height="14"> **Polski** · <img src="docs/flags/cz.svg" alt="" height="14"> [Čeština](README.cs.md) · <img src="docs/flags/se.svg" alt="" height="14"> [Svenska](README.sv.md)

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="custom_components/water_levels/brand/dark_logo.png">
    <img src="custom_components/water_levels/brand/logo.png" alt="Water Levels" height="96">
  </picture>
</p>

# Water Levels dla Home Assistant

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

Niestandardowa integracja Home Assistant, która odczytuje dane z rzecznych stacji pomiarowych w czasie rzeczywistym z usług publicznych ponad 30 krajów, od Irlandii i Wielkiej Brytanii po Japonię i Nową Zelandię. W około 100 kolejnych pokazuje poziomy dużych rzek mierzone przez satelitę, sprzed kilku dni lub tygodni. [Obsługiwane stacje](docs/countries.md#all-countries) wskazują, kto publikuje dane każdego kraju.

> **Nieoficjalna.** To integracja stworzona przez społeczność. Nie jest tworzona, popierana ani wspierana przez waterlevel.ie, the Office of Public Works, the Environment Agency, SEPA, the WSV (PEGELONLINE), IMGW-PIB, Environment and Climate Change Canada, Hub'Eau (Eaufrance), USGS, NOAA, ČHMÚ, the Administration de la gestion de l'eau, the Lithuanian Hydrometeorological Service, SYKE, Rijkswaterstaat, SMHI, the Federal Office for the Environment FOEN, Danmarks Miljøportal, NVE, Natural Resources Wales, Waterinfo.be, the Service public de Wallonie, the Slovenian Environment Agency, ARPA Lombardia, IDEAM; odczytuje tylko otwarte dane, które publikują. Problemy z integracją zgłaszaj w [systemie zgłoszeń](https://github.com/macuistin/ha-waterlevels/issues) tego repozytorium, a nie do nich.

Każda stacja pomiarowa staje się w Home Assistant **urządzeniem** z wszystkimi czujnikami, alarmami powodziowymi i regulacją progów zgrupowanymi pod nim.

> [!WARNING]
> **To nie jest usługa ostrzegania przed powodzią.** Odczyty mogą być spóźnione, brakujące lub błędne, a podane tu stany powodziowe wynikają z progów, które ustawiasz (lub które zaproponowano na podstawie dawnych danych), a nie z oficjalnej oceny. Ostrzeżeń przed powodzią szukaj w oficjalnej usłudze swojego kraju (linki w [Obsługiwane stacje](docs/countries.md)) i stosuj się do zaleceń lokalnych władz.

## Zastosowania

- Otrzymaj powiadomienie na telefon, gdy rzeka w pobliżu twojego domu, gospodarstwa lub firmy przekroczy wybrany poziom.
- Sprawdź, czy rzeka jest bezpieczna do wiosłowania, wędkowania lub spaceru, zanim wyruszysz.
- Zestaw poziomy rzek z opadami z integracji pogodowej, aby zobaczyć, jak szybko reaguje zlewnia.
- Pokaż stacje na karcie mapy lub obserwuj baterię i sygnał zdalnej stacji.

## Funkcje

- Dodawaj stacje rzeczne z ponad 30 krajów, od Irlandii i Wielkiej Brytanii po Japonię, Brazylię i Nową Zelandię. Nowe kraje pojawiają się na mapie bez aktualizacji
- Znajdź stacje na mapie, w pobliżu domu lub dowolnego miejsca, albo wpisz bezpośrednio numer irlandzkiej stacji
- Automatycznie wykrywa, które czujniki są dostępne dla każdej stacji
- Czujniki są odpytywane co 15 minut tam, gdzie źródło na to pozwala; gdy źródło to umożliwia, jeden wspólny plik lub zapytanie obsługuje wszystkie twoje stacje, co ogranicza liczbę zapytań
- Dodaj do 10 stacji, każda staje się osobnym urządzeniem. Stacje, które już masz, pozostają wszystkie
- Nie wymaga konfiguracji w YAML
- Konfiguracja, nazwy encji i karty w 24 językach (wszystkie poza angielskim to tłumaczenia maszynowe wymagające sprawdzenia przez osobę władającą językiem)

## Dokumentacja

| Strona | Przeczytaj, aby poznać |
| --- | --- |
| [Encje](docs/entities.md) | Każdy czujnik, alarm powodziowy i próg oraz sposób wyboru progów domyślnych |
| [Obsługiwane stacje](docs/countries.md) | Stacje, częstotliwość aktualizacji, progi i ograniczenia każdego kraju |
| [Konfiguracja](docs/configuration.md) | Każde pole konfiguracji i opcja |
| [Karty pulpitu](docs/dashboard-cards.md) | Dodawanie karty rzeki lub listy rzek i korzystanie z pełnego widoku (po angielsku) |
| [Pulpity i automatyzacje](docs/automations.md) | Karta pulpitu, blueprint ostrzeżeń powodziowych i przykłady automatyzacji |
| [Aktualizacje, ograniczenia i rozwiązywanie problemów](docs/troubleshooting.md) | Jak aktualizowane są dane, znane ograniczenia i rozwiązania typowych problemów |
| [Dane i źródła](docs/attribution.md) | Licencja, wymagane uznanie autorstwa i limity zapytań każdego dostawcy |

## Instalacja

### Przez HACS (zalecane)

1. W Home Assistant otwórz **HACS** i wyszukaj „Water Levels”.
2. Otwórz wpis i wybierz **Pobierz**.
3. Uruchom ponownie Home Assistant.

W Home Assistant 2026.11 i nowszym możesz też znaleźć integrację w Marketplace Home Assistant.

### Przez HACS jako repozytorium niestandardowe

Użyj tego, jeśli integracja nie pojawia się w wyszukiwarce HACS.

1. W Home Assistant otwórz **HACS → Integracje**
2. Kliknij menu z trzema kropkami → **Repozytoria niestandardowe**
3. Dodaj `https://github.com/macuistin/ha-waterlevels` jako **Integrację**
4. Wyszukaj „Water Levels” i zainstaluj
5. Uruchom ponownie Home Assistant

### Ręcznie

1. Pobierz lub sklonuj to repozytorium
2. Skopiuj folder `custom_components/water_levels/` do katalogu `config/custom_components/` w HA
3. Uruchom ponownie Home Assistant

## Konfiguracja

1. Przejdź do **Ustawienia → Urządzenia i usługi → Dodaj integrację** i wyszukaj **Water Levels**.
2. Przeciągnij pinezkę lub zmień promień. Przeszukiwane są wszystkie kraje, do których sięga okrąg.
3. Zaznacz stacje, które chcesz dodać.
4. Integracja wykrywa czujniki każdej stacji i tworzy dla niej urządzenie.

Aby później dodać kolejne stacje, użyj **Dodaj stację** we wpisie Water Levels. Progi ustawia się na stronie każdego urządzenia. [Konfiguracja](docs/configuration.md) zawiera każde pole i opcję.

## Encje

Każda stacja ma Poziom wody, Trend poziomu wody, Stan powodziowy, Alarm powodziowy, trzy regulowane progi, Informacje o stacji, Ostatni odczyt, Wiek danych i Dane nieaktualne, a także Przepływ, temperaturę i inne odczyty, jeśli stacja je mierzy. Nie każda stacja ma każdy czujnik, a niektóre czujniki są domyślnie wyłączone. Pełna lista jest w [Encje](docs/entities.md).

## Obsługiwane stacje

Poniższe kraje i regiony prowadzą do strony [Obsługiwane stacje](docs/countries.md), która podaje dla każdego kraju stacje, częstotliwość aktualizacji, progi, ograniczenia i oficjalną usługę ostrzeżeń powodziowych.

<img src="docs/flags/ie.svg" alt="" height="14"> [Irlandia](docs/countries.md#ireland) · <img src="docs/flags/gb-eng.svg" alt="" height="14"> [Anglia](docs/countries.md#england) · <img src="docs/flags/gb-sct.svg" alt="" height="14"> [Szkocja](docs/countries.md#scotland) · <img src="docs/flags/gb-wls.svg" alt="" height="14"> [Walia](docs/countries.md#wales) · <img src="docs/flags/de.svg" alt="" height="14"> [Niemcy](docs/countries.md#germany) · <img src="docs/flags/pl.svg" alt="" height="14"> [Polska](docs/countries.md#poland) · <img src="docs/flags/ca.svg" alt="" height="14"> [Kanada](docs/countries.md#canada) · <img src="docs/flags/fr.svg" alt="" height="14"> [Francja](docs/countries.md#france) · <img src="docs/flags/us.svg" alt="" height="14"> [Stany Zjednoczone](docs/countries.md#united-states) · <img src="docs/flags/cz.svg" alt="" height="14"> [Czechy](docs/countries.md#czechia) · <img src="docs/flags/lu.svg" alt="" height="14"> [Luksemburg](docs/countries.md#luxembourg) · <img src="docs/flags/lt.svg" alt="" height="14"> [Litwa](docs/countries.md#lithuania) · <img src="docs/flags/fi.svg" alt="" height="14"> [Finlandia](docs/countries.md#finland) · <img src="docs/flags/nl.svg" alt="" height="14"> [Holandia](docs/countries.md#netherlands) · <img src="docs/flags/se.svg" alt="" height="14"> [Szwecja](docs/countries.md#sweden) · <img src="docs/flags/ch.svg" alt="" height="14"> [Szwajcaria](docs/countries.md#switzerland) · <img src="docs/flags/dk.svg" alt="" height="14"> [Dania](docs/countries.md#denmark) · <img src="docs/flags/no.svg" alt="" height="14"> [Norwegia](docs/countries.md#norway) · <img src="docs/flags/be.svg" alt="" height="14"> [Flandria](docs/countries.md#flanders) · <img src="docs/flags/be.svg" alt="" height="14"> [Walonia](docs/countries.md#wallonia) · <img src="docs/flags/si.svg" alt="" height="14"> [Słowenia](docs/countries.md#slovenia) · <img src="docs/flags/it.svg" alt="" height="14"> [Lombardia](docs/countries.md#lombardy) · <img src="docs/flags/co.svg" alt="" height="14"> [Kolumbia](docs/countries.md#colombia)

## Karty pulpitu

![Karty rzek od miniaturowej po ścienną, ze zmyślonymi rzekami](docs/images/river-card-sizes.png)

Integracja zawiera dwie karty: **Water Levels: river** rysuje jedną stację, a **Water Levels: list of rivers** pokazuje po jednym wierszu na stację. Aby dodać kartę:

1. Otwórz pulpit i wybierz ołówek, aby go edytować.
2. Wybierz **+**, a następnie wybór według karty, a nie encji.
3. Wyszukaj „Water Levels” i wybierz kartę.
4. Wybierz swoją stację i rozmiar, od małego kafelka po tablet na ścianie, i zapisz.

**Rozmiar karty rzeki można zmienić w każdej chwili:** edytuj kartę i wybierz inny rozmiar, zobacz [instrukcję](docs/dashboard-cards.md#resize-a-river-card) (po angielsku).

![Ustawienia karty rzeki z dziewięcioma rozmiarami, ze zmyśloną rzeką](docs/images/card-size.png)

Dotknij karty, aby otworzyć pełny widok z listą wszystkich stacji. Wszystkie ustawienia opisuje strona [Karty pulpitu](docs/dashboard-cards.md) (po angielsku).

## Pulpity i automatyzacje

Karta wykresu historii, gotowy blueprint powiadamiający o wzroście poziomu rzeki oraz przykłady alertów, narastających rzek i stacji offline są w [Pulpity i automatyzacje](docs/automations.md).

[![Open your Home Assistant instance and show the blueprint import dialog with this blueprint pre-filled.](https://my.home-assistant.io/badges/blueprint_import.svg)](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https%3A%2F%2Fgithub.com%2Fmacuistin%2Fha-waterlevels%2Fblob%2Fmain%2Fblueprints%2Fautomation%2Fwater_levels%2Friver_rising.yaml)

## Jak aktualizowane są dane

Każdy kraj jest odczytywany tak często, jak pozwala wydawca, co najwyżej co 15 minut. Jeśli stacja przestanie raportować, czujniki zachowują ostatni odczyt i są oznaczane jako nieaktualne. Zobacz [Jak aktualizowane są dane](docs/troubleshooting.md#how-the-data-is-updated). Większość stacji jest odczytywana przez [usługę Water Levels](docs/service.md), która widzi Twój adres internetowy i odczytywane stacje. Konto nie jest potrzebne.

## Znane ograniczenia

Poziomy są względne do własnego zera każdej stacji, a sugerowane progi to statystyki, a nie ostrzeżenia. Zobacz [Znane ograniczenia](docs/troubleshooting.md#known-limitations).

## Rozwiązywanie problemów

Zamrożone wartości, brakujący czujnik lub odrzucony klucz API: zobacz [Rozwiązywanie problemów](docs/troubleshooting.md#troubleshooting).

## Usuwanie integracji

1. Przejdź do **Ustawienia → Urządzenia i usługi → Water Levels**.
2. Dla każdej stacji otwórz menu **⋮** i wybierz **Usuń**. To usuwa urządzenie i encje stacji.
3. Aby usunąć także kod, odinstaluj **Water Levels** w HACS (lub usuń `config/custom_components/water_levels/` przy instalacji ręcznej), a potem uruchom ponownie Home Assistant.

## Dane i źródła

Wszystkie odczyty pochodzą z usług publicznych prowadzonych przez innych. Ta integracja jest nieoficjalna i nie używa żadnego z ich logo. Licencja, wymagane uznanie autorstwa i limity zapytań każdego dostawcy są na stronie [Dane i źródła](docs/attribution.md).

## Zmiany

Zmiany w każdym wydaniu opisano w [CHANGELOG.md](CHANGELOG.md).

## Sugestie

Znasz źródło danych o rzekach lub poziomach wody, którego jeszcze nie obsługujemy? [Zaproponuj źródło danych](https://github.com/macuistin/ha-waterlevels/issues/new?template=new-data-source.yml) lub [zgłoś propozycję funkcji](https://github.com/macuistin/ha-waterlevels/issues/new?template=feature-request.yml).

## Wesprzyj projekt

Integracja jest darmowa i działa tak samo bez wsparcia. Jeśli jest dla ciebie przydatna, możesz wesprzeć jej rozwój przez [Buy Me a Coffee](https://buymeacoffee.com/macuistin).

[![Buy Me a Coffee](https://cdn.buymeacoffee.com/buttons/v2/default-yellow.png)](https://buymeacoffee.com/macuistin)
