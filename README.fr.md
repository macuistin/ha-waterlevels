<img src="docs/flags/gb.svg" alt="" height="14"> [English](README.md) · <img src="docs/flags/de.svg" alt="" height="14"> [Deutsch](README.de.md) · <img src="docs/flags/es.png" alt="" height="14"> [Español](README.es.md) · <img src="docs/flags/fr.svg" alt="" height="14"> **Français** · <img src="docs/flags/it.svg" alt="" height="14"> [Italiano](README.it.md) · <img src="docs/flags/nl.svg" alt="" height="14"> [Nederlands](README.nl.md) · <img src="docs/flags/pl.svg" alt="" height="14"> [Polski](README.pl.md) · <img src="docs/flags/cz.svg" alt="" height="14"> [Čeština](README.cs.md) · <img src="docs/flags/se.svg" alt="" height="14"> [Svenska](README.sv.md)

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="custom_components/water_levels/brand/dark_logo.png">
    <img src="custom_components/water_levels/brand/logo.png" alt="Water Levels" height="96">
  </picture>
</p>

# Water Levels pour Home Assistant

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

Une intégration personnalisée de Home Assistant qui lit en temps réel les données des stations hydrométriques des services publics de plus de 30 pays, de l'Irlande et du Royaume-Uni au Japon et à la Nouvelle-Zélande. Dans une centaine d'autres, elle affiche les niveaux de grands fleuves mesurés par satellite, qui datent de quelques jours ou semaines. [Stations prises en charge](docs/countries.md#all-countries) indique qui publie les données de chaque pays.

> **Non officiel.** Cette intégration est développée par la communauté. Elle n'est ni réalisée, ni approuvée, ni prise en charge par waterlevel.ie, the Office of Public Works, the Environment Agency, SEPA, the WSV (PEGELONLINE), IMGW-PIB, Environment and Climate Change Canada, Hub'Eau (Eaufrance), USGS, NOAA, ČHMÚ, the Administration de la gestion de l'eau, the Lithuanian Hydrometeorological Service, SYKE, Rijkswaterstaat, SMHI, the Federal Office for the Environment FOEN, Danmarks Miljøportal, NVE, Natural Resources Wales, Waterinfo.be, the Service public de Wallonie, the Slovenian Environment Agency, ARPA Lombardia, IDEAM; elle lit uniquement les données ouvertes qu'ils publient. Signalez les problèmes de l'intégration sur le [suivi des tickets](https://github.com/macuistin/ha-waterlevels/issues) de ce dépôt, et non auprès d'eux.

Chaque station hydrométrique devient un **appareil** dans Home Assistant, avec tous ses capteurs, alertes de crue et réglages de seuil regroupés dessous.

> [!WARNING]
> **Ceci n'est pas un service d'alerte de crue.** Les mesures peuvent être en retard, manquantes ou erronées, et les niveaux de crue indiqués ici proviennent de seuils que vous définissez (ou suggérés à partir de données passées), pas d'une évaluation officielle. Pour les alertes de crue, utilisez le service officiel de votre pays (lié sous [Stations prises en charge](docs/countries.md)) et suivez les consignes de vos autorités locales.

## Cas d'usage

- Recevez une notification sur votre téléphone quand la rivière près de chez vous, de votre exploitation ou de votre commerce dépasse un niveau que vous choisissez.
- Vérifiez qu'une rivière est sûre pour pagayer, pêcher ou marcher à proximité avant de partir.
- Tracez les niveaux des rivières à côté des précipitations d'une intégration météo pour voir à quelle vitesse un bassin versant réagit.
- Affichez les stations sur une carte, ou surveillez la batterie et le signal d'une station isolée.

## Fonctionnalités

- Ajoutez des stations hydrométriques de plus de 30 pays, de l'Irlande et du Royaume-Uni au Japon, au Brésil et à la Nouvelle-Zélande. Les nouveaux pays apparaissent sur la carte sans mise à jour
- Trouvez des stations sur la carte, près de chez vous ou de n'importe quel lieu, ou saisissez directement un numéro de station irlandaise
- Détecte automatiquement les capteurs disponibles pour chaque station
- Les capteurs sont interrogés toutes les 15 minutes lorsque la source le permet, en lisant un seul fichier ou une seule requête partagés pour toutes vos stations lorsque la source le propose, afin de limiter les requêtes
- Ajoutez jusqu'à 10 stations ; chacune devient son propre appareil. Celles que vous aviez déjà sont toutes conservées
- Aucune configuration YAML requise
- Configuration, noms d'entités et cartes en 24 langues (toutes sauf l'anglais sont des traductions automatiques à faire relire par un locuteur natif)

## Documentation

