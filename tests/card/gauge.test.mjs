import assert from 'node:assert/strict';
import test from 'node:test';

import {
  readHourlyMeans,
  recentSeries,
  valueAt,
} from '../../custom_components/water_levels/card/data/history.js';
import { spanText } from '../../custom_components/water_levels/card/data/number-text.js';
import { readStation } from '../../custom_components/water_levels/card/data/station.js';
import {
  levelNumbers,
  otherSensors,
  sourceOf,
  textThen,
} from '../../custom_components/water_levels/card/data/station-details.js';
import { stationThen, valueThen } from '../../custom_components/water_levels/card/data/station-then.js';
import {
  about,
  factFrame,
  facts,
  whyNoHistory,
  wordsNow,
  wordsThen,
  yourLevels,
} from '../../custom_components/water_levels/card/gauge-words.js';
import { lightAt } from '../../custom_components/water_levels/card/scene/daylight.js';
import { gaugeScene, roomForWords } from '../../custom_components/water_levels/card/scene/gauge-scene.js';
import { levelChart } from '../../custom_components/water_levels/card/scene/level-chart.js';
import { spreadOut } from '../../custom_components/water_levels/card/scene/scale.js';
import { WordsRoom } from '../../custom_components/water_levels/card/words-room.js';
import { DEVICE, entity, fakeHass, state } from './fake-home-assistant.mjs';

const HOUR = 3_600_000;
const NOON = Date.UTC(2026, 5, 21, 12);
const size = { width: 390, height: 390 };
const numberText = (value, decimals) => value.toFixed(decimals);
const nameOf = (name) => name.toUpperCase();
const BROKEN = /NaN|undefined|Infinity/;

function sensor(key, value, unit, more = {}) {
  const id = `sensor.mill_${key}`;
  return [
    entity(id, key, more),
    state(id, value, { unit_of_measurement: unit, state_class: 'measurement', friendly_name: `Mill Bridge ${key}` }),
  ];
}

const textOf = (parts) => [parts].flat().map(String).join('').replace(/<svg.*?<\/svg>/gs, '').replace(/<[^>]+>/g, ' ').replace(/\s+/g, ' ');

test('names that would cover each other are moved apart, and stay on the picture', () => {
  assert.deepEqual(spreadOut([20, 60], 10, { top: 0, bottom: 100 }), [20, 60]);
  assert.deepEqual(spreadOut([20, 22, 24], 10, { top: 0, bottom: 100 }), [20, 30, 40]);
  assert.deepEqual(spreadOut([92, 99], 10, { top: 0, bottom: 100 }), [90, 100]);
});

test('the gauge draws the water at the moment asked for, on a staff that stands still', () => {
  const station = readStation(fakeHass(), DEVICE);
  const draw = (value) =>
    String(
      gaugeScene({
        size, station, value, stage: 'watch', values: [0.4, 0.9], light: lightAt(station, NOON), numberText, nameOf,
      }),
    );
  const [low, high] = [draw(0.4), draw(0.9)];
  assert.doesNotMatch(low, BROKEN);
  assert.match(low, />SERIOUS<\/text>/);
  const surface = (scene) => Number(scene.match(/M-92 ([\d.]+)/)[1]);
  assert.ok(surface(high) < surface(low));
  const staff = (scene) => scene.match(/<text x="\d+" y="[\d.]+" text-anchor="end".*?<\/text>/gs).join();
  assert.equal(staff(low), staff(high));
});

test('the chart has the readings, the levels and the typical level', () => {
  const station = readStation(fakeHass(), DEVICE);
  const points = recentSeries(undefined, 0.8, { hours: 24, count: 9, now: NOON });
  const chart = String(
    levelChart({
      size,
      station,
      points,
      span: { from: NOON - 24 * HOUR, to: NOON },
      marked: points.at(-1),
      text: { label: 'Mill "Bridge"', number: numberText, nameOf, typical: 'Typical', time: (time) => `${(time - NOON) / HOUR}h` },
    }),
  );
  assert.doesNotMatch(chart, BROKEN);
  assert.match(chart, /aria-label="Mill &quot;Bridge&quot;"/);
  for (const text of ['WATCH', 'Typical', '-24h', '-16h', '0h']) assert.match(chart, new RegExp(`>${text}</text>`));
  assert.match(chart, /class="marker" cx="380"/);
});

test('a replay reads between two readings', () => {
  const series = [1, 2, 4].map((value) => ({ value }));
  assert.deepEqual([0, 0.25, 0.75, 1].map((part) => valueAt(series, part)), [1, 1.5, 3, 4]);
});

test('hourly means come from the statistics, without the hours that have none', async () => {
  const asked = [];
  const callWS = async (message) => {
    asked.push(message);
    return { a: [{ start: 1, mean: 0.5 }, { start: 2, mean: null }] };
  };
  assert.deepEqual(await readHourlyMeans({ callWS }, 'a', 720, 720 * HOUR), [{ time: 1, value: 0.5 }]);
  assert.equal(asked[0].start_time, new Date(0).toISOString());
  assert.deepEqual(await readHourlyMeans({ callWS: async () => ({}) }, 'a', 1), []);
});

