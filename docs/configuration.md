# Configuration

Setup fields and options. The quick steps to add your first station are in the [README](../README.md#configuration).

## Adding stations

After installation and restart:

1. Go to **Settings → Devices & Services → Add Integration**
2. Search for **Water Levels**
3. Choose how to find stations:
   - **Find stations on the map**: starts at your home location; drag the pin or change the radius. The step shows a picture of the countries it can search, dark and named, and lists them in words. Every country the circle reaches is searched together, so a search near a border finds stations on both sides. The list is closest first and each station shows its country
   - **Choose a country**: pick the country and read who publishes its data and under what licence. Then use the same pin and radius and tick one or more stations. The map opens at your home location, or inside the country when your home is somewhere else. If the search finds nothing, the message names the nearest station and its distance, and the map moves there so you can search around it
     - **Ireland** also offers **Browse by river** (pick a river, then a station on it) and **Enter a station number**: type the number (e.g. `14029`) or paste the station's page address from waterlevel.ie (e.g. `https://waterlevel.ie/0000014029/`)
     - **Scotland** first explains SEPA's daily limit
     - **Norway** and **Wales** ask for your own API key after the licence step. A country that needs a key is left out of the map search until its entry exists
4. The integration detects available sensors and creates a device for each station

All of a country's stations sit under one entry for that country, and its stations' devices sit under the country's device. The first station you add in a country creates the country's entry. To add another station later, use **Add station** on that country's entry, or repeat from step 1. Each country entry has one set of options, which apply to all its stations.

Stations added before country entries, when each was an entry of its own, move under their country's entry the first time Home Assistant starts with this version. Their devices, entities, entity ids, history and thresholds are kept. If a station can't be moved it keeps working as it was, and a repair issue says how to move it.

## Setup fields

| Setup field | What to enter |
|---|---|
| Country | The country to look in. Each keeps all its stations under one entry |
| Location | The area to search for stations. Starts at your home location with a 15 km radius. A country's search starts inside the country, with a 50 km radius, when your home is outside it |
| River | The river or catchment the gauge is on, as waterlevel.ie lists it |
| Station | A gauge on that river, or one found on the map. Stations you've already added are left out |
| Stations | One or more gauges in that area, for the country you chose. Stations you've already added are left out |
| API key | A personal key for a country whose publisher requires one (Norway and Wales). Home Assistant checks it before going on, and asks for a new one if the publisher stops accepting it. Change a working key with **Reconfigure** on the country's entry |
| Station number or address | The number from the station's waterlevel.ie page (`14029`, or `0000014029`), or the page's address |

## Options

The flood thresholds are set on the device page after setup. Each country also has options for its stations, under **Settings → Devices & Services → Water Levels → Configure**:

| Option | Default | What it does |
|---|---|---|
| Update interval | 15 min (30 min for Scotland, Czechia, Lithuania, Norway and Slovenia; 3 h for Finland and Colombia) | How often the station reads new data. 15 minutes is the shortest allowed, except where the publisher's limits or update rate set a longer one |
| Mark data as stale after | 3 h (48 h for Finland, which publishes one value a day; 72 h for Colombia, whose data is a day or two old) | How long without a reading before Data Stale turns on and each reading's `stale` attribute becomes `true` |
| Turn Flood Alert on from | Watch | The lowest flood stage that turns Flood Alert on: Watch, Alert or Serious |
| Check the station for new sensors | off | Looks up the sensors of every station in the entry again and adds any new ones, for example after the OPW adds a temperature probe. Ireland only |

Saving the options reloads the country's stations.

Find station numbers and rivers at [waterlevel.ie/group/list](https://waterlevel.ie/group/list/).
