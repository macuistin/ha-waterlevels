# Configuration

Setup fields and options. The quick steps to add your first station are in the [README](../README.md#configuration).

## Adding stations

After installation and restart:

1. Go to **Settings → Devices & Services → Add Integration**
2. Search for **Water Levels**
3. Choose how to find stations:
   - **Find stations on the map**: starts at your home location; drag the pin or change the radius. The step shows a picture of the countries it can search, dark and named, and lists them in words. Every country the circle reaches is searched together, so a search near a border finds stations on both sides. The list is closest first and each station shows its country
   - **Choose a country**: pick the country and read who publishes its data and under what licence. Then use the same pin and radius and tick one or more stations. The map opens at your home location, or inside the country when your home is somewhere else. If the search finds nothing, the message names the nearest station and its distance, and the map moves there so you can search around it
     - **Ireland** also offers **Enter a station number**: type the number (e.g. `14029`) or paste the station's page address from waterlevel.ie (e.g. `https://waterlevel.ie/0000014029/`)
     - **Norway** asks for your own API key after the licence step. It is left out of the map search until its entry exists
4. The integration detects available sensors and creates a device for each station

The stations of every country sit under one entry, **Water Levels**, and each station's device sits under its country's device. To add another station later, use **Add station** on that entry, or repeat from step 1. The entry has one set of options, for all its stations. Norway is the exception: it has an entry of its own, which holds your API key.

Most stations are read through the Water Levels service. [The Water Levels service](service.md) says what it sees, how many stations you can add, and which stations are read directly from their publisher.

### Stations from earlier versions

In earlier versions each country had an entry of its own, and before that each station. They all move into the one entry the first time Home Assistant starts with this version. Their devices, entities, entity ids, history and thresholds are kept. The first country's options become everyone's. A country that had other options keeps them for its stations until you save the options again. If a station can't be moved it keeps working as it was, and a repair issue says how to move it.

## Setup fields

| Setup field | What to enter |
|---|---|
| Country | The country to look in |
| Location | The area to search for stations. Starts at your home location with a 15 km radius. A country's search starts inside the country, with a 50 km radius, when your home is outside it |
| Station | A gauge found on the map. Stations you've already added are left out |
| Stations | One or more gauges in that area, for the country you chose. Stations you've already added are left out |
| API key | A personal key for a country whose publisher requires one (Norway). Home Assistant checks it before going on, and asks for a new one if the publisher stops accepting it. Change a working key with **Reconfigure** on the country's entry |
| Station number or address | The number from the station's waterlevel.ie page (`14029`, or `0000014029`), or the page's address |

## Options

The flood thresholds are set on the device page after setup. The entry also has options for all its stations, under **Settings → Devices & Services → Water Levels → Configure**:

| Option | Default | What it does |
|---|---|---|
| Update interval | 15 min | How often your stations are read. 15 minutes is the shortest allowed. A station whose publisher sets a slower pace is never read more often than that: 30 min for Scotland, Czechia, Lithuania, Norway and Slovenia, 3 h for Finland and Colombia |
| Mark data as stale after | 3 h | How long without a reading before Data Stale turns on and each reading's `stale` attribute becomes `true`. Never sooner than 48 h for Finland, which publishes one value a day, or 72 h for Colombia, whose data is a day or two old |
| Turn Flood Alert on from | Watch | The lowest flood stage that turns Flood Alert on: Watch, Alert or Serious |
| Check the station for new sensors | off | Looks up the sensors of every station in the entry again and adds any new ones, for example after a gauge gets a temperature probe. Only for stations read through the service |

Saving the options reloads your stations.

Find Irish station numbers at [waterlevel.ie/group/list](https://waterlevel.ie/group/list/).