test('the other sensors are measurements of the river, not of the gauge', () => {
  const hass = fakeHass({
    extra: [
      sensor('oxygen', 10.4, 'mg/L'),
      sensor('ph', 'unknown', ''),
      sensor('battery_voltage', 12, 'V', { entity_category: 'diagnostic' }),
      sensor('turbidity', 3, 'NTU', { hidden: true }),
      sensor('conductivity', 300, 'µS/cm', { name: 'My sensor' }),
    ],
  });
  const sensors = otherSensors(hass, readStation(hass, DEVICE));
  assert.deepEqual(sensors.map(({ name, text }) => [name, text]), [['oxygen', '10.4 mg/L'], ['My sensor', '300 µS/cm']]);
});

test('every level can be set, those with no value too, by the name it has on the gauge', () => {
  const hass = fakeHass({ level: '1' });
  hass.states['number.mill_serious'].state = '0.9';
  const station = readStation(hass, DEVICE);
  const names = Object.fromEntries(levelNumbers(hass, station).map((n) => [n.entityId, [n.name, n.value]]));
  assert.deepEqual(names['number.mill_serious'], ['watch', 0.9]);
  assert.deepEqual(names['number.mill_low'], ['low', undefined]);
  assert.match(String(yourLevels(hass, station)), /data-entity="number.mill_low"/);
});

const factText = (known) => known.map(({ title, detail }) => `${title} ${detail} `).join('');

function factsAt(options) {
  const hass = fakeHass(options);
  return factText(facts(hass, readStation(hass, DEVICE)));
}

test('the facts say how far it is to the next level, and how that compares with typical', () => {
  const calm = factsAt();
  assert.match(calm, /0\.54\u00a0m below Watch|0\.54 m below Watch/);
  assert.match(calm, /0\.24.m above typical/);
  assert.match(factsAt({ level: '1.5' }), /0\.30.m below Alert/);
  assert.match(factsAt({ level: '2.5' }), /0\.20.m above Serious/);
  assert.match(factsAt({ level: '0.5' }), /0\.12.m below typical/);
  assert.match(factsAt({ level: '0.621' }), /At its typical level/);
});

function readingOf({ level, attributes, isStale, quietSince }) {
  const freshness = sensor('data_stale', isStale ? 'on' : 'off', '');
  Object.assign(freshness[1].attributes, { quiet_since: quietSince });
  const hass = fakeHass({ level, attributes, extra: [freshness] });
  return { hass, station: readStation(hass, DEVICE) };
}

test('a gauge added while silent says it is not sending, not only that there is nothing', () => {
  const none = { last_reported: undefined, stale: undefined, trend: undefined };
  const { hass, station } = readingOf({ level: 'unknown', attributes: none, isStale: true });
  assert.equal(station.isSilent, true);
  assert.match(textOf(wordsNow(hass, station)), /No reading Gauge not sending/);
});

test('a silent gauge says since when, where that is known', () => {
  const unread = { level: 'unknown', isStale: true };
  const known = readingOf({ ...unread, quietSince: '2026-07-07' });
  assert.match(whyNoHistory(known.hass, known.station), /last was 7 Jul|last was Jul 7/);
  const unknown = readingOf(unread);
  assert.match(whyNoHistory(unknown.hass, unknown.station), /none since you added it/);
});

test('a gauge that has a reading is not called silent', () => {
  assert.equal(readingOf({ isStale: true }).station.isSilent, false);
  assert.equal(readingOf({ level: 'unknown', isStale: false }).station.isSilent, false);
});

test('an empty graph of a gauge that stopped sending says when its last reading was', () => {
  const old = readingOf({ attributes: { stale: true }, isStale: true });
  assert.match(whyNoHistory(old.hass, old.station), /not sending readings\. The last was .*\d/);
  const current = readingOf({ isStale: false });
  assert.equal(whyNoHistory(current.hass, current.station), 'Nothing is recorded for this time yet.');
});

test('nothing is compared with an old or missing reading', () => {
  assert.equal(factsAt({ attributes: { stale: true } }), '');
  assert.equal(factsAt({ level: 'unavailable' }), '');
});

test('the kind of ice is among the other sensors, though it is a word', () => {
  const ice = (value) => [entity('sensor.mill_ice_cover', 'ice_cover'), state('sensor.mill_ice_cover', value, { friendly_name: 'Mill Bridge Ice Cover' })];
  const shown = (value) => {
    const hass = fakeHass({ extra: [ice(value)] });
    return otherSensors(hass, readStation(hass, DEVICE)).map(({ name, text }) => [name, text]);
  };
  assert.deepEqual(shown('bank_ice').map(([name]) => name), ['Ice Cover']);
  assert.deepEqual(shown('unknown'), []);
});

