<img src="docs/flags/gb.svg" alt="" height="14"> [English](README.md) · <img src="docs/flags/de.svg" alt="" height="14"> **Deutsch** · <img src="docs/flags/es.png" alt="" height="14"> [Español](README.es.md) · <img src="docs/flags/fr.svg" alt="" height="14"> [Français](README.fr.md) · <img src="docs/flags/it.svg" alt="" height="14"> [Italiano](README.it.md) · <img src="docs/flags/nl.svg" alt="" height="14"> [Nederlands](README.nl.md) · <img src="docs/flags/pl.svg" alt="" height="14"> [Polski](README.pl.md) · <img src="docs/flags/cz.svg" alt="" height="14"> [Čeština](README.cs.md) · <img src="docs/flags/se.svg" alt="" height="14"> [Svenska](README.sv.md)

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="custom_components/water_levels/brand/dark_logo.png">
    <img src="custom_components/water_levels/brand/logo.png" alt="Water Levels" height="96">
  </picture>
</p>

# Water Levels für Home Assistant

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

Eine Home-Assistant-Integration, die Echtzeit-Pegeldaten von Flüssen aus den öffentlichen Diensten von mehr als 30 Ländern liest, von Irland und dem Vereinigten Königreich bis Japan und Neuseeland. In rund 100 weiteren zeigt sie die Pegel großer Flüsse, die ein Satellit misst. Diese sind Tage oder Wochen alt. [Unterstützte Stationen](docs/countries.md#all-countries) nennt, wer die Daten jedes Landes veröffentlicht.

> **Inoffiziell.** Dies ist eine von der Community entwickelte Integration. Sie wird nicht erstellt, unterstützt oder empfohlen von waterlevel.ie, the Office of Public Works, the Environment Agency, SEPA, the WSV (PEGELONLINE), IMGW-PIB, Environment and Climate Change Canada, Hub'Eau (Eaufrance), USGS, NOAA, ČHMÚ, the Administration de la gestion de l'eau, the Lithuanian Hydrometeorological Service, SYKE, Rijkswaterstaat, SMHI, the Federal Office for the Environment FOEN, Danmarks Miljøportal, NVE, Natural Resources Wales, Waterinfo.be, the Service public de Wallonie, the Slovenian Environment Agency, ARPA Lombardia, IDEAM; sie liest nur die offenen Daten, die diese Stellen veröffentlichen. Melden Sie Probleme mit der Integration im [Issue-Tracker](https://github.com/macuistin/ha-waterlevels/issues) dieses Repositorys, nicht bei ihnen.

Jede Pegelstation wird in Home Assistant zu einem **Gerät**, dem alle Sensoren, Hochwasseralarme und Schwellenwert-Einstellungen untergeordnet sind.

> [!WARNING]
> **Dies ist kein Hochwasserwarndienst.** Messwerte können verspätet, lückenhaft oder falsch sein, und die Hochwasserstufen hier beruhen auf Schwellenwerten, die Sie selbst festlegen (oder die aus früheren Daten vorgeschlagen werden), nicht auf einer amtlichen Bewertung. Nutzen Sie für Hochwasserwarnungen den offiziellen Dienst Ihres Landes (verlinkt unter [Unterstützte Stationen](docs/countries.md)) und folgen Sie den Hinweisen Ihrer örtlichen Behörde.

## Anwendungsfälle

- Erhalten Sie eine Push-Benachrichtigung, wenn der Fluss in der Nähe Ihres Hauses, Ihres Hofs oder Ihres Betriebs einen von Ihnen gewählten Pegel überschreitet.
- Prüfen Sie vor dem Aufbruch, ob ein Fluss zum Paddeln, Angeln oder Spazierengehen sicher ist.
- Stellen Sie Flusspegel neben Niederschlag aus einer Wetter-Integration dar, um zu sehen, wie schnell ein Einzugsgebiet reagiert.
- Zeigen Sie Pegel auf einer Kartenkarte an oder überwachen Sie Batterie und Signal eines entfernten Pegels.

## Funktionen

- Flusspegel in mehr als 30 Ländern hinzufügen, von Irland und dem Vereinigten Königreich bis Japan, Brasilien und Neuseeland. Neue Länder erscheinen ohne Update auf der Karte
- Stationen auf der Karte finden, in der Nähe Ihres Zuhauses oder eines beliebigen Ortes, oder eine irische Stationsnummer direkt eingeben
- Erkennt automatisch, welche Sensoren für jede Station verfügbar sind
- Die Sensoren werden alle 15 Minuten abgefragt, wo die Quelle es erlaubt; wo möglich wird eine gemeinsame Datei oder Anfrage für alle Ihre Stationen gelesen, damit die Zahl der Anfragen niedrig bleibt
- Bis zu 10 Stationen hinzufügen, jede wird zu einem eigenen Gerät. Stationen, die Sie schon hatten, bleiben alle erhalten
- Keine YAML-Konfiguration nötig
- Einrichtung, Entitätsnamen und Dashboard-Karten in 24 Sprachen (alle außer Englisch sind maschinell vorübersetzt und müssen von Muttersprachlern geprüft werden)

## Dokumentation

| Seite | Zum Nachlesen |
| --- | --- |
| [Entitäten](docs/entities.md) | Jeder Sensor, Hochwasseralarm und Schwellenwert, und wie Standard-Schwellenwerte gewählt werden |
| [Unterstützte Stationen](docs/countries.md) | Stationen, Aktualisierungsrate, Schwellenwerte und Grenzen jedes Landes |
| [Konfiguration](docs/configuration.md) | Jedes Einrichtungsfeld und jede Option |
| [Dashboard-Karten](docs/dashboard-cards.md) | Fluss-Karte und Flussliste hinzufügen und die vollständige Pegelansicht nutzen (auf Englisch) |
| [Dashboards und Automatisierungen](docs/automations.md) | Eine Dashboard-Karte, der Hochwasserwarnungs-Blueprint und Automatisierungsbeispiele |
| [Aktualisierungen, Einschränkungen und Fehlerbehebung](docs/troubleshooting.md) | Wie Daten aktualisiert werden, bekannte Einschränkungen und Lösungen für häufige Probleme |
| [Daten & Quellenangaben](docs/attribution.md) | Lizenz, Quellenangabe und Anfragelimits jedes Anbieters |

## Installation

### Über HACS (empfohlen)

1. Öffnen Sie in Home Assistant **HACS** und suchen Sie nach „Water Levels“.
2. Öffnen Sie den Eintrag und wählen Sie **Herunterladen**.
3. Starten Sie Home Assistant neu.

Ab Home Assistant 2026.11 finden Sie die Integration auch im Home-Assistant-Marketplace.

### Über HACS als benutzerdefiniertes Repository

Verwenden Sie dies, wenn die Integration nicht in der HACS-Suche erscheint.

1. Öffnen Sie in Home Assistant **HACS → Integrationen**
2. Klicken Sie auf das Drei-Punkte-Menü → **Benutzerdefinierte Repositories**
3. Fügen Sie `https://github.com/macuistin/ha-waterlevels` als **Integration** hinzu
4. Suchen Sie nach „Water Levels“ und installieren Sie es
5. Starten Sie Home Assistant neu

### Manuell

1. Laden Sie dieses Repository herunter oder klonen Sie es
2. Kopieren Sie den Ordner `custom_components/water_levels/` in Ihr HA-Verzeichnis `config/custom_components/`
3. Starten Sie Home Assistant neu

## Konfiguration

1. Gehen Sie zu **Einstellungen → Geräte & Dienste → Integration hinzufügen** und suchen Sie nach **Water Levels**.
2. Ziehen Sie den Pin oder ändern Sie den Radius. Es werden alle Länder durchsucht, die der Kreis berührt.
3. Haken Sie die gewünschten Stationen an.
4. Die Integration erkennt die Sensoren jeder Station und legt dafür ein Gerät an.

Um später weitere Stationen hinzuzufügen, nutzen Sie **Station hinzufügen** im Eintrag Water Levels. Die Schwellenwerte stellen Sie auf der Seite jedes Geräts ein. [Konfiguration](docs/configuration.md) listet jedes Einrichtungsfeld und jede Option auf.

## Entitäten

Jede Station hat Wasserstand, Wasserstandstrend, Hochwasserstufe, Hochwasseralarm, drei einstellbare Schwellenwerte, Stationsinformationen, Letzte Messung, Datenalter und Daten veraltet, dazu Abfluss, Temperatur und weitere Messwerte, wo der Pegel sie misst. Nicht jede Station hat jeden Sensor, und einige Sensoren sind standardmäßig deaktiviert. Die vollständige Liste steht unter [Entitäten](docs/entities.md).

## Unterstützte Stationen

Die Länder und Regionen unten führen zur Seite [Unterstützte Stationen](docs/countries.md) mit Stationen, Aktualisierungsrate, Schwellenwerten, Grenzen und dem offiziellen Hochwasserwarndienst jedes Landes.

<img src="docs/flags/ie.svg" alt="" height="14"> [Irland](docs/countries.md#ireland) · <img src="docs/flags/gb-eng.svg" alt="" height="14"> [England](docs/countries.md#england) · <img src="docs/flags/gb-sct.svg" alt="" height="14"> [Schottland](docs/countries.md#scotland) · <img src="docs/flags/gb-wls.svg" alt="" height="14"> [Wales](docs/countries.md#wales) · <img src="docs/flags/de.svg" alt="" height="14"> [Deutschland](docs/countries.md#germany) · <img src="docs/flags/pl.svg" alt="" height="14"> [Polen](docs/countries.md#poland) · <img src="docs/flags/ca.svg" alt="" height="14"> [Kanada](docs/countries.md#canada) · <img src="docs/flags/fr.svg" alt="" height="14"> [Frankreich](docs/countries.md#france) · <img src="docs/flags/us.svg" alt="" height="14"> [USA](docs/countries.md#united-states) · <img src="docs/flags/cz.svg" alt="" height="14"> [Tschechien](docs/countries.md#czechia) · <img src="docs/flags/lu.svg" alt="" height="14"> [Luxemburg](docs/countries.md#luxembourg) · <img src="docs/flags/lt.svg" alt="" height="14"> [Litauen](docs/countries.md#lithuania) · <img src="docs/flags/fi.svg" alt="" height="14"> [Finnland](docs/countries.md#finland) · <img src="docs/flags/nl.svg" alt="" height="14"> [Niederlande](docs/countries.md#netherlands) · <img src="docs/flags/se.svg" alt="" height="14"> [Schweden](docs/countries.md#sweden) · <img src="docs/flags/ch.svg" alt="" height="14"> [Schweiz](docs/countries.md#switzerland) · <img src="docs/flags/dk.svg" alt="" height="14"> [Dänemark](docs/countries.md#denmark) · <img src="docs/flags/no.svg" alt="" height="14"> [Norwegen](docs/countries.md#norway) · <img src="docs/flags/be.svg" alt="" height="14"> [Flandern](docs/countries.md#flanders) · <img src="docs/flags/be.svg" alt="" height="14"> [Wallonien](docs/countries.md#wallonia) · <img src="docs/flags/si.svg" alt="" height="14"> [Slowenien](docs/countries.md#slovenia) · <img src="docs/flags/it.svg" alt="" height="14"> [Lombardei](docs/countries.md#lombardy) · <img src="docs/flags/co.svg" alt="" height="14"> [Kolumbien](docs/countries.md#colombia)

## Dashboard-Karten

![Fluss-Karten von der Mini-Kachel bis zur Wandgröße, mit erfundenen Flüssen](docs/images/river-card-sizes.png)

Die Integration bringt zwei Karten mit: **Water Levels: river** zeichnet eine Station, **Water Levels: list of rivers** zeigt eine Zeile je Station. So fügen Sie eine hinzu:

1. Öffnen Sie ein Dashboard und wählen Sie den Stift, um es zu bearbeiten.
2. Wählen Sie **+** und dann die Auswahl nach Karte statt nach Entität.
3. Suchen Sie nach „Water Levels“ und wählen Sie eine Karte.
4. Wählen Sie Ihre Station und eine Größe, von der Mini-Kachel bis zum Tablet an der Wand, und speichern Sie.

**Die Größe einer Fluss-Karte können Sie jederzeit ändern:** Bearbeiten Sie die Karte und wählen Sie eine andere Größe, siehe [Anleitung](docs/dashboard-cards.md#resize-a-river-card) (auf Englisch).

![Die Einstellungen einer Fluss-Karte mit ihren neun Größen, mit einem erfundenen Fluss](docs/images/card-size.png)

Tippen Sie auf eine Karte, um die vollständige Pegelansicht mit allen Stationen zu öffnen. Alle Einstellungen stehen auf der Seite [Dashboard-Karten](docs/dashboard-cards.md) (auf Englisch).

## Dashboards und Automatisierungen

Eine Verlaufsdiagramm-Karte, ein fertiger Blueprint, der Sie benachrichtigt, wenn ein Fluss steigt, und Beispiele für Alarme, steigende Flüsse und Pegel ohne Verbindung finden Sie unter [Dashboards und Automatisierungen](docs/automations.md).

[![Open your Home Assistant instance and show the blueprint import dialog with this blueprint pre-filled.](https://my.home-assistant.io/badges/blueprint_import.svg)](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https%3A%2F%2Fgithub.com%2Fmacuistin%2Fha-waterlevels%2Fblob%2Fmain%2Fblueprints%2Fautomation%2Fwater_levels%2Friver_rising.yaml)

## Wie die Daten aktualisiert werden

Jedes Land wird so oft gelesen, wie der Anbieter es erlaubt, höchstens alle 15 Minuten. Meldet ein Pegel nichts mehr, behalten die Sensoren ihre letzte Messung und werden als veraltet markiert. Siehe [Wie die Daten aktualisiert werden](docs/troubleshooting.md#how-the-data-is-updated). Die meisten Stationen werden über den [Water-Levels-Dienst](docs/service.md) gelesen, der Ihre Internetadresse und die gelesenen Stationen sieht. Ein Konto ist nicht nötig.

## Bekannte Einschränkungen

Pegelstände beziehen sich auf den eigenen Nullpunkt jeder Station, und vorgeschlagene Schwellenwerte sind Statistiken, keine Warnungen. Siehe [Bekannte Einschränkungen](docs/troubleshooting.md#known-limitations).

## Fehlerbehebung

Eingefrorene Werte, ein fehlender Sensor oder ein abgelehnter API-Schlüssel: siehe [Fehlerbehebung](docs/troubleshooting.md#troubleshooting).

## Integration entfernen

1. Gehen Sie zu **Einstellungen → Geräte & Dienste → Water Levels**.
2. Öffnen Sie für jede Station das Menü **⋮** und wählen Sie **Löschen**. Damit werden das Gerät und die Entitäten der Station entfernt.
3. Um auch den Code zu entfernen, deinstallieren Sie **Water Levels** in HACS (oder löschen Sie bei manueller Installation `config/custom_components/water_levels/`) und starten Sie Home Assistant neu.

## Daten & Quellenangaben

Alle Messwerte stammen von öffentlichen Diensten Dritter. Diese Integration ist inoffiziell und verwendet keines ihrer Logos. Lizenz, Quellenangabe und Anfragelimits jedes Anbieters stehen auf der Seite [Daten & Quellenangaben](docs/attribution.md).

## Änderungen

Was jede Version geändert hat, steht in [CHANGELOG.md](CHANGELOG.md).

## Vorschläge

Kennen Sie eine Quelle für Fluss- oder Wasserstandsdaten, die wir noch nicht abdecken? [Datenquelle vorschlagen](https://github.com/macuistin/ha-waterlevels/issues/new?template=new-data-source.yml) oder [Funktion anfragen](https://github.com/macuistin/ha-waterlevels/issues/new?template=feature-request.yml).

## Das Projekt unterstützen

Die Integration ist kostenlos und funktioniert auch ohne Unterstützung genauso. Wenn sie Ihnen nützt, können Sie ihre Entwicklung über [Buy Me a Coffee](https://buymeacoffee.com/macuistin) unterstützen.

[![Buy Me a Coffee](https://cdn.buymeacoffee.com/buttons/v2/default-yellow.png)](https://buymeacoffee.com/macuistin)
