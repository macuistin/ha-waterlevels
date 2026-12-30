<img src="docs/flags/gb.svg" alt="" height="14"> [English](README.md) · <img src="docs/flags/de.svg" alt="" height="14"> [Deutsch](README.de.md) · <img src="docs/flags/es.png" alt="" height="14"> **Español** · <img src="docs/flags/fr.svg" alt="" height="14"> [Français](README.fr.md) · <img src="docs/flags/it.svg" alt="" height="14"> [Italiano](README.it.md) · <img src="docs/flags/nl.svg" alt="" height="14"> [Nederlands](README.nl.md) · <img src="docs/flags/pl.svg" alt="" height="14"> [Polski](README.pl.md) · <img src="docs/flags/cz.svg" alt="" height="14"> [Čeština](README.cs.md) · <img src="docs/flags/se.svg" alt="" height="14"> [Svenska](README.sv.md)

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="custom_components/water_levels/brand/dark_logo.png">
    <img src="custom_components/water_levels/brand/logo.png" alt="Water Levels" height="96">
  </picture>
</p>

# Water Levels para Home Assistant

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

Una integración personalizada de Home Assistant que lee datos de estaciones de aforo de ríos en tiempo real de los servicios públicos de más de 30 países, desde Irlanda y el Reino Unido hasta Japón y Nueva Zelanda. En unos 100 más muestra los niveles de grandes ríos que mide un satélite, con días o semanas de antigüedad. [Estaciones compatibles](docs/countries.md#all-countries) indica quién publica los datos de cada país.

> **No oficial.** Esta es una integración creada por la comunidad. No está hecha, respaldada ni mantenida por waterlevel.ie, the Office of Public Works, the Environment Agency, SEPA, the WSV (PEGELONLINE), IMGW-PIB, Environment and Climate Change Canada, Hub'Eau (Eaufrance), USGS, NOAA, ČHMÚ, the Administration de la gestion de l'eau, the Lithuanian Hydrometeorological Service, SYKE, Rijkswaterstaat, SMHI, the Federal Office for the Environment FOEN, Danmarks Miljøportal, NVE, Natural Resources Wales, Waterinfo.be, the Service public de Wallonie, the Slovenian Environment Agency, ARPA Lombardia, IDEAM; solo lee los datos abiertos que publican. Informe de los problemas de la integración en el [gestor de incidencias](https://github.com/macuistin/ha-waterlevels/issues) de este repositorio, no a ellos.

Cada estación de aforo se convierte en un **dispositivo** en Home Assistant, con todos sus sensores, alertas de inundación y controles de umbral agrupados debajo.

> [!WARNING]
> **Este no es un servicio de alertas de inundación.** Las lecturas pueden llegar tarde, faltar o ser erróneas, y los niveles de inundación de aquí proceden de umbrales que usted define (o que se sugieren a partir de datos pasados), no de una evaluación oficial. Para avisos de inundación, use el servicio oficial de su país (enlazado en [Estaciones compatibles](docs/countries.md)) y siga las indicaciones de su autoridad local.

## Casos de uso

- Reciba una notificación en el móvil cuando el río cercano a su casa, granja o negocio supere el nivel que elija.
- Compruebe si un río es seguro para remar, pescar o pasear junto a él antes de salir.
- Represente los niveles del río junto a la lluvia de una integración meteorológica para ver con qué rapidez responde una cuenca.
- Muestre las estaciones en una tarjeta de mapa o vigile la batería y la señal de una estación remota.

## Características

- Añada estaciones de aforo de más de 30 países, desde Irlanda y el Reino Unido hasta Japón, Brasil y Nueva Zelanda. Los países nuevos aparecen en el mapa sin actualizar
- Encuentre estaciones en el mapa, cerca de su casa o de cualquier lugar, o introduzca directamente un número de estación irlandesa
- Detecta automáticamente qué sensores hay disponibles en cada estación
- Los sensores se consultan cada 15 minutos cuando la fuente lo permite, leyendo un único archivo o solicitud compartido para todas sus estaciones cuando la fuente lo ofrece, para reducir el número de peticiones
- Añada hasta 10 estaciones; cada una se convierte en su propio dispositivo. Las que ya tenía se conservan todas
- No requiere configuración YAML
- Configuración, nombres de entidades y tarjetas en 24 idiomas (todos menos el inglés son borradores automáticos que debe revisar un hablante nativo)

## Documentación

| Página | Léala para |
| --- | --- |
| [Entidades](docs/entities.md) | Cada sensor, alerta de inundación y número de umbral, y cómo se eligen los umbrales por defecto |
| [Estaciones compatibles](docs/countries.md) | Las estaciones, la frecuencia de actualización, los umbrales y los límites de cada país |
| [Configuración](docs/configuration.md) | Cada campo y opción de configuración |
| [Tarjetas de panel](docs/dashboard-cards.md) | Añadir la tarjeta de un río o la lista de ríos y usar la vista completa (en inglés) |
| [Paneles y automatizaciones](docs/automations.md) | Una tarjeta de panel, el blueprint de aviso de inundación y ejemplos de automatizaciones |
| [Actualizaciones, limitaciones y solución de problemas](docs/troubleshooting.md) | Cómo se actualizan los datos, limitaciones conocidas y soluciones a problemas habituales |
| [Datos y atribución](docs/attribution.md) | La licencia, el crédito y los límites de peticiones de cada proveedor |

## Instalación

### Con HACS (recomendado)

1. En Home Assistant, abra **HACS** y busque «Water Levels».
2. Ábralo y seleccione **Descargar**.
3. Reinicie Home Assistant.

En Home Assistant 2026.11 y posteriores también puede encontrarlo en el Marketplace de Home Assistant.

### Con HACS como repositorio personalizado

Use este método si la integración no aparece en la búsqueda de HACS.

1. En Home Assistant, abra **HACS → Integraciones**
2. Pulse el menú de tres puntos → **Repositorios personalizados**
3. Añada `https://github.com/macuistin/ha-waterlevels` como **Integración**
4. Busque «Water Levels» e instálela
5. Reinicie Home Assistant

### Manual

1. Descargue o clone este repositorio
2. Copie la carpeta `custom_components/water_levels/` en el directorio `config/custom_components/` de su HA
3. Reinicie Home Assistant

## Configuración

1. Vaya a **Ajustes → Dispositivos y servicios → Añadir integración** y busque **Water Levels**.
2. Arrastre el marcador o cambie el radio. Se buscan todos los países que alcance el círculo.
3. Marque las estaciones que quiera.
4. La integración detecta los sensores de cada estación y crea un dispositivo para ella.

Para añadir más estaciones después, use **Añadir estación** en la entrada Water Levels. Los umbrales se ajustan en la página de cada dispositivo. [Configuración](docs/configuration.md) recoge cada campo y opción.

## Entidades

Cada estación tiene Nivel del agua, Tendencia del nivel del agua, Nivel de inundación, Alerta de inundación, tres números de umbral ajustables, Información de la estación, Última lectura, Antigüedad de los datos y Datos obsoletos, además de Caudal, temperatura y otras lecturas cuando la estación las mide. No todas las estaciones tienen todos los sensores, y algunos sensores están desactivados por defecto. Consulte [Entidades](docs/entities.md) para ver la lista completa.

## Estaciones compatibles

Los países y regiones de abajo llevan a la página [Estaciones compatibles](docs/countries.md), que da las estaciones, la frecuencia de actualización, los umbrales, los límites y el servicio oficial de avisos de inundación de cada país.

<img src="docs/flags/ie.svg" alt="" height="14"> [Irlanda](docs/countries.md#ireland) · <img src="docs/flags/gb-eng.svg" alt="" height="14"> [Inglaterra](docs/countries.md#england) · <img src="docs/flags/gb-sct.svg" alt="" height="14"> [Escocia](docs/countries.md#scotland) · <img src="docs/flags/gb-wls.svg" alt="" height="14"> [Gales](docs/countries.md#wales) · <img src="docs/flags/de.svg" alt="" height="14"> [Alemania](docs/countries.md#germany) · <img src="docs/flags/pl.svg" alt="" height="14"> [Polonia](docs/countries.md#poland) · <img src="docs/flags/ca.svg" alt="" height="14"> [Canadá](docs/countries.md#canada) · <img src="docs/flags/fr.svg" alt="" height="14"> [Francia](docs/countries.md#france) · <img src="docs/flags/us.svg" alt="" height="14"> [Estados Unidos](docs/countries.md#united-states) · <img src="docs/flags/cz.svg" alt="" height="14"> [Chequia](docs/countries.md#czechia) · <img src="docs/flags/lu.svg" alt="" height="14"> [Luxemburgo](docs/countries.md#luxembourg) · <img src="docs/flags/lt.svg" alt="" height="14"> [Lituania](docs/countries.md#lithuania) · <img src="docs/flags/fi.svg" alt="" height="14"> [Finlandia](docs/countries.md#finland) · <img src="docs/flags/nl.svg" alt="" height="14"> [Países Bajos](docs/countries.md#netherlands) · <img src="docs/flags/se.svg" alt="" height="14"> [Suecia](docs/countries.md#sweden) · <img src="docs/flags/ch.svg" alt="" height="14"> [Suiza](docs/countries.md#switzerland) · <img src="docs/flags/dk.svg" alt="" height="14"> [Dinamarca](docs/countries.md#denmark) · <img src="docs/flags/no.svg" alt="" height="14"> [Noruega](docs/countries.md#norway) · <img src="docs/flags/be.svg" alt="" height="14"> [Flandes](docs/countries.md#flanders) · <img src="docs/flags/be.svg" alt="" height="14"> [Valonia](docs/countries.md#wallonia) · <img src="docs/flags/si.svg" alt="" height="14"> [Eslovenia](docs/countries.md#slovenia) · <img src="docs/flags/it.svg" alt="" height="14"> [Lombardía](docs/countries.md#lombardy) · <img src="docs/flags/co.svg" alt="" height="14"> [Colombia](docs/countries.md#colombia)

## Tarjetas de panel

![Tarjetas de río desde la mini hasta la de pared, con ríos inventados](docs/images/river-card-sizes.png)

La integración trae dos tarjetas: **Water Levels: river** dibuja una estación y **Water Levels: list of rivers** muestra una línea por estación. Para añadir una:

1. Abra un panel y seleccione el lápiz para editarlo.
2. Seleccione **+** y elija por tarjeta, no por entidad.
3. Busque «Water Levels» y elija una tarjeta.
4. Elija su estación y un tamaño, desde una tarjeta mini hasta una para una tableta en la pared, y guarde.

**Puede cambiar el tamaño de una tarjeta de río cuando quiera:** edítela y elija otro tamaño, como explican [estos pasos](docs/dashboard-cards.md#resize-a-river-card) (en inglés).

![Los ajustes de una tarjeta de río con sus nueve tamaños, con un río inventado](docs/images/card-size.png)

Toque una tarjeta para abrir la vista completa, con la lista de todas sus estaciones. Todos los ajustes están en [Tarjetas de panel](docs/dashboard-cards.md) (en inglés).

## Paneles y automatizaciones

En [Paneles y automatizaciones](docs/automations.md) hay una tarjeta de gráfico de historial, un blueprint listo para avisarle cuando sube un río y ejemplos de alertas, ríos en crecida y estaciones sin conexión.

[![Open your Home Assistant instance and show the blueprint import dialog with this blueprint pre-filled.](https://my.home-assistant.io/badges/blueprint_import.svg)](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https%3A%2F%2Fgithub.com%2Fmacuistin%2Fha-waterlevels%2Fblob%2Fmain%2Fblueprints%2Fautomation%2Fwater_levels%2Friver_rising.yaml)

## Cómo se actualizan los datos

Cada país se lee con la frecuencia que permite su editor, como máximo cada 15 minutos. Si una estación deja de informar, los sensores conservan su última lectura y se marcan como obsoletos. Consulte [Cómo se actualizan los datos](docs/troubleshooting.md#how-the-data-is-updated). La mayoría de las estaciones se leen a través del [servicio Water Levels](docs/service.md), que ve su dirección de internet y las estaciones que lee. No hace falta ninguna cuenta.

## Limitaciones conocidas

Los niveles son relativos al propio datum de cada estación, y los umbrales sugeridos son estadísticas, no avisos. Consulte [Limitaciones conocidas](docs/troubleshooting.md#known-limitations).

## Solución de problemas

Valores congelados, un sensor que falta o una clave de API rechazada: consulte [Solución de problemas](docs/troubleshooting.md#troubleshooting).

## Eliminar la integración

1. Vaya a **Ajustes → Dispositivos y servicios → Water Levels**.
2. En cada estación, abra el menú **⋮** y elija **Eliminar**. Esto elimina el dispositivo y las entidades de la estación.
3. Para eliminar también el código, desinstale **Water Levels** en HACS (o borre `config/custom_components/water_levels/` si la instaló a mano) y reinicie Home Assistant.

## Datos y atribución

Todas las lecturas proceden de servicios públicos gestionados por terceros. Esta integración no es oficial y no usa ninguno de sus logotipos. La licencia, el crédito y los límites de peticiones de cada proveedor están en la página [Datos y atribución](docs/attribution.md).

## Cambios

Lo que cambió cada versión está en [CHANGELOG.md](CHANGELOG.md).

## Sugerencias

¿Conoce una fuente de datos de ríos o niveles de agua que aún no cubrimos? [Sugiera una fuente de datos](https://github.com/macuistin/ha-waterlevels/issues/new?template=new-data-source.yml) o [solicite una función](https://github.com/macuistin/ha-waterlevels/issues/new?template=feature-request.yml).

## Apoye el proyecto

La integración es gratuita y funciona igual sin esto. Si le resulta útil, puede apoyar su desarrollo a través de [Buy Me a Coffee](https://buymeacoffee.com/macuistin).

[![Buy Me a Coffee](https://cdn.buymeacoffee.com/buttons/v2/default-yellow.png)](https://buymeacoffee.com/macuistin)