test('the words over a replay are of that time only, with the other sensors as they were', () => {
  const hass = fakeHass({ extra: [sensor('water_temperature', 11.2, '°C'), sensor('discharge', 4, 'm³/s')] });
  const station = readStation(hass, DEVICE);
  assert.match(textOf(wordsNow(hass, station)), /0\.86.m Rising, .* Normal 11\.20.°C 4\.00.m³\/s/);
  const recorded = {
    'sensor.mill_water_temperature': [{ time: NOON - HOUR, value: 9.5 }, { time: NOON + HOUR, value: 10 }],
  };
  const moment = { value: 1.45, stage: 'watch', time: NOON };
  const then = stationThen(station, moment, recorded);
  const words = textOf(wordsThen(hass, then, NOON));
  assert.match(words, /1\.45.m .* Watch 9\.50.°C/);
  // No flow was recorded, and the one of now would mislead
  assert.doesNotMatch(words, /Rising|m³/);
  const known = factText(facts(hass, then, textThen(recorded, NOON)));
  assert.match(known, /0\.35.m below Alert/);
  assert.match(known, /9\.5 °C water_temperature/);
  assert.match(known, /– discharge/);
});

test('a sensor has the value it was last recorded with, and none before the first', () => {
  const points = [{ time: 10, value: 1 }, { time: 20, value: 2 }];
  assert.deepEqual([5, 10, 19, 20, 99].map((time) => valueThen(points, time)), [undefined, 1, 1, 2, 2]);
  assert.equal(valueThen(undefined, 5), undefined);
});

test('the frame of a fact stays the same while its title changes, so a button in use is kept', () => {
  const at = (level) => {
    const hass = fakeHass({ level });
    return facts(hass, readStation(hass, DEVICE));
  };
  const [before, after] = [at('0.862'), at('0.9')];
  assert.notEqual(before[0].title, after[0].title);
  assert.equal(before.map(factFrame).join(), after.map(factFrame).join());
});

test('the source is named, and only a secure address is linked', () => {
  const hass = fakeHass({ attributes: { attribution: 'Data: <OPW>' } });
  const station = readStation(hass, DEVICE);
  const words = String(about(hass, station));
  assert.match(words, /Readings from OPW/);
  assert.match(words, /Data: &lt;OPW&gt;/);
  assert.match(words, /Unofficial/);
  assert.match(words, /href="https:\/\/example.org\/mill"/);
  hass.devices[DEVICE].configuration_url = 'javascript:alert(1)';
  assert.equal(sourceOf(hass, station).page, undefined);
  assert.doesNotMatch(String(about(hass, station)), /href/);
});

test('a period is written in the language of the user', () => {
  assert.equal(spanText(fakeHass(), 7, 'day'), '7 days');
  assert.equal(spanText({ locale: { language: 'de' } }, 24, 'hour'), '24 Stunden');
});

test('the words end before the names beside them, whatever the width of the phone', () => {
  const station = readStation(fakeHass(), DEVICE);
  const room = (width, more = {}) =>
    roomForWords({ size: { width, height: 390 }, station: { ...station, ...more }, values: [0.4, 0.9], nameOf });
  const scene = (width) =>
    String(
      gaugeScene({
        size: { width, height: 390 }, station, value: 0.86, stage: 'normal', values: [0.4, 0.9], light: lightAt(station, NOON), numberText, nameOf,
      }),
    );
  for (const width of [320, 350, 412]) {
    const tags = [...scene(width).matchAll(/<rect x="([\d.]+)" y="([\d.]+)"[^>]*rx="5"/g)];
    const nearest = Math.min(...tags.filter((tag) => Number(tag[2]) < 150).map((tag) => Number(tag[1])));
    assert.ok(20 + room(width) < nearest, `${width}`);
  }
  assert.equal(room(350, { isLevel: false, levels: [] }), 310);
  assert.ok(room(350, { levels: [] }) > room(350));
  // The sun would be behind the words on a phone
  assert.doesNotMatch(scene(350), /r="20"/);
  assert.match(scene(460), /r="20"/);
});

test('a level too wide for its room is made smaller, and stays so until the room changes', () => {
  const styles = {};
  const natural = { width: 200 };
  const level = { get scrollWidth() { return natural.width * Number(styles['--level-scale']); } };
  const hero = { querySelector: () => level, style: { setProperty: (name, value) => { styles[name] = value; } } };
  const words = new WordsRoom();
  words.fit(hero, 250);
  assert.equal(styles['--level-scale'], '1.000');
  words.fit(hero, 150);
  assert.equal(styles['--level-scale'], '0.750');
  natural.width = 180;
  words.fit(hero, 150);
  assert.equal(styles['--level-scale'], '0.750');
  words.fit(hero, 190);
  assert.equal(styles['--level-scale'], '1.000');
});
