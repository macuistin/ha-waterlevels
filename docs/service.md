# The Water Levels service

Most stations are read through the Water Levels service, a server run by the author of this integration. It asks each publisher for its readings once and answers every Home Assistant from that copy. The service is unofficial, like the integration, and no publisher makes, endorses or supports it. Its code is not public. The code of this integration is, so you can see everything Home Assistant sends.

## Why there is a service

- **No API key.** Wales and Norway ask each reader for a key of their own. The service has them, so you need none.
- **One map for every country.** You point at a river, and stations of every country sit under one entry.
- **New countries by themselves.** The service tells Home Assistant which countries it reads, who publishes each and how to credit them. One it gains is on the map within a day, with no update.
- **Fewer requests to the publishers.** A gauge that many homes watch is read once for all of them.

## What the service sees

| What | Why |
| --- | --- |
| Your home's internet address | Every request on the internet shows it. The service doesn't save it |
| The stations you read and the countries you search | They are what it is asked for. The service doesn't save which they are |
| The stations asked about for [sewer overflows](entities.md#sewer-overflows) | Those in countries that publish them. The service doesn't save which they are |
| The language of your Home Assistant | With the stations, when it is asked for [official warnings](official-warnings.md), which some issuers write in several and the service [translates](official-warnings.md#translations). The service doesn't save it |
| How many stations you had before there was a limit | So that they are all still read. The service doesn't save it |
| A random number, called a pass | It stands for your home, which needs no account, and protects the service from misuse. The service keeps it with the day it was first seen, the day it was last used and a rough count of the stations it read lately, which doesn't say which ones. It deletes all this after 30 days without use, when the next new home is added |
| The code the app shows, if you [link your account](configuration.md#your-account) | So that the service knows which account this home belongs to. It swaps the code for a key, which Home Assistant keeps and sends with its pass, and which opens only the number of stations the account gives and which stations it follows. The service keeps only a scrambled form of the key, until you unlink |

It isn't sent your name, your password or sign-in, your location, the name of your home, your thresholds or any other entity. Home Assistant asks for the pass when you first open the setup of the integration, or when it starts with stations from an earlier version. It stores it in its own storage folder and forgets it when you remove the integration. The service's [privacy policy](https://www.waterlevels.stream/privacy) says the same in full.

## Limits

- The service keeps 10 stations of a home up to date. You can replace every station you have, one by one and in any order. If you change stations very often, a new one has to wait: remove one and try again in an hour, or try again the next day.
- You can have up to 20 stations for a while. The ones past 10 show the reading they were added with and are then read at most twice a day, and a notice in **Settings → System → Repairs** names them.
- Stations you had before the limit are all kept, up to 40.
- A home [linked to an account](configuration.md#your-account) has the account's number instead, where that is more.
- The service takes a limited number of homes. When it is full, adding a station says so. Stations you already have can't be read either, until your home has a pass, and a notice in **Settings → System → Repairs** says why. Home Assistant tries again by itself.
- Home Assistant asks for all its stations in one request, about every 15 minutes, and leaves out sensors you have disabled. A second one asks for their official warnings. When you add a station only the new one is read, with [its last 30 days](entities.md#the-days-before-you-added-a-station) once, and removing one reads nothing.

## Stations read directly from the publisher

These need no key and sit in the same entry. The service never hears of them, and they don't count towards the 10.

| Stations | Why |
| --- | --- |
| Flanders and Wallonia | The publishers' terms let you read their data yourself, but don't clearly let a service pass it on |
| Poland | The service leaves out the few gauges whose position the publisher doesn't give, and some of them report |

Every other country is read through the service. In Switzerland Home Assistant also asks [Existenz](https://api.existenz.ch/) itself, for the oxygen, pH, conductivity and turbidity that the FOEN's open data lacks. Existenz is free for non-commercial use, which a service can't promise for everyone. It sees your home's internet address and that this integration asks, and not which stations you have, as one request gives them all.

## Stations the service doesn't have

The service lists most gauges of each country, not every one. If you had a station it doesn't list, its sensors are unavailable and a notice in **Settings → System → Repairs** names it. The publisher may have closed the gauge or given it a new number. Remove the station (its **⋮** menu, **Remove device**, or the repair), or add another one close to it. A station of a country the service no longer has gets the same notice. Home Assistant looks for it again each time it starts, and the notice goes by itself once the service has it.

## When the service is down

Sensors keep their last reading and are flagged stale, as in [How the data is updated](troubleshooting.md#how-the-data-is-updated). They catch up by themselves.