| Page | À lire pour |
| --- | --- |
| [Entités](docs/entities.md) | Chaque capteur, alerte de crue et nombre de seuil, et comment les seuils par défaut sont choisis |
| [Stations prises en charge](docs/countries.md) | Les stations, la fréquence de mise à jour, les seuils et les limites de chaque pays |
| [Configuration](docs/configuration.md) | Chaque champ et option de configuration |
| [Cartes de tableau de bord](docs/dashboard-cards.md) | Ajouter la carte d'une rivière ou la liste des rivières, et utiliser la jauge complète (en anglais) |
| [Tableaux de bord et automatisations](docs/automations.md) | Une carte de tableau de bord, le blueprint d'alerte de crue et des exemples d'automatisations |
| [Mises à jour, limites et dépannage](docs/troubleshooting.md) | Comment les données sont mises à jour, limites connues et solutions aux problèmes courants |
| [Données et attribution](docs/attribution.md) | La licence, la mention de crédit et les limites de requêtes de chaque fournisseur |

## Installation

### Via HACS (recommandé)

1. Dans Home Assistant, ouvrez **HACS** et cherchez « Water Levels ».
2. Ouvrez-le et choisissez **Télécharger**.
3. Redémarrez Home Assistant.

Sur Home Assistant 2026.11 et versions ultérieures, vous pouvez aussi le trouver dans le Marketplace de Home Assistant.

### Via HACS comme dépôt personnalisé

Utilisez cette méthode si l'intégration n'apparaît pas dans la recherche HACS.

1. Dans Home Assistant, ouvrez **HACS → Intégrations**
2. Cliquez sur le menu à trois points → **Dépôts personnalisés**
3. Ajoutez `https://github.com/macuistin/ha-waterlevels` comme **Intégration**
4. Cherchez « Water Levels » et installez-la
5. Redémarrez Home Assistant

### Manuelle

1. Téléchargez ou clonez ce dépôt
2. Copiez le dossier `custom_components/water_levels/` dans le répertoire `config/custom_components/` de votre HA
3. Redémarrez Home Assistant

## Configuration

1. Allez dans **Paramètres → Appareils et services → Ajouter une intégration** et cherchez **Water Levels**.
2. Déplacez le repère ou changez le rayon. Tous les pays atteints par le cercle sont explorés.
3. Cochez les stations souhaitées.
4. L'intégration détecte les capteurs de chaque station et crée un appareil pour elle.

Pour ajouter d'autres stations plus tard, utilisez **Ajouter une station** sur l'entrée Water Levels. Les seuils se règlent sur la page de chaque appareil. [Configuration](docs/configuration.md) détaille chaque champ et option.

## Entités

Chaque station a Niveau d'eau, Tendance du niveau d'eau, Niveau de crue, Alerte de crue, trois nombres de seuil réglables, Informations sur la station, Dernière mesure, Âge des données et Données périmées, plus Débit, température et d'autres mesures lorsque la station les relève. Toutes les stations n'ont pas tous les capteurs, et certains capteurs sont désactivés par défaut. Voir [Entités](docs/entities.md) pour la liste complète.

## Stations prises en charge

Les pays et régions ci-dessous mènent à la page [Stations prises en charge](docs/countries.md), qui donne les stations, la fréquence de mise à jour, les seuils, les limites et le service officiel d'alerte de crue de chaque pays.

