# Changelog

What each release changed, newest first.

## v2.2.0b1

The first 2.2.0 beta. The dashboard cards draw the river of the station's country.

**Added**
- The dashboard cards draw the river of the station's country: its hills, what stands on the horizon and a bird of its rivers, the same drawings as in the Water Levels app. Where there is none yet, as in Belgium, the river is drawn as before.

**Changed**
- The checks and releases of this repository run each GitHub action at a fixed commit, so a moved tag can't change what they run.

**Upgrading**
- Reload the page once to see the new drawings.

## v2.1.0

Add stations from the cards with a map, start automations from what a river does, and link Home Assistant to your Water Levels account. A new station starts with its last 30 days, and there are new sensors for past floods and sewer overflows.

This lists what changed since 2.0.0. The betas below have the details.

**Added**
- **Add a station from the card.** Admins have **Add a station** under **All stations**: a map, the same stations as a list, and a search by river or place name. A gear there opens the integration's page. See [adding a station from the card](https://github.com/macuistin/ha-waterlevels/blob/main/docs/dashboard-cards.md#add-a-station).
- **Link your account.** Under **Configure**, type the code the Water Levels app shows. A subscriber's or tester's Home Assistant can then have as many stations as their account, and you can add the ones you follow in the app. No sign-in or password of the account reaches Home Assistant. It needs a version of the app that shows the code. See [your account](https://github.com/macuistin/ha-waterlevels/blob/main/docs/configuration.md#your-account).
- **Triggers for your automations**, with Home Assistant 2026.10 or later: a river reaching or leaving a flood stage, rising fast or becoming low, an official warning, and a station going quiet. See [the triggers of a station](https://github.com/macuistin/ha-waterlevels/blob/main/docs/automations.md#triggers-of-a-station).
- **A new station's graphs start full**, with the last 30 days where the publisher still has them. See [the days before you added a station](https://github.com/macuistin/ha-waterlevels/blob/main/docs/entities.md#the-days-before-you-added-a-station).
- **The floods before.** **Highest Flood** and, in the United States, **Next Flood Level**. See [the floods before](https://github.com/macuistin/ha-waterlevels/blob/main/docs/entities.md#the-floods-before).
- **Sewage spills nearby.** In England and Scotland, **Sewer Overflow** says whether an overflow near a station is running. It never says that the water is clean. See [sewer overflows](https://github.com/macuistin/ha-waterlevels/blob/main/docs/entities.md#sewer-overflows).
- **A silent gauge can be added.** It fills in if it reports again. The card says that it is not sending, and for some English gauges since when. A notice offers to remove it.
- **Official warnings in another language are translated** by machine into English, French, German or Italian, and marked. See [translations](https://github.com/macuistin/ha-waterlevels/blob/main/docs/official-warnings.md#translations).
- Soil Moisture, Soil Temperature, Leaf Wetness, Spring Flow and Water in the Snow at some stations. They are disabled by default.

**Changed**
- Adding a station no longer waits for its publisher. Its sensors appear when its readings have come. This is not yet so for Poland, Flanders or Wallonia.
- On **Official Warning**, `headline` and `text` hold the translation where there is one. An automation that looks for a word in another language in them needs the translated word.
- The docs name [every country](https://github.com/macuistin/ha-waterlevels/blob/main/docs/countries.md#all-countries) with its publishers.

**Fixes**
- A station is no longer called silent when its publisher is only slow, and a station that can't be added is named.

**Upgrading**
- Stations already added are looked up once more, so that they get the readings the service has gained since, such as the water temperature of lakes in Salzburg, Austria.
- The new text is machine-drafted in every language except English. Corrections by fluent speakers are welcome.
- Reload the page once to see the new cards.

## v2.1.0b5

The next 2.1.0 beta. Home Assistant can be linked to your Water Levels account, and a gauge that sends nothing now says so.

**Added**
- **Link your account.** Under **Configure**, type the code the Water Levels app shows. A subscriber's or tester's Home Assistant can then have as many stations as their account. The code is swapped for a key that Home Assistant keeps, so no sign-in or password of the account reaches it. It needs a version of the app that shows the code. See [your account](https://github.com/macuistin/ha-waterlevels/blob/main/docs/configuration.md#your-account). The new text is machine-drafted in every language except English and needs review by a fluent speaker.
- **Add the stations you follow in the app.** Once linked, **Add stations from your account** lists them to tick. It copies them one way: nothing changes in the app.

**Fixes**

- A station just added no longer says "Adding…" beside "Added" while it is first read. It says "Getting readings…", and that this can take a minute.
- The full gauge of a gauge that sends nothing says so, instead of only "Nothing is recorded for this time yet." Where its last reading is known, it says when that was.
- For an English gauge that was quiet before you added it, the gauge says since when. Data Stale has it as `quiet_since`.

## v2.1.0b4

The fourth beta of 2.1. Adding a station is quicker, and a silent gauge can be added.

**Changed**
- **Adding a station is quicker.** It no longer waits for the publisher to answer. The station is added at once and its sensors appear when its readings have come. This is for the stations the service reads, so not yet Poland, Flanders or Wallonia. The service's limit on stations still refuses an add straight away.
- When a station can't be added, such as at the service's limit, the card now says so in a warning at the top rather than in a line under the map.

**Added**
- **A silent gauge can be added.** A station that has sent no reading lately is no longer refused. It is added with all the sensors it is listed with, and a repair says it is inactive and offers to remove it. The notice goes once it reports. This is for the stations the service reads, so not yet Poland, Flanders or Wallonia. The new text is machine-drafted in every language except English and needs review by a fluent speaker.

## v2.1.0b3

The third beta of 2.1. Admins can add stations from the cards, with a map of them.

**Added**
- **Add a station from the card.** Admins have **Add a station** under **All stations**: a map with a pin for each station, the same stations as a list, and a search by river or place name. Back returns to the same place on the map, and what you have just added can be undone. See [adding a station from the card](https://github.com/macuistin/ha-waterlevels/blob/main/docs/dashboard-cards.md#add-a-station). The new text is machine-drafted in every language except English and needs review by a fluent speaker.
- A gear in the header of **All stations** opens the integration's page, where you add and remove stations. Only admins see it, as only they can change it. Its name is machine-drafted in every language except English and needs review by a fluent speaker.

## v2.1.0b2

The second beta of 2.1. It fixes adding a station whose publisher is slow: it is no longer called silent, and the message names it.

**Fixes**
- **A station is no longer called silent when its publisher is only slow.** Adding one now says that it could not be read just now, so you can try again. The Environment Agency's server is often slow.
- When a station can't be added, the message now names it, and the log says why. The new text is machine-drafted in every language except English and needs review by a fluent speaker.

## v2.1.0b1

The first beta of 2.1. Automations can start from what a river does, a new station's graphs start full, official warnings come in the language of your Home Assistant, and there are new sensors: past floods, sewer overflows, soil, leaf wetness, springs and water in the snow. Most of the new ones appear once the Water Levels service has them.

**Added**
- **Official warnings in another language are translated**, as in a warning in Portuguese for a Home Assistant in English. The full gauge marks one "(Translated)", and links to the issuer's page for the original. It is a machine translation, into English, French, German or Italian. See [Translations](docs/official-warnings.md#translations).
- Soil Moisture, Soil Temperature and Leaf Wetness, at some stations in the United States and Veneto, Spring Flow in Czechia and Water in the Snow in Finland, once the Water Levels service has them. They are disabled by default. A station you already have gets them at the next start. The new text is machine-drafted in every language except English and needs review by a fluent speaker.
- **A new station's graphs start full.** When you add a station, Home Assistant gets the last 30 days of each of its sensors, where the publisher still has them. Statistics graphs and the river card's gauge show them within minutes. Stations you already have keep the history they built up. See [the days before you added a station](https://github.com/macuistin/ha-waterlevels/blob/main/docs/entities.md#the-days-before-you-added-a-station).
- **The floods before.** **Highest Flood** is the highest level a station has on record, with its day and the floods below it, in the United States, England, France, Germany and Canada. In the United States, **Next Flood Level** is the next level above the river at which the National Weather Service says what the water reached, in its own words. See [the floods before](https://github.com/macuistin/ha-waterlevels/blob/main/docs/entities.md#the-floods-before).
- **Sewage spills nearby.** In England and Scotland, **Sewer Overflow** says whether a sewer overflow near a station is running, as the water company's monitor tells it, and lists those of the last two days. It never says that the water is clean. See [sewer overflows](https://github.com/macuistin/ha-waterlevels/blob/main/docs/entities.md#sewer-overflows).
- **Triggers for your automations**, with Home Assistant 2026.10 or later. An automation can start when a river reaches a flood stage or falls below it, rises fast or becomes low, when an official warning is issued or ends, and when a station goes quiet. Pick them from the list in the automation editor. See [the triggers of a station](https://github.com/macuistin/ha-waterlevels/blob/main/docs/automations.md#triggers-of-a-station).

**Changed**
- On **Official Warning**, `headline` and `text` hold the translation where there is one. An automation that looks for a word in another language in them needs the translated word. The new `translated` and `translated_into` say what was translated.
- The docs name [every country](https://github.com/macuistin/ha-waterlevels/blob/main/docs/countries.md#all-countries) with its publishers, and those whose large rivers are measured by satellite. The list is made from what the service reads.

## v2.0.0

Water Levels now finds rivers in more than 30 countries with one setup, no API key and no country to choose. It shows whatever a station measures and the official warnings in force there, and brings its own dashboard cards. Most stations are read through the Water Levels service, a server run by this integration's author, so read **Upgrading** first.

This lists what changed since 1.0.0. The [betas](https://github.com/macuistin/ha-waterlevels/blob/main/CHANGELOG.md) have the details.

**Added**
- **Many more countries.** Version 1.0.0 had Ireland, England and Scotland. A country the service gains later is on the map within a day, with no update of the integration. See [all countries](https://github.com/macuistin/ha-waterlevels/blob/main/docs/countries.md).
- **Dashboard cards**, which come with the integration. The river card draws the last 24 hours up to a staff with your levels, in nine sizes. The list card shows several rivers, a line each. There is a badge for the top of a dashboard. A tap opens a full gauge with a replay, a chart of up to 30 days and all your stations.
- **Three quick ways to find a station**: nearest to your home, by a river's or place's name, or on the map. You can add several at once.
- **A sensor for whatever a station measures**, from discharge and temperature to oxygen, nitrate, waves and snow. Those most people won't want are disabled by default.
- **Official warnings** of floods and severe weather at your stations, in the words of the body that issued them. **Official Warning** is on while one is in force, and **Official Warning Grade** says how serious it is. See [where there are warnings](https://github.com/macuistin/ha-waterlevels/blob/main/docs/official-warnings.md#where-there-are-warnings).
- **Rain gauges, boreholes and weather stations** in some countries. A search lists the rivers first.
- **24 languages** for the setup, the entities and the cards. All but English are machine-drafted, and corrections by fluent speakers are welcome.
- **Low Water**, a fourth alert level beside Watch, Alert and Serious.
- **More on Station Information**, as far as the publisher has it: the catchment, the gauge zero, the lowest and highest level on record and the day the station opened.
- **Notices** in **Settings → System → Repairs** for a station that stopped reporting, one the service doesn't have, more stations than the service keeps up to date, and a service with no room for your home.
- New sensors reach the stations you already have by themselves.

**Changed**
- **One Water Levels entry** holds every station, whatever its country. Each station is one device. Add stations and change options in **Configure**.
- **Flood Alert** says "Not reached" where Home Assistant wrote "Safe". A level below your thresholds never says that a river is safe. In an automation it is still `on` and `off`.
- **The Water Levels service** reads most publishers for you. It needs no account. It sees your home's internet address and the stations you read, and saves neither. [What it does and sees](https://github.com/macuistin/ha-waterlevels/blob/main/docs/service.md). Home Assistant still asks the publishers itself for Poland, Flanders, Wallonia and Switzerland's water quality.
- You can add up to 10 stations, where version 1 had no limit. Those you already have are kept, and up to 40 are read as before.
- After a restart during an outage, sensors show their last reading, marked as old.
- Home Assistant's database grows less, as stages and alerts write a row only when they change.
- Ireland's Daily Mean, Min and Max Water Level describe today so far. They described yesterday.

**Removed**
- Choosing a country, and Ireland's **Browse by river** and **Enter a station number**. Search by name or on the map instead.

**Fixes**
- Since the last beta: Ice Cover in Poland says which kind of ice was seen, and a gauge in Poland is found once, also when the service lists it too.

**Upgrading**
- **Take a backup first.** Going back to version 1 needs it.
- Your stations move into the one entry when Home Assistant starts. Devices, entities, ids, history, thresholds and automations are kept.
- The first start can take up to a minute, while each station is looked up in the service. Later starts are quick.
- Your home starts to read through the Water Levels service. If you don't want that, stay on version 1.
- Restart Home Assistant and reload the page once to see the cards.
- Flood Stage, Flood Alert and Flow Percentile no longer have the `last_reported` attribute, and Data Stale no longer has `last_reading`. Use the Last Reading sensor in a template or automation that reads one.
- A station the service doesn't have is no longer read. A notice names it.
- From a beta: Ice Cover in Poland is now a word, such as `bank_ice`, and no longer a percentage, which was wrong. Change an automation that reads it as a number.

## v2.0.0b9

The ninth beta of version 2. Your stations show the official flood and weather warnings in force there, and Home Assistant can also show rain gauges, boreholes and weather stations. The rain gauges and the warnings come once the Water Levels service has them, within a day or so of this release.

**Added**
- Thirteen more languages, for the setup, the entities and the dashboard cards: Brazilian Portuguese, Bulgarian, Catalan, Danish, Estonian, Finnish, Icelandic, Japanese, Latvian, Lithuanian, Norwegian, Slovenian and Traditional Chinese. Latin American Spanish now shows the Spanish texts, where it showed English. All are machine-drafted, and corrections by fluent speakers are welcome.
- The official flood and weather warnings that reach each station, in the words of the body that issued them, for England, Wales, Ireland, Germany, France, Italy, Norway, the United States, Canada, Japan, Taiwan and more ([where](docs/official-warnings.md#where-there-are-warnings)). **Official Warning** is on while one is in force, and **Official Warning Grade** says how serious it is. The cards show a sign before the station's name, and the full gauge has the warning itself. They are unknown, and never "off", when nobody could check. The new text is machine-drafted in every language except English and needs review by a fluent speaker.
- Rain gauges, boreholes and weather stations that stand away from a river, as the Water Levels service gains them. A search lists rivers first, and says what each of these places measures. **Nearest to my home** offers them only when there is no river within reach. All that such a place is there for is on by default. The new text is machine-drafted in every language except English and needs review by a fluent speaker.

**Fixes**
- Flood Alert says "Not reached" where Home Assistant wrote "Safe". A level below your thresholds never says that a river is safe. In an automation it is still `on` and `off`.

## v2.0.0b8

The eighth and last planned beta of version 2. Every measurement a station publishes is back, and many are new: the earlier betas had lost some in the move to the Water Levels service.

**Added**
- 32 new sensors, for whatever else a station measures: nitrate, phosphorus and other substances, algae, sediment, waves and swell, air pressure, gusts, rain intensity, ice, snow and more ([all of them](docs/entities.md#sensors)). They are disabled by default. Their names are machine-drafted in every language except English and need review by a fluent speaker.
- American sites that have only a discharge or only the quality of the water, and places in the Netherlands and Germany that have no level, such as wave buoys. The first thing such a place measures is on by default.
- Turbidity at 16 Swiss stations.
- About 430 more places in England: flow stations with no level, tidal gauges, and the levels at sluices and below weirs. Version 1 had many of them.
- More details on Station Information, as far as the publisher has them: the catchment and its area, the height of the gauge zero, the lowest and highest level on record, the county, the owner and the day the station opened.
- Last Reading, Data Age and Data Stale at stations with a discharge and no level.

**Fixes**
- About 320 gauges in England that showed no level, such as Kingston on the Thames. The Environment Agency still lists the series they were read from, which is empty.
- Conductivity, oxygen, pH and turbidity in the United States, and oxygen, pH and conductivity in Switzerland. Version 1 had them, and the earlier betas of version 2 did not.
- Four Swiss stations, 15 Danish ones and 13 at sea in the Netherlands, which the earlier betas had lost.
- Station Information again has the town, municipality, department or province, the river kilometre, the marks of a German gauge, NOAA's flood stages, Slovenia's flood flows and the Dutch datum, also for stations added with an earlier beta of version 2, which had lost them.
- England's discharge in megalitres a day and wind in knots, which were left out.

**Upgrading**
- Each station is looked up once more after the update, and gains what it measures by itself. New sensors that are disabled by default are on the device page.
- In Switzerland Home Assistant now also asks [Existenz](https://api.existenz.ch/) itself, as [the service page](docs/service.md#stations-read-directly-from-the-publisher) says.

## v2.0.0b7

The seventh beta of version 2. Going back from a reading opened from the full gauge returns to the gauge.

**Fixes**
- Opening a reading or a level from the full gauge and going back now returns to the gauge, where you had scrolled to and with the same chart. It took you to the dashboard.

## v2.0.0b6

The sixth beta of version 2. One station, one country or an outage no longer disturbs your other stations, and Home Assistant's database, processor and memory have less to do.

**Added**
- A notice in **Settings → System → Repairs** when the Water Levels service has no room for your home, so you know why nothing is read. Its text is machine-drafted in every language except English and needs review by a fluent speaker.

**Changed**
- Home Assistant's database grows less. Flood Stage, Flood Alert, Low Water, Flow Percentile and Data Stale write a row only when they change, not at every reading, and the attributes of all entities stay out of the history.
- The dashboard cards do much less work in a home with thousands of entities.
- A search on the map asks only the countries near it. It asked the United States and France wherever it was, and any country with far-off islands across a whole ocean.
- The lists of stations that a search reads are freed from memory after an hour.

**Fixes**
- One station of a country the service no longer has stopped every other station. Now only that station is left out, and a notice names it.
- A station that could not be looked up after an update made all the others unavailable for a moment every 10 minutes. The others now go on undisturbed while it is looked for in the background.
- After a restart during an outage the sensors show their last reading, marked as old. They were unavailable until the service answered.
- An answer of the service in an unexpected form no longer stops the integration until you reload it.
- A country that is read every few hours is tried again after 15 minutes when a read fails, not hours later.
- Updating from version 1 with many stations is faster, also while the service is slow to answer. Adding several stations at once is faster too.
- Sensors no longer lose their `last_reported`, `stale` and `trend` attributes for a moment when you change a threshold during an update.
- Wind Direction is averaged as an angle in long-term statistics, so 350° and 10° make north. Home Assistant releases that can't do that keep no average of it.

**Upgrading**
- Flood Stage, Flood Alert, Low Water and Flow Percentile no longer have the `last_reported` attribute, and Data Stale no longer has `last_reading`. If a template or automation reads one of them, use the Last Reading sensor, or `last_reported` of Water Level or Discharge. Their `stale` attribute stays.
- If you switched on Wind Direction, Home Assistant may ask what to do with its old averages, which were wrong around north. It is safe to delete them.

## v2.0.0b5

The fifth beta of version 2. It fixes the replay in the full gauge of the dashboard cards.

**Fixes**
- A replay in the full gauge now shows the temperature, flow and other sensors as they were at that time, and how far the river then was from your levels. The temperature and flow disappeared from the picture, and the rest stayed at the values of now.

## v2.0.0b4

The fourth beta of version 2. River tiles come in nine sizes that you pick in their settings, there is a badge for the top of a dashboard, and an open dashboard shows new cards by itself after an update.

**Added**
- **River tiles in more sizes.** The river card now draws itself for the room you give it, down to a quarter of a section's width and one row high: a mini tile with the level and trend, a square, and a line with the last 24 hours. A tall tile names your levels on the staff, and the large and wall tiles add a chart. The new text is machine-drafted in every language except English and needs review by a fluent speaker.
- **Choose a tile's size in its settings.** Edit a river card and pick one of nine sizes, each shown as a small picture. It is the same size as on the **Layout** tab, and also sets the card's height in views without sections. Its names are machine-drafted in every language except English and need review by a fluent speaker.
- **A badge for the top of a dashboard.** The smallest of all: a river's name, level and trend, in the colour of its stage. A tap opens the full gauge.

**Fixes**
- A river card no longer disappears when **Auto height** is on in its **Layout** tab. It then has its usual height.
- The names of your levels are no longer crossed out by the river's line on a chart, and the times below a narrow chart no longer run into each other.
- On a half-width river card on a phone, long words and large text stay off the staff.
- A dashboard left open, as in the companion app, now shows the new cards after an update. It kept the old ones until you closed the app or reloaded the page. It now loads its page again by itself once Home Assistant has restarted.
- On a narrow river card two rows high, the level, trend and stage no longer run over each other. The trend is left out where there is no room for it.

**Upgrading**
- The cards of 2.0.0b3 and earlier can't load the page again by themselves, so close the companion app fully and open it again once after this update.

## v2.0.0b3

The third beta of version 2. Home Assistant asks for all your stations in one request, you can replace every station in one go, and the dashboard cards fit phones better.

**Added**
- A notice in **Settings → System → Repairs** when you have more stations than the Water Levels service keeps up to date. It names the ones read only twice a day. Its text is machine-drafted in every language except English and needs review by a fluent speaker.
- A message when you have changed stations as often as the service allows for a day. It too is machine-drafted in every language except English.

**Changed**
- **One request for all your stations.** Home Assistant asks the Water Levels service for every station together, at addresses of its own, instead of 20 measurements at a time.
- You can replace all your stations, one by one and in any order, up to twice a day, and have up to 20 while you do. The service keeps 10 up to date, and reads the others at most twice a day. A station you add shows its level at once, also past 10.
- Adding or removing a station no longer reads all the others again. Only the new one is read, and the rest when they are next due.

**Fixes**
- Removing several stations quickly, one after another, no longer leaves some of their devices behind.
- The top bar of the full gauge no longer sits under the phone's status bar in the companion app, so its close, **All stations** and ⓘ buttons are in the clear.
- On a narrow phone, or with large text, the level and its words in the full gauge no longer cover the names of your levels.
- The picture on a river card fills the whole card. It sometimes left a flat strip at the bottom.

**Upgrading**
- Stations you already have are all kept and read as before, up to 40.

## v2.0.0b2

The second beta of version 2. Each station is one row on the integration's page, adding a station takes one of three quick ways, and the full gauge of the dashboard cards lists all your stations.

**Added**
- **One row for each station.** The integration's page listed each station twice, as a station and as the device under it. Now a station is one row, its device. The stations of every earlier version, version 1 included, move by themselves and keep their devices, entities, ids, thresholds and history.
- **Remove device** on a station's **⋮** menu removes that station.
- **Nearest to my home.** Setup and adding a station can list the ten gauges closest to your home location, with nothing to fill in.
- **Search by river or place name.** Type a few words of a station's name or its river's. It looks in the countries of your home location, and you can add any other.
- Adding a station adds several at once, as first setup does.
- **All stations** in the full gauge of the dashboard cards: a list of every station with its last 24 hours, and a tap opens that station's gauge. Its words are machine-drafted in every language except English and need review by a fluent speaker.

**Changed**
- **Adding a station is in Configure.** The integration's page had **Add service** and **Add station**, which did the same. Both are gone: the cog on the **Water Levels** entry opens the three ways to find a station, and **Station options**.
- Setup opens with the three ways to find a gauge: nearest to home, by name, or on the map.
- The stations found are a list to tick. Each shows its river, its distance, its country and its number. More than ten are a dropdown you can search.
- The new texts are machine-drafted in every language except English and need review by a fluent speaker.
- The repair for a station the Water Levels service doesn't have can now remove the station itself. It asks first.
- **No more country devices.** The integration's page listed a device for each country before any station, with nothing in it. They are gone, and each station's device names its publisher. Nothing changes for your stations, entities or history.
- Irish stations are devices like every other station. Some were listed as services, with their number as model.

**Upgrading**
- Your stations move to the new layout by themselves at the first start, from version 1 and from 2.0.0b1. Nothing changes for your entities, thresholds, automations or history.
- Going back to 2.0.0b1 afterwards would show no stations. Restore a backup taken before the update if you need to go back.

## v2.0.0b1

The first beta of version 2. One setup now finds rivers in more than 30 countries, with no API key and no country to choose, and new dashboard cards draw them. Most stations are now read through the Water Levels service, a server run by this integration's author: read **Upgrading** before you install it.

**Added**
- A **river card** for dashboards. It draws a station as a picture: the last 24 hours as the river's surface, up to a staff gauge with your Watch, Alert, Serious and Low Water levels, under the daylight at the gauge. It comes with the integration, so there is nothing else to install. Find it under **Add card**, or see [Dashboard cards](docs/dashboard-cards.md). Its words are machine-drafted in every language except English and need review by a fluent speaker.
- A **list card** with several rivers, a line each: the stage, the trend, the last 24 hours and the level. It lists every station unless you choose some.
- A **full gauge** that opens when you tap a river, on either card: the staff with the names of your levels, a replay of the last 24 hours under the sky of the time, a chart of 24 hours, 7 days or 30 days, how far the river is from your next level and from typical, and the station's other sensors. Tap a level there to change it.
- **Every country the Water Levels service reads**, among them Austria, Brazil, Iceland, Latvia, Taiwan, and parts of Australia, Italy, Japan, New Zealand and Spain. A country the service gains later is on the map within a day, with no update of the integration. See [More countries](docs/countries.md#more-countries).
- **Check the station for new sensors** in the options now works for every country the service reads, not only Ireland.

**Changed**
- Most stations are now read through the **Water Levels service**, a server run by this integration's author, instead of from each publisher. It needs no account and no API key. It sees your home's internet address and the stations you read, and saves neither. [The Water Levels service](docs/service.md) says what it does, what it sees and its limits. Poland, Flanders and Wallonia are still read by Home Assistant itself, as their publishers' terms don't clearly let a service pass the data on. Every other country is read only through the service.
- **One entry for every country.** All your stations sit under one **Water Levels** entry with one set of options, and **Add station** on it finds stations of any country.
- **Setup starts at the map.** Point at a river and pick from the stations found, whatever country they are in, one or several at a time. The picture above the map now shows every area the service covers, worldwide. The new texts are machine-drafted in every language except English and need review by a fluent speaker.
- The credit a publisher asks for is on every entity of a station read through the service, in its `attribution` attribute.
- **No country needs an API key** any more. Wales and Norway did, and the service now has its own keys for them.
- Norway has flood levels, for the stations you add from now on, and the air temperature where a gauge measures it.
- You can add up to 10 stations. Those you already have are all kept, also when you have more.
- Ireland's Daily Mean, Min and Max Water Level now describe today so far. They described yesterday.
- A sensor you have disabled is no longer read.
- A new logo and icon: a white water drop over wave lines on a teal tile, with gauge marks down the left edge, and the name set in Barlow Condensed. It replaces the gauge staff and rising arrow. It shows wherever Home Assistant and HACS show the integration, and at the top of the README and its translations. The picture is original artwork and is not made by or endorsed by any data provider.

**Removed**
- **Choose a country**, with Ireland's **Browse by river** and **Enter a station number**. Find a station on the map: each shows its name, river and number.
- The steps that asked for an API key, with **Reconfigure** for a country's key.
- The code that read 18 countries directly from their publishers, from Ireland to Colombia. The service reads them all.

**Fixes**
- Recent Home Assistant versions no longer log that Water Levels uses a deprecated `via_device` parameter, which stops working in Home Assistant 2027.8. Stations still sit under their country's device.

**Upgrading**
- Your stations move into the one entry by themselves when Home Assistant starts. Devices, entities, entity ids, history and thresholds are kept, and automations go on working. A country whose options differed keeps them for its stations until you save the options again. Take a backup first, as going back to an earlier version needs it.
- A station the service doesn't have is not read any more. Its sensors are unavailable, and a notice under **Settings → System → Repairs** names it, so you can remove it or add another one close to it. The notice's texts are machine-drafted in every language except English and need review by a fluent speaker.
- Your home starts to read through the Water Levels service. If you don't want that, stay on the version you have.
- An API key you entered for Norway or Wales is dropped, so you can revoke it with the publisher. A Norwegian gauge that reports a discharge and no level is not read any more: remove it.
- Restart Home Assistant and reload the page once to see the card. If you keep your dashboard resources in YAML, add the card's file yourself, as [Dashboard cards](docs/dashboard-cards.md#if-your-resources-are-in-yaml) shows.

## v1.1.0b6

A sixth beta. It adds a Low Water alert level beside Watch, Alert and Serious, with German gauges getting their mean low water as the default.

**Added**
- **Low Water** binary sensor and **Low Water Level** number at every station that has a Flood Alert. Low Water is `On` when the water level is at or below the number. It is a fourth alert level kept apart from Watch, Alert and Serious: Flood Stage, Flood Alert and their thresholds are unchanged. The number starts empty (Low Water is unknown) unless the source publishes a low level. Only German gauges do, through PEGELONLINE's mean low water (MNW), which is also shown on Station Information as `mean_low_water_level_m`. For every other country, set your own level. The new strings are machine-drafted in every language except English and need review by a fluent speaker.

**Upgrading**
- Nothing to do. Existing stations gain the two new entities and keep every stored setting. The first load after this update looks at each German station again and adds its mean low water, without changing its flood thresholds or removing anything.

## v1.1.0b5

A fifth beta. New sensors now reach stations you have already added, the README is split into short pages, and Wallonia and Denmark gain sensors. Norway's station search fix and Slovenia, Lombardy and Colombia shipped in v1.1.0b4.

**Changed**
- The README is now short: what the integration is, how to install it and a quick setup. The detail moved to pages under `docs/`: `entities.md`, `countries.md` (each country's stations, updates, thresholds and limits), `configuration.md`, `automations.md`, `troubleshooting.md` (how data is updated, known limitations and fixes) and `attribution.md` (licences and credit lines). Nothing was removed.
- A new sensor now reaches the stations you have already added. The first time the integration loads after an update that adds sensors for a country, it looks at each of that country's stations again and adds what they now offer, without removing any sensor or changing any entity id. You no longer need to remove and add a station again. If the source can't be reached at that moment, it tries again the next time.

**Added**
- The README is translated into German, Spanish, French, Italian, Dutch, Polish, Czech and Swedish (`README.de.md` and so on), with a language switcher at the top of each. The translations are machine-drafted and need review by a fluent speaker. Irish and Welsh are left out because most readers there use English; the integration itself is still translated into both. The `docs/` pages stay in English. Country links in the README and the Supported stations table now show the country's flag, as small images in `docs/flags/` so they also show on Windows.
- **Wallonia**: Water Temperature at about 20 gauges, from the SPW's water temperature series (its air temperature series are left out). Gauges you have already added get the sensor the next time the integration loads.
- **Denmark**: Battery Voltage of the datalogger at the stations that report it. It is a diagnostic sensor and disabled by default. Stations you have already added get it the next time the integration loads.
- **Wallonia**: Battery Voltage of the datalogger at about 20 gauges, from the logger's own 10-minute series. It is a diagnostic sensor and disabled by default. Gauges you have already added get it the next time the integration loads.

**Upgrading**
- Nothing to do. The first load after this update adds the new sensors (Wallonia water temperature and battery voltage, Denmark battery voltage) to stations you have already added, and removes nothing. The battery sensors are disabled by default.

## v1.1.0b4

A fourth beta. It adds Slovenia, Lombardy (Italy) and Colombia, and fixes station search for Norway.

**Added**
- **Colombia**: about 180 automatic river gauges from IDEAM's raw hourly levels on the national open data portal, which needs no key. Water Level and Water Level Trend, read every 3 hours. **The portal is filled in a daily batch, so the newest value is one to two days old**, and a reading is stale only after three days. No flood levels are published. The data is under CC BY-SA 4.0 with IDEAM named on every entity; it is raw and not validated. Its times carry no time zone and are read as Colombian time (UTC-5).
- **Lombardy** (Italy): about 80 river gauges from ARPA Lombardia's open data portal, which needs no key. Water Level (from centimetres on the gauge's own zero) and Water Level Trend, with Discharge at about a third of them, read every 15 minutes in one request for all the stations. No flood levels are published. The data is public domain (CC0); ARPA Lombardia is named as the source on every entity. No other Italian region is covered yet.
- **Slovenia**: about 190 gauges from the Slovenian Environment Agency (ARSO), which needs no key. Water Level (from centimetres on the gauge's own zero), Water Level Trend, Discharge and Water Temperature where a gauge measures them, read every 30 minutes in one request for all the stations. About 24 gauges publish three flood levels, which become the Watch, Alert and Serious thresholds. ARSO is named as the source on every entity; its water data page states no licence of its own, so the agency's public sector information re-use rules apply.

**Fixes**
- **Norway**: searching for stations failed with "Could not reach the country's data source" even with a valid key, because the search asked NVE's Series call for three parameters at once and it accepts only one. It now asks for each on its own, and only for series with recent data.

## v1.1.0b3

A third beta. It adds nine countries (Lithuania, Finland, the Netherlands, Sweden, Switzerland, Denmark, Flanders and, behind a free API key, Norway and Wales), a shared API key step with reauthentication, and a fix for Irish stations with no alarm levels. Norway and Wales have not been tested against the live services.

**Added**
- **Wallonia**: about 190 gauges from the Service public de Wallonie's hydrometry portal, which needs no key. Water Level and Water Level Trend, with Discharge at most of them, read every 15 minutes. About 170 gauges publish alarm thresholds, which become the Watch, Alert and Serious thresholds. The SPW is named as the source on every entity; its terms allow downloading but not passing the data on.
- **Flanders**: about 1,000 gauges from Waterinfo.be, the Flemish water managers' download service, which needs no key. Water Level (metres above TAW) and Water Level Trend, with Discharge, Water Temperature, Water Speed, pH, Conductivity, Oxygen and the level downstream of a weir where a gauge measures them, read every 15 minutes. About a quarter of the gauges publish alarm levels, which become the Watch, Alert and Serious thresholds. The source is acknowledged on every entity, under the model licence for free reuse.
- **Wales**: river gauges from Natural Resources Wales, with Water Level and Water Level Trend, read every 15 minutes in one request for all the stations. NRW gives the data only to users with their own free API key, so choosing Wales asks for it. **Not tested against the live service**, because that needs a key; please report any mismatch. The data is under the Open Government Licence v3.0.
- **Norway**: river gauges from NVE's HydAPI, with Water Level, Water Level Trend, Discharge and Water Temperature where a gauge measures them, read every 30 minutes. NVE gives the data only to users with their own free API key, so choosing Norway asks for it. **Not tested against the live service**, because that needs a key; please report any mismatch. The data is under the Norwegian Licence for Open Government Data.
- Countries that need an API key: the setup flow tests the key before going on, and Home Assistant asks for a new one (a reauthentication) when the publisher stops accepting it. The key is hidden in downloaded diagnostics, and the map search leaves out such a country until its entry exists.
- **Denmark**: about 1,200 river, lake and coastal gauges from Danmarks Miljøportal's VanDa service, which needs no key. Water Level (from centimetres on the gauge's own zero), Water Level Trend and Discharge at about 200 of them, read every 15 minutes. No flood levels are published, so Flood Stage and Flood Alert stay unknown until you set thresholds. The data is free to reuse under the Danish public data terms, with the attribution shown on every Danish entity.
- **Switzerland**: federal gauges from the FOEN's hydrological data, read through the free, unofficial Existenz mirror in one shared request every 15 minutes. Water Level, Water Level Trend, Discharge, Water Temperature, Oxygen, pH and Conductivity where a gauge measures them. No flood levels are published, so Flood Stage and Flood Alert stay unknown until you set thresholds. Existenz is non-commercial and has no availability guarantee; any FOEN licence is your responsibility.
- **Sweden**: about 265 stations in service from SMHI's discharge observations, read every 15 minutes. Discharge only, as SMHI's water levels are daily values of ten large lakes and no river temperature station is in service. SMHI's attribution shows on every Swedish entity. The data is CC BY 4.0.
- **Netherlands**: about 900 surface water locations from Rijkswaterstaat's WaterWebservices, including coastal ones. Water Level in metres on NAP, Water Level Trend, and Discharge and Water Temperature where the location measures them. Rijkswaterstaat publishes no flood levels, so Flood Stage and Flood Alert stay unknown until you set thresholds. Stations update every 15 minutes, one request each. The data is public domain.
- **Lithuania**: river gauges from the Lithuanian Hydrometeorological Service (LHMT), about 100 of them. Water Level (from centimetres), Water Level Trend and Water Temperature where the gauge measures it. LHMT publishes no flood levels, so Flood Stage and Flood Alert stay unknown until you set thresholds. Stations update every 30 minutes, one request each. The data is CC BY-SA 4.0.
- **Finland**: gauges from the Finnish Environment Institute (SYKE): about 800 water level places, mostly lakes, and about 460 discharge places, each its own station. SYKE publishes one value a day, so stations update every 3 hours, count as stale after 48 hours and have no trend. No flood levels are published, so Flood Stage and Flood Alert stay unknown until you set thresholds. The data is CC BY 4.0.
- A source can set its own default for **Mark data as stale after**, which the options show.

**Changed**
- The integration now declares its quality scale in `manifest.json`: Platinum, and its category (public warnings), which Home Assistant uses to group integrations.
- **Norway** and **Wales**: you can change a working API key from the country's entry menu with **Reconfigure**, without waiting for the publisher to refuse it. The new key is tested first.
- **Ireland**: a station with no OPW alarm levels and under a year of daily record, such as Cahore Pier, now has unknown Flood Stage and empty threshold entities, instead of the fixed River Barrow values (1.5, 2.5 and 3.5 m), which mean nothing at another gauge. Set the three thresholds yourself to get a Flood Stage and Flood Alert.

**Upgrading**
- Stations already set up keep the thresholds Home Assistant restored for them, Barrow values included. To get unknown instead, remove the station and add it again, or clear the three threshold entities.

## v1.1.0b2

A second beta. It adds sensors that an audit of every source against its live API found missing, shows a picture of the countries covered in the add flow, fixes searching a country from a home outside it, and adds nine translations that still need a fluent speaker's review.

**Added**
- **United States**: Water Temperature, Air Temperature, Conductivity, Oxygen, pH and Turbidity at the USGS sites that have a live sensor for them, read in the same request as the level. Conductivity, Air Temperature and Turbidity are disabled by default.
- **Czechia**: Water Temperature at the stations that measure it, from the same file as the level.
- **England**: Water Speed where a station measures velocity.
- **Germany**: conductivity in mS/cm, water speed in cm/s and turbidity in FNU are now converted, which adds sensors at about a dozen more gauges.
- Welsh, German, Polish, French, Spanish, Italian, Dutch, Czech and Swedish translations of every string: the setup steps, options, errors, repair issues and entity names. They are machine-drafted first versions that need a fluent speaker's review. Home Assistant uses the one that matches your language setting and falls back to English.

**Changed**
- **Find stations on the map** and **Choose a country** show a picture of the countries covered, dark and named, with the rest pale, and the map step also lists them in words. Home Assistant's own map can't be shaded by country, so the picture sits above it. An Irish translation of the new text (machine-drafted, needs a fluent speaker's review).

**Fixes**
- Searching a country from a home outside it no longer ends at "try a larger radius". The country's map now opens inside the country when your home is somewhere else. A search that finds nothing says which station is nearest and how far it is, and moves the map there so you can search around it. An Irish translation of the new message (machine-drafted, needs a fluent speaker's review).

**Upgrading**
- Existing stations keep their sensors. To get a new one, remove the station and add it again.

## v1.1.0b1

A beta that adds countries and a new way to set up stations. Ireland, England and Scotland stations move under a country entry on upgrade, and Germany, Poland, Canada, France, the United States, Czechia and Luxembourg are new. It is an unofficial community integration that uses public data, and is not made or endorsed by any of the agencies that publish it. Please report problems on the issue tracker.

**Added**
- **Luxembourg**: the Administration de la gestion de l'eau's river gauges. Water Level, trend, Flood Stage and Flood Alert, with thresholds you set. All your Luxembourg stations are read from one file every 15 minutes.
- **Czechia**: river gauges from ČHMÚ's open data. Water Level (from centimetres), Discharge and trend, with ČHMÚ's flood degrees 1 to 3 as Station Information attributes. The integration raises no flood alerts for Czechia, as ČHMÚ's terms don't allow using its data to issue warnings: there is no Flood Alert, Flood Stage or threshold entity and no alert stage option. Your own automations and blueprints can alert from the data. Czech stations update every 30 minutes.
- **United States**: stream gauges from USGS. Water Level and Discharge (converted from feet and cubic feet per second), trend, Flood Stage and Flood Alert. Where NOAA's National Water Prediction Service has flood stages for the same gauge, the thresholds start from them and Station Information shows all four stages.
- **France**: river gauges from Hub'Eau (Eaufrance, the Vigicrues network). Water Level, Discharge, trend, Flood Stage and Flood Alert, with thresholds you set, as Hub'Eau publishes none. All your French stations are read in one request every 15 minutes.
- Country entries: a country is one entry with each station as a station under it, and each station's device sits under the country's device. Every country works this way, Ireland, England and Scotland included.
- **Find stations on the map** asks only the countries the search circle reaches.
- A repair issue when a station has sent no reading for 30 days, suggesting you remove it. It clears itself if the station reports again. It comes with an Irish translation (a machine-drafted first version that needs a fluent speaker's review).

**Changed**
- Adding a station starts with **Find stations on the map**, which needs no country, or **Choose a country**. Choosing a country shows who publishes its data and its licence, then searches near a location, where you tick one or more stations. Ireland keeps **Browse by river** and **Enter a station number**. A country's stations share one entry, and **Add station** on that entry adds more.
- Update interval, stale limit, Flood Alert stage and the check for new sensors are now options of the country entry and apply to all its stations.
- A station the search finds with no recent reading, or a source that can't be reached, now gives the same message in every country.
- The integration is now a service, so Home Assistant's button reads **Add service** instead of **Add hub**.
- **Germany**, from PEGELONLINE, the federal waterways authority's river gauge API (Data licence Germany, Zero 2.0, no account): find stations within 100 km of a location. A German station has Water Level, Discharge where the gauge measures flow, Water Level Trend and the usual flood, freshness and threshold entities. Its default thresholds come from the gauge's navigation marks (Marke I, Marke II or the highest navigable level), where it has them. About one gauge in ten does, so the rest start with the flood entities unknown until you set thresholds.
- **Poland**, from IMGW-PIB's public hydrological data (no account): find stations near a location. A Polish station has the same entities, with default Watch and Alert thresholds from IMGW's warning and alarm levels (about two thirds of gauges publish them; Serious has no default). Every Polish entity shows IMGW's required attribution, and the README's Data & Attribution section says the data is processed.
- **Every measurement a source publishes**, where the gauge has it, as extra sensors that come from the same requests as the level (England and Germany from the shared feed or the station's one call, Scotland in the level request). Germany: Water Temperature, Air Temperature, Oxygen, pH, Water Speed, Clearance Height, Conductivity, Turbidity, Wind Speed, Wind Direction, Humidity, Visibility, Groundwater Level, Stored Volume and three wave sensors. Poland: Water Temperature, Ice Cover and Submerged, Floating and Emergent Vegetation Cover. England: Downstream Water Level, Rainfall, Wind Speed, Wind Direction, Water Temperature and Air Temperature. Scotland: Rainfall at a rain gauge. Ireland: Backup Temperature, Backup Battery Voltage and Salinity. Only the ones most people want (water temperature, oxygen, pH, downstream level, salinity) are on by default. They keep their last value through an outage and flag it `stale`, and Polish ice and vegetation show unknown once their observation is older than 2 and 30 days. Canada publishes only level and discharge. A measurement whose unit the source doesn't publish is left out (see Known limitations). An Irish translation of the names (machine-drafted, needs a fluent speaker's review).
- Station Information has the state `gauge_marks`, and attributes for the warning, alarm and gauge-mark levels a source publishes. An Irish translation of the new strings (a machine-drafted first version that needs a fluent speaker's review).
- **Canada**: add river gauges from Environment and Climate Change Canada's real-time hydrometric data (about 2,100 stations). Each station has the same entities as a Scottish one, with thresholds suggested from its own daily record, and updates every 15 minutes. It comes with an Irish translation (a machine-drafted first version that needs a fluent speaker's review).

**Changed**
- Issue templates for suggesting a new data source and for requesting a feature, linked from the README's **Suggestions** section.
- The README's Contributing section is now a short Suggestions section that points to the issue forms.
- The README is organised by country: **Supported stations** has a summary table (source, updates, default thresholds, official flood warnings) and a short section per country with its stations, updates, thresholds and limits. Those details moved out of How the data is updated, Known limitations and the flood-warning box.
- The README's **Data & Attribution** section is now one table with a row per country: licence, attribution wording, and limits and restrictions.
- The README has a **Support the project** section with a Buy Me a Coffee link.
- The Water Level `trend` attribute (Ireland) now compares the level with a reading from about two hours earlier in the station's last 7 days, instead of yesterday's daily mean, so a river that rose overnight and is now falling no longer reads as rising all day. There is no trend when the week has no reading near two hours earlier.

**Fixes**
- Flood Stage and Flood Alert now sort the thresholds you have set, so a Watch level set above Alert or Serious no longer gives odd stages: the lowest value acts as Watch, the next as Alert and the highest as Serious.

**Upgrading**
- Home Assistant 2025.3 or newer is now required, because country entries use config subentries.
- Irish, English and Scottish stations you already have move under an **Ireland**, **England** or **Scotland** entry (one entry per country) the first time Home Assistant starts. Devices, entities, entity ids, history and thresholds are kept, so dashboards and automations need no change. If a station can't be moved it keeps working and a repair issue says how to move it.
- Options are now per country. The country takes the options of the first of its stations to move and the shortest update interval any of them had. If your stations had different stale limits or Flood Alert stages, check the country's options after upgrading.
- New countries (Germany, Poland, Canada, France, the United States, Czechia and Luxembourg) are added the same way, as a country entry with its stations. `hacs.json` now lists all ten countries.
- The new sensors appear when you add a station. To get them on a station you already have, remove it and add it again (Ireland's options have **Check the station for new sensors**).
- The trend can differ from before for the same river, because it now reflects the last two hours. An automation on `trend` needs no change.

## v1.0.0

The first stable release since 0.1.0, and the first for HACS's default store. It rolls up the 0.2.0 betas: a country step when adding a station, a search across all countries, a Scottish device link, a README section on coastal and tidal stations, and fixes for English stations. Nothing changes for stations you have already added. It is an unofficial community integration that uses public data.

**Added**
- **Search all countries** when adding a station: one location and radius search across Ireland, England and Scotland, closest first. See v0.2.0b1.
- A README section on coastal and tidal stations (Irish ports, piers, quays and docks, and English tidal gauges): how the tide affects the trend, Flood Stage and Flood Alert, and where their thresholds come from.

**Changed**
- Adding a station starts with the country (Ireland, England or Scotland), under the title **Add a station**.
- A Scottish station's device links to its page on SEPA's water levels website.

**Fixes**
- English stations with a retired level measure, or a single measure, can now be added.
- An English station that has stopped reporting is refused when adding it, with a clear message.

**Upgrading**
- Stable installs move from 0.1.0 straight to 1.0.0. Beta testers on 0.2.0b2 get the same code plus the README section.

## v0.2.0b2

A second beta. It fixes two problems adding English stations found while testing 0.2.0b1. It is a pre-release: stable installs stay on v0.1.0.

**Fixes**
- An English station whose API record lists a single measure, such as Ellamsbridge Road (694122) and Haydock West End Road (694015), was refused with "No water level data was found for that station". It can now be added.
- An English station that is listed as active but has stopped reporting, such as Rivington Road (694121, silent since July), was added and then failed setup for ever. Adding it now stops with a clear message to choose another station. Stations you added before this keep retrying and recover if the gauge returns.

## v0.2.0b1

A beta of the next release, for HACS users who enable beta versions. It adds a country step when adding a station, a search across all countries and a fix for English stations with a retired level measure. It is a pre-release: stable installs stay on v0.1.0.

**Added**
- **Search all countries** when adding a station: one location and radius search across Ireland, England and Scotland, closest first, with the country on each station. It is useful near a border. A country that can't be reached is skipped, and the search fails only when none can be.

**Changed**
- Adding a station now starts with the country (Ireland, England or Scotland), under the title **Add a station**. Ireland then offers its three ways to find a station: near a location, by river or by station number. England and Scotland go straight to the location search, which is their only method. Nothing changes for stations you have already added.
- A Scottish station's device now links to its page on SEPA's water levels website (**Visit** on the device page), as Irish and English stations already link to theirs.

**Fixes**
- An English station that keeps a retired level measure beside its live one (for example Ivy Street, Ashton-In-Makerfield, station 694020) failed setup with "no reading available". Adding a station now picks the measure that still reports. A station saved with the retired one looks itself up again and switches, without being re-added.

## v0.1.0

The first release of Water Levels: live water levels and flows from public government monitoring stations, with flood alerts and Home Assistant sensors for each station. It reads Irish stations from waterlevel.ie (OPW), English stations from the Environment Agency and Scottish stations from SEPA. Wales is not supported yet, because Natural Resources Wales needs a per-user API key. It is an unofficial community integration that uses public data.

**Added**
- **Ireland**, from waterlevel.ie (OPW): add stations near a location, by river or by station number.
- **England**, from the Environment Agency's real-time flood-monitoring API (Open Government Licence): find stations near a location. Flood thresholds start from the station's stage scale.
- **Scotland**, from SEPA's time series API (Open Government Licence, no account): find stations near a location. Scottish stations update every 30 minutes, because SEPA limits anonymous access per IP address, and the setup steps warn about it.
- Each country is its own device type with the same entity names: Water Level, Water Level Trend, Discharge where measured, Flood Stage, Flood Alert, the three threshold numbers, Station Information, Last Reading, Data Age and Data Stale. Irish stations also have Flow Percentile and the other OPW sensors.
- Station options under **Configure**: update interval, how long without a reading counts as stale, the lowest stage that turns Flood Alert on, and (Ireland) re-checking the station for new sensors.
- A **River flood warning** automation blueprint, diagnostics download, an Irish translation (a first draft, corrections welcome) and a brand icon and logo.
- Each country is a provider with its own coordinator, update interval, options and optional extra sensors, so another country can be added without touching the others.

**Upgrading**
- This is the first release. It is not a flood warning service: see the README.
