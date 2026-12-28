# The Water Levels service

Most stations are read through the Water Levels service, a server run by the author of this integration. It asks each publisher for its readings once and answers every Home Assistant from that copy. The service is unofficial, like the integration, and no publisher makes, endorses or supports it. Its code is not public. The code of this integration is, so you can see everything Home Assistant sends.

## Why there is a service

- **No API key.** Wales asks each reader for a key of their own. The service has one, so you don't need it.
- **One map for every country.** You point at a river, and stations of every country sit under one entry.
- **New countries by themselves.** The service tells Home Assistant which countries it reads, who publishes each and how to credit them. One it gains is on the map within a day, with no update.
- **Fewer requests to the publishers.** A gauge that many homes watch is read once for all of them.

## What the service sees

| What | Why |
| --- | --- |
| Your home's internet address | Every request on the internet shows it. The service doesn't save it |
| The stations you read and the countries you search | They are what it is asked for. The service doesn't save them |
| A random number, called a pass | It limits how much one home reads. The service keeps it with the day it was first seen and the day it was last used, and deletes it after 30 days without use, when the next new home is added |

It isn't sent your name, an account, your location, the name of your home, your thresholds or any other entity. Home Assistant asks for the pass when you first open the setup of the integration, stores it in its own storage folder and forgets it when you remove the integration. The service's [privacy policy](https://www.waterlevels.stream/privacy) says the same in full.

## Limits

- You can add up to 10 stations read through the service. Stations you had before it are all kept, also when you have more.
- The service takes a limited number of homes. When it is full, adding a station says so. Stations you already have are then read from their publisher as before.
- A home can read 5,000 series a day, which is one measurement of one station each time. The integration asks for what is due together, skips sensors you have disabled, and reads less often when you have many, so a normal home stays well below that.

## Stations read directly from the publisher

These need no key and sit in the same entry. The service never hears of them, and they don't count towards the 10.

| Stations | Why |
| --- | --- |
| Poland, Flanders and Wallonia | The publishers' terms let you read their data yourself, but don't clearly let a service pass it on |
| Sweden | SMHI publishes a flow and no level, and the service is built around levels |
| A station you had before the service, which the service doesn't list | It keeps working as it did |

**Norway** is read directly too and needs your own free API key, so it keeps an entry of its own that holds the key.

## When the service is down

Sensors keep their last reading and are flagged stale, as in [How the data is updated](troubleshooting.md#how-the-data-is-updated). They catch up by themselves.
