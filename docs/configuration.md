# Configuration

Setup fields and options. The quick steps to add your first station are in the [README](../README.md#configuration).

## Adding stations

After installation and restart:

1. Go to **Settings → Devices & Services → Add Integration**
2. Search for **Water Levels**
3. Choose how to find a gauge:
   - **Nearest to my home** lists the ten gauges closest to your home location, with nothing to fill in. It looks up to 300 km away
   - **Search by river or place name** finds every station with those words in its name or its river's name, closest to your home first. It looks in the countries of your home location, and you can add any other
   - **Choose on the map** searches a circle you place. Every country the circle reaches is searched together, so a search near a border finds stations on both sides. If the search finds nothing, the message names the nearest station and its distance, and the map moves there so you can search around it
4. Tick one or more stations. Rivers, lakes and the sea come first, closest first, and each station shows its river, its distance and its country. Rain gauges, boreholes and weather stations follow, with what they measure in place of the river. **Nearest to my home** lists those only when there is no river within reach
5. A device appears for each station at once. Its sensors follow when its readings have come, which can take up to a minute for a slow publisher. If a publisher doesn't answer, it is asked again until it does. A station in Poland, Flanders or Wallonia is read before it is added

The picture on the first step shows in dark where there are gauges.

The stations of every country sit under one entry, **Water Levels**, and each station is one row there, a device of its own, which names its publisher. To add more stations later, open **Configure** (the cog) on that entry: it offers the same three ways, and **Station options**. To remove a station, open its **⋮** menu and choose **Remove device**. The entry has one set of options, for all its stations.

Most stations are read through the Water Levels service. [The Water Levels service](service.md) says what it sees, how many stations you can add, and which stations are read directly from their publisher.

### Stations from earlier versions

In earlier versions each country had an entry of its own, and before that each station. They all move into the one entry the first time Home Assistant starts with this version. Their devices, entities, entity ids, history and thresholds are kept. The first country's options become everyone's. A country that had other options keeps them for its stations until you save the options again. If a station can't be moved it is no longer read, and a repair issue says how to get it back.

## Your account

You need no account. If you have one in the Water Levels app, you can link Home Assistant to it, to have as many stations as your account and to add the ones you follow there.

1. In the app, open **Account** and choose **Link Home Assistant**. It shows a code that works once, for 10 minutes.
2. In Home Assistant, open the integration's **Configure** and choose **Link your account**. Type the code.
3. Tick the stations to add.

| Setup field | What to enter |
|---|---|
| Code | In **Link your account**: the 8 letters and digits the app shows. Capitals, spaces and dashes don't matter |

- How many stations you can have is what your account gives. Without a subscription it is the same 10 as with no account.
- **Add stations from your account** lists the stations you follow that are not added yet. Adding copies them one way. Removing a station in Home Assistant or in the app leaves the other as it is.
- **Unlink your account**, or unlink it in the app. Your stations stay. Those past 10 are then read much less often, as under [Limits](service.md#limits). The same happens when a subscription ends.
- The code is swapped for a key, which Home Assistant keeps. It is no sign-in: it gives the number of stations and the list you follow, and nothing else. Unlinking ends it.
- An account links one Home Assistant. A code is used once. Unlink, here or in the app, to link another with a new code.

## Setup fields

| Setup field | What to enter |
|---|---|
| River or place | In **Search by river or place name**: one or more words of a station's name or its river's, such as a river, a town or a bridge. Accents and capitals don't matter |
| Countries | Where a name is looked for. Starts with the countries of your home location |
| Location | In **Choose on the map**: the area to search for stations. Starts at your home location with a 15 km radius |
| Stations | One or more of the gauges found, each with its river, distance and country. Stations you've already added are left out |

## Options

The flood thresholds are set on the device page after setup. The entry also has options for all its stations, under **Settings → Devices & Services → Water Levels → Configure**:

| Option | Default | What it does |
|---|---|---|
| Update interval | 15 min | How often your stations are read. 15 minutes is the shortest allowed. A station whose publisher sets a slower pace is never read more often than that: 30 min for Scotland, Czechia, Lithuania, Norway and Slovenia, 3 h for Finland and Colombia, and the publisher's own pace, up to 3 h, for the [other countries](countries.md#more-countries) |
| Mark data as stale after | 3 h | How long without a reading before Data Stale turns on and each reading's `stale` attribute becomes `true`. Never sooner than 48 h for Finland, which publishes one value a day, or 72 h for Colombia, whose data is a day or two old, or four missed readings for the [other countries](countries.md#more-countries) |
| Turn Flood Alert on from | Watch | The lowest flood stage that turns Flood Alert on: Watch, Alert or Serious |
| Check the station for new sensors | off | Looks up the sensors of every station in the entry again and adds any new ones, for example after a gauge gets a temperature probe. Only for stations read through the service |

Saving the options reloads your stations.