<img src="docs/flags/ie.svg" alt="" height="14"> [Irlande](docs/countries.md#ireland) · <img src="docs/flags/gb-eng.svg" alt="" height="14"> [Angleterre](docs/countries.md#england) · <img src="docs/flags/gb-sct.svg" alt="" height="14"> [Écosse](docs/countries.md#scotland) · <img src="docs/flags/gb-wls.svg" alt="" height="14"> [Pays de Galles](docs/countries.md#wales) · <img src="docs/flags/de.svg" alt="" height="14"> [Allemagne](docs/countries.md#germany) · <img src="docs/flags/pl.svg" alt="" height="14"> [Pologne](docs/countries.md#poland) · <img src="docs/flags/ca.svg" alt="" height="14"> [Canada](docs/countries.md#canada) · <img src="docs/flags/fr.svg" alt="" height="14"> [France](docs/countries.md#france) · <img src="docs/flags/us.svg" alt="" height="14"> [États-Unis](docs/countries.md#united-states) · <img src="docs/flags/cz.svg" alt="" height="14"> [Tchéquie](docs/countries.md#czechia) · <img src="docs/flags/lu.svg" alt="" height="14"> [Luxembourg](docs/countries.md#luxembourg) · <img src="docs/flags/lt.svg" alt="" height="14"> [Lituanie](docs/countries.md#lithuania) · <img src="docs/flags/fi.svg" alt="" height="14"> [Finlande](docs/countries.md#finland) · <img src="docs/flags/nl.svg" alt="" height="14"> [Pays-Bas](docs/countries.md#netherlands) · <img src="docs/flags/se.svg" alt="" height="14"> [Suède](docs/countries.md#sweden) · <img src="docs/flags/ch.svg" alt="" height="14"> [Suisse](docs/countries.md#switzerland) · <img src="docs/flags/dk.svg" alt="" height="14"> [Danemark](docs/countries.md#denmark) · <img src="docs/flags/no.svg" alt="" height="14"> [Norvège](docs/countries.md#norway) · <img src="docs/flags/be.svg" alt="" height="14"> [Flandre](docs/countries.md#flanders) · <img src="docs/flags/be.svg" alt="" height="14"> [Wallonie](docs/countries.md#wallonia) · <img src="docs/flags/si.svg" alt="" height="14"> [Slovénie](docs/countries.md#slovenia) · <img src="docs/flags/it.svg" alt="" height="14"> [Lombardie](docs/countries.md#lombardy) · <img src="docs/flags/co.svg" alt="" height="14"> [Colombie](docs/countries.md#colombia)

## Cartes de tableau de bord

![Cartes de rivière, de la mini à la murale, avec des rivières fictives](docs/images/river-card-sizes.png)

L'intégration apporte deux cartes : **Water Levels: river** dessine une station, et **Water Levels: list of rivers** affiche une ligne par station. Pour en ajouter une :

1. Ouvrez un tableau de bord et sélectionnez le crayon pour le modifier.
2. Sélectionnez **+**, puis le choix par carte plutôt que par entité.
3. Cherchez « Water Levels » et choisissez une carte.
4. Choisissez votre station et une taille, de la mini-carte à celle d'une tablette murale, et enregistrez.

**Vous pouvez changer la taille d'une carte de rivière à tout moment :** modifiez-la et choisissez une autre taille, voir [les étapes](docs/dashboard-cards.md#resize-a-river-card) (en anglais).

![Les réglages d'une carte de rivière avec ses neuf tailles, avec une rivière fictive](docs/images/card-size.png)

Touchez une carte pour ouvrir la jauge complète, avec la liste de toutes vos stations. Tous les réglages sont sur la page [Cartes de tableau de bord](docs/dashboard-cards.md) (en anglais).

## Tableaux de bord et automatisations

Une carte de graphique d'historique, un blueprint prêt à l'emploi qui vous prévient quand une rivière monte, et des exemples d'alertes, de rivières en crue et de stations hors ligne se trouvent dans [Tableaux de bord et automatisations](docs/automations.md).

[![Open your Home Assistant instance and show the blueprint import dialog with this blueprint pre-filled.](https://my.home-assistant.io/badges/blueprint_import.svg)](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https%3A%2F%2Fgithub.com%2Fmacuistin%2Fha-waterlevels%2Fblob%2Fmain%2Fblueprints%2Fautomation%2Fwater_levels%2Friver_rising.yaml)

## Comment les données sont mises à jour

Chaque pays est lu aussi souvent que son éditeur le permet, au plus toutes les 15 minutes. Si une station cesse de transmettre, les capteurs conservent leur dernière mesure et sont signalés comme périmés. Voir [Comment les données sont mises à jour](docs/troubleshooting.md#how-the-data-is-updated). La plupart des stations sont lues par le [service Water Levels](docs/service.md), qui voit votre adresse internet et les stations lues. Aucun compte n'est nécessaire.

## Limites connues

Les niveaux sont relatifs au zéro propre à chaque station, et les seuils suggérés sont des statistiques, pas des alertes. Voir [Limites connues](docs/troubleshooting.md#known-limitations).

## Dépannage

Valeurs figées, capteur manquant ou clé d'API refusée : voir [Dépannage](docs/troubleshooting.md#troubleshooting).

## Supprimer l'intégration

1. Allez dans **Paramètres → Appareils et services → Water Levels**.
2. Pour chaque station, ouvrez le menu **⋮** et choisissez **Supprimer**. Cela retire l'appareil et les entités de la station.
3. Pour retirer aussi le code, désinstallez **Water Levels** dans HACS (ou supprimez `config/custom_components/water_levels/` pour une installation manuelle), puis redémarrez Home Assistant.

## Données et attribution

Toutes les mesures viennent de services publics gérés par d'autres. Cette intégration est non officielle et n'utilise aucun de leurs logos. La licence, la mention de crédit et les limites de requêtes de chaque fournisseur figurent sur la page [Données et attribution](docs/attribution.md).

## Modifications

Ce que chaque version a changé est dans [CHANGELOG.md](CHANGELOG.md).

## Suggestions

Vous connaissez une source de données sur les rivières ou les niveaux d'eau que nous ne couvrons pas encore ? [Suggérez une source de données](https://github.com/macuistin/ha-waterlevels/issues/new?template=new-data-source.yml) ou [demandez une fonctionnalité](https://github.com/macuistin/ha-waterlevels/issues/new?template=feature-request.yml).

## Soutenir le projet

L'intégration est gratuite et fonctionne de la même façon sans cela. Si elle vous est utile, vous pouvez soutenir son développement via [Buy Me a Coffee](https://buymeacoffee.com/macuistin).

[![Buy Me a Coffee](https://cdn.buymeacoffee.com/buttons/v2/default-yellow.png)](https://buymeacoffee.com/macuistin)
