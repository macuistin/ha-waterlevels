<img src="docs/flags/gb.svg" alt="" height="14"> [English](README.md) · <img src="docs/flags/de.svg" alt="" height="14"> [Deutsch](README.de.md) · <img src="docs/flags/es.png" alt="" height="14"> [Español](README.es.md) · <img src="docs/flags/fr.svg" alt="" height="14"> [Français](README.fr.md) · <img src="docs/flags/it.svg" alt="" height="14"> **Italiano** · <img src="docs/flags/nl.svg" alt="" height="14"> [Nederlands](README.nl.md) · <img src="docs/flags/pl.svg" alt="" height="14"> [Polski](README.pl.md) · <img src="docs/flags/cz.svg" alt="" height="14"> [Čeština](README.cs.md) · <img src="docs/flags/se.svg" alt="" height="14"> [Svenska](README.sv.md)

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="custom_components/water_levels/brand/dark_logo.png">
    <img src="custom_components/water_levels/brand/logo.png" alt="Water Levels" height="96">
  </picture>
</p>

# Water Levels per Home Assistant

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

Un'integrazione personalizzata per Home Assistant che legge in tempo reale i dati degli idrometri dei fiumi dai servizi pubblici di più di 30 paesi, dall'Irlanda e dal Regno Unito al Giappone e alla Nuova Zelanda. In circa altri 100 mostra i livelli dei grandi fiumi misurati da un satellite, vecchi di giorni o settimane. [Stazioni supportate](docs/countries.md#all-countries) indica chi pubblica i dati di ogni paese.

> **Non ufficiale.** Questa è un'integrazione realizzata dalla community. Non è prodotta, approvata o supportata da waterlevel.ie, the Office of Public Works, the Environment Agency, SEPA, the WSV (PEGELONLINE), IMGW-PIB, Environment and Climate Change Canada, Hub'Eau (Eaufrance), USGS, NOAA, ČHMÚ, the Administration de la gestion de l'eau, the Lithuanian Hydrometeorological Service, SYKE, Rijkswaterstaat, SMHI, the Federal Office for the Environment FOEN, Danmarks Miljøportal, NVE, Natural Resources Wales, Waterinfo.be, the Service public de Wallonie, the Slovenian Environment Agency, ARPA Lombardia, IDEAM; legge soltanto i dati aperti che pubblicano. Segnali i problemi dell'integrazione nel [tracker delle segnalazioni](https://github.com/macuistin/ha-waterlevels/issues) di questo repository, non a loro.

Ogni stazione idrometrica diventa un **dispositivo** in Home Assistant, con tutti i suoi sensori, gli avvisi di piena e i controlli delle soglie raggruppati sotto di esso.

> [!WARNING]
> **Questo non è un servizio di allerta alluvioni.** Le letture possono arrivare in ritardo, mancare o essere errate, e i livelli di piena qui indicati derivano da soglie impostate da lei (o suggerite in base ai dati passati), non da una valutazione ufficiale. Per le allerte alluvione usi il servizio ufficiale del suo paese (collegato in [Stazioni supportate](docs/countries.md)) e segua le indicazioni delle autorità locali.

## Casi d'uso

- Ricevi una notifica sul telefono quando il fiume vicino a casa, alla fattoria o all'attività supera un livello che scegli.
- Verifica se un fiume è sicuro per pagaiare, pescare o passeggiare sulla riva prima di uscire.
- Traccia i livelli dei fiumi accanto alle precipitazioni di un'integrazione meteo per vedere con quale rapidità risponde un bacino.
- Mostra le stazioni su una scheda mappa o controlla la batteria e il segnale di una stazione remota.

## Funzionalità

- Aggiungi idrometri di più di 30 paesi, dall'Irlanda e dal Regno Unito al Giappone, al Brasile e alla Nuova Zelanda. I nuovi paesi compaiono sulla mappa senza aggiornamenti
- Trova le stazioni sulla mappa, vicino a casa o a qualsiasi luogo, oppure inserisci direttamente il numero di una stazione irlandese
- Rileva automaticamente quali sensori sono disponibili per ogni stazione
- I sensori vengono interrogati ogni 15 minuti dove la fonte lo consente, leggendo un unico file o una sola richiesta condivisa per tutte le tue stazioni quando la fonte lo offre, per ridurre le richieste
- Aggiungi fino a 10 stazioni, ciascuna diventa un dispositivo a sé. Quelle che avevi già restano tutte
- Nessuna configurazione YAML necessaria
- Configurazione, nomi delle entità e schede in 24 lingue (tutte tranne l'inglese sono bozze automatiche e vanno riviste da un madrelingua)

## Documentazione

| Pagina | Da leggere per |
| --- | --- |
| [Entità](docs/entities.md) | Ogni sensore, avviso di piena e numero di soglia, e come vengono scelte le soglie predefinite |
| [Stazioni supportate](docs/countries.md) | Le stazioni, la frequenza di aggiornamento, le soglie e i limiti di ogni paese |
| [Configurazione](docs/configuration.md) | Ogni campo e opzione di configurazione |
| [Schede per la dashboard](docs/dashboard-cards.md) | Aggiungere la scheda di un fiume o l'elenco dei fiumi e usare la vista completa (in inglese) |
| [Dashboard e automazioni](docs/automations.md) | Una scheda per la dashboard, il blueprint di allerta piena ed esempi di automazioni |
| [Aggiornamenti, limitazioni e risoluzione dei problemi](docs/troubleshooting.md) | Come vengono aggiornati i dati, limitazioni note e rimedi ai problemi più comuni |
| [Dati e attribuzione](docs/attribution.md) | Licenza, credito e limiti di richieste di ogni fornitore |

## Installazione

### Tramite HACS (consigliato)

1. In Home Assistant apri **HACS** e cerca «Water Levels».
2. Aprilo e seleziona **Scarica**.
3. Riavvia Home Assistant.

Da Home Assistant 2026.11 in poi puoi trovarla anche nel Marketplace di Home Assistant.

### Tramite HACS come repository personalizzato

Usa questo metodo se l'integrazione non compare nella ricerca di HACS.

1. In Home Assistant apri **HACS → Integrazioni**
2. Fai clic sul menu a tre puntini → **Repository personalizzati**
3. Aggiungi `https://github.com/macuistin/ha-waterlevels` come **Integrazione**
4. Cerca «Water Levels» e installala
5. Riavvia Home Assistant

### Manuale

1. Scarica o clona questo repository
2. Copia la cartella `custom_components/water_levels/` nella cartella `config/custom_components/` di HA
3. Riavvia Home Assistant

## Configurazione

1. Vai su **Impostazioni → Dispositivi e servizi → Aggiungi integrazione** e cerca **Water Levels**.
2. Trascina il segnaposto o cambia il raggio. Vengono cercati tutti i paesi raggiunti dal cerchio.
3. Seleziona le stazioni che vuoi.
4. L'integrazione rileva i sensori di ogni stazione e crea un dispositivo per essa.

Per aggiungere altre stazioni in seguito, usa **Aggiungi stazione** nella voce Water Levels. Le soglie si impostano nella pagina di ciascun dispositivo. [Configurazione](docs/configuration.md) elenca ogni campo e opzione.

## Entità

Ogni stazione ha Livello dell'acqua, Tendenza del livello dell'acqua, Livello di piena, Allerta piena, tre numeri di soglia regolabili, Informazioni sulla stazione, Ultima lettura, Età dei dati e Dati obsoleti, più Portata, temperatura e altre misure dove l'idrometro le rileva. Non ogni stazione ha ogni sensore, e alcuni sensori sono disattivati per impostazione predefinita. Vedi [Entità](docs/entities.md) per l'elenco completo.

## Stazioni supportate

I paesi e le regioni qui sotto portano alla pagina [Stazioni supportate](docs/countries.md), che indica per ogni paese le stazioni, la frequenza di aggiornamento, le soglie, i limiti e il servizio ufficiale di allerta alluvioni.

<img src="docs/flags/ie.svg" alt="" height="14"> [Irlanda](docs/countries.md#ireland) · <img src="docs/flags/gb-eng.svg" alt="" height="14"> [Inghilterra](docs/countries.md#england) · <img src="docs/flags/gb-sct.svg" alt="" height="14"> [Scozia](docs/countries.md#scotland) · <img src="docs/flags/gb-wls.svg" alt="" height="14"> [Galles](docs/countries.md#wales) · <img src="docs/flags/de.svg" alt="" height="14"> [Germania](docs/countries.md#germany) · <img src="docs/flags/pl.svg" alt="" height="14"> [Polonia](docs/countries.md#poland) · <img src="docs/flags/ca.svg" alt="" height="14"> [Canada](docs/countries.md#canada) · <img src="docs/flags/fr.svg" alt="" height="14"> [Francia](docs/countries.md#france) · <img src="docs/flags/us.svg" alt="" height="14"> [Stati Uniti](docs/countries.md#united-states) · <img src="docs/flags/cz.svg" alt="" height="14"> [Cechia](docs/countries.md#czechia) · <img src="docs/flags/lu.svg" alt="" height="14"> [Lussemburgo](docs/countries.md#luxembourg) · <img src="docs/flags/lt.svg" alt="" height="14"> [Lituania](docs/countries.md#lithuania) · <img src="docs/flags/fi.svg" alt="" height="14"> [Finlandia](docs/countries.md#finland) · <img src="docs/flags/nl.svg" alt="" height="14"> [Paesi Bassi](docs/countries.md#netherlands) · <img src="docs/flags/se.svg" alt="" height="14"> [Svezia](docs/countries.md#sweden) · <img src="docs/flags/ch.svg" alt="" height="14"> [Svizzera](docs/countries.md#switzerland) · <img src="docs/flags/dk.svg" alt="" height="14"> [Danimarca](docs/countries.md#denmark) · <img src="docs/flags/no.svg" alt="" height="14"> [Norvegia](docs/countries.md#norway) · <img src="docs/flags/be.svg" alt="" height="14"> [Fiandre](docs/countries.md#flanders) · <img src="docs/flags/be.svg" alt="" height="14"> [Vallonia](docs/countries.md#wallonia) · <img src="docs/flags/si.svg" alt="" height="14"> [Slovenia](docs/countries.md#slovenia) · <img src="docs/flags/it.svg" alt="" height="14"> [Lombardia](docs/countries.md#lombardy) · <img src="docs/flags/co.svg" alt="" height="14"> [Colombia](docs/countries.md#colombia)

## Schede per la dashboard

![Schede di fiumi dalla mini a quella da parete, con fiumi inventati](docs/images/river-card-sizes.png)

L'integrazione include due schede: **Water Levels: river** disegna una stazione e **Water Levels: list of rivers** mostra una riga per stazione. Per aggiungerne una:

1. Apri una dashboard e seleziona la matita per modificarla.
2. Seleziona **+** e scegli per scheda, non per entità.
3. Cerca "Water Levels" e scegli una scheda.
4. Scegli la tua stazione e una dimensione, dalla scheda mini a quella per un tablet a parete, e salva.

**Puoi cambiare la dimensione di una scheda di fiume quando vuoi:** modificala e scegli un'altra dimensione, vedi [i passaggi](docs/dashboard-cards.md#resize-a-river-card) (in inglese).

![Le impostazioni di una scheda di fiume con le sue nove dimensioni, con un fiume inventato](docs/images/card-size.png)

Tocca una scheda per aprire la vista completa, con l'elenco di tutte le tue stazioni. Tutte le impostazioni sono in [Schede per la dashboard](docs/dashboard-cards.md) (in inglese).

## Dashboard e automazioni

Una scheda con il grafico della cronologia, un blueprint pronto che ti avvisa quando un fiume sale ed esempi per avvisi, fiumi in crescita e idrometri offline si trovano in [Dashboard e automazioni](docs/automations.md).

[![Open your Home Assistant instance and show the blueprint import dialog with this blueprint pre-filled.](https://my.home-assistant.io/badges/blueprint_import.svg)](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https%3A%2F%2Fgithub.com%2Fmacuistin%2Fha-waterlevels%2Fblob%2Fmain%2Fblueprints%2Fautomation%2Fwater_levels%2Friver_rising.yaml)

## Come vengono aggiornati i dati

Ogni paese viene letto con la frequenza consentita dal suo editore, al massimo ogni 15 minuti. Se un idrometro smette di trasmettere, i sensori mantengono l'ultima lettura e vengono segnalati come obsoleti. Vedi [Come vengono aggiornati i dati](docs/troubleshooting.md#how-the-data-is-updated). La maggior parte delle stazioni viene letta tramite il [servizio Water Levels](docs/service.md), che vede il tuo indirizzo internet e le stazioni lette. Non serve alcun account.

## Limitazioni note

I livelli sono relativi allo zero di ciascuna stazione, e le soglie suggerite sono statistiche, non allerte. Vedi [Limitazioni note](docs/troubleshooting.md#known-limitations).

## Risoluzione dei problemi

Valori bloccati, un sensore mancante o una chiave API rifiutata: vedi [Risoluzione dei problemi](docs/troubleshooting.md#troubleshooting).

## Rimozione dell'integrazione

1. Vai su **Impostazioni → Dispositivi e servizi → Water Levels**.
2. Per ogni stazione apri il menu **⋮** e scegli **Elimina**. Questo rimuove il dispositivo e le entità della stazione.
3. Per rimuovere anche il codice, disinstalla **Water Levels** in HACS (o elimina `config/custom_components/water_levels/` per un'installazione manuale), poi riavvia Home Assistant.

## Dati e attribuzione

Tutte le letture provengono da servizi pubblici gestiti da altri. Questa integrazione non è ufficiale e non usa nessuno dei loro loghi. Licenza, credito e limiti di richieste di ogni fornitore sono nella pagina [Dati e attribuzione](docs/attribution.md).

## Modifiche

Cosa ha cambiato ogni versione è in [CHANGELOG.md](CHANGELOG.md).

## Suggerimenti

Conosci una fonte di dati su fiumi o livelli dell'acqua che non copriamo ancora? [Suggerisci una fonte di dati](https://github.com/macuistin/ha-waterlevels/issues/new?template=new-data-source.yml) oppure [richiedi una funzionalità](https://github.com/macuistin/ha-waterlevels/issues/new?template=feature-request.yml).

## Sostieni il progetto

L'integrazione è gratuita e funziona allo stesso modo anche senza. Se ti è utile, puoi sostenerne lo sviluppo tramite [Buy Me a Coffee](https://buymeacoffee.com/macuistin).

[![Buy Me a Coffee](https://cdn.buymeacoffee.com/buttons/v2/default-yellow.png)](https://buymeacoffee.com/macuistin)
