import assert from 'node:assert/strict';
import test from 'node:test';

import { DEVICE, entity, fakeHass, state } from './fake-home-assistant.mjs';
import { clearPage, fakeHistory, partNamed, wait } from './fake-page.mjs';

const { Gauge } = await import('../../custom_components/water_levels/card/gauge.js');

const OTHER = 'weir';
const OTHER_LEVEL = 'sensor.weir_water_level';

function twoStations() {
  const extra = [
    [
      { ...entity(OTHER_LEVEL, 'water_level'), device_id: OTHER },
      state(OTHER_LEVEL, 1.25, { unit_of_measurement: 'm', trend: 'falling' }),
    ],
  ];
  const hass = fakeHass({ extra });
  hass.devices[OTHER] = { name: 'Upper Weir' };
  return hass;
}

/** A gauge opened from a card that calls its river "My river". */
async function openedGauge(hass, callWS = async () => ({})) {
  clearPage();
  const steps = fakeHistory();
  const gauge = new Gauge();
  gauge.hass = Object.assign(hass, { callWS });
  gauge.show(DEVICE, 'My river');
  await wait();
  return { gauge, steps };
}

const title = () => partNamed('h2').innerHTML;
const isListing = () => !partNamed('.lines').hidden;

async function click(selector, dataset = {}) {
  const button = { matches: (asked) => asked === selector, dataset };
  partNamed('dialog').send('click', { target: { closest: () => button } });
  await wait();
}
const choose = (device) => click('.line', { device });

test('the list has every station with its last day, and marks the one being looked at', async () => {
  const asked = [];
  await openedGauge(twoStations(), async ({ entity_ids }) => { asked.push(entity_ids); return {}; });
  assert.equal(isListing(), false);
  await click('.stations');
  assert.equal(isListing(), true);
  assert.equal(partNamed('.body').hidden, true);
  assert.equal(title(), 'All stations');
  const lines = partNamed('.lines').innerHTML;
  assert.match(lines, /data-device="mill" aria-current="true"/);
  assert.match(lines, /data-device="weir"\s+style/);
  assert.match(lines, /class="spark".*Upper Weir.*class="spark"/s);
  assert.deepEqual(asked.at(-1), ['sensor.mill_water_level', OTHER_LEVEL]);
});

test('a station chosen in the list opens in its place, by its own name', async () => {
  const { gauge, steps } = await openedGauge(twoStations());
  await click('.stations');
  assert.equal(steps.steps, 2);
  await choose(OTHER);
  assert.equal(isListing(), false);
  assert.equal(title(), 'Upper Weir');
  assert.equal(steps.steps, 1);
  await click('.stations');
  await choose(DEVICE);
  assert.equal(title(), 'My river');
  assert.equal(gauge.isConnected, true);
});

test('the back button closes the list first, and then the gauge', async () => {
  const { gauge, steps } = await openedGauge(twoStations());
  await click('.stations');
  steps.back();
  await wait();
  assert.equal(isListing(), false);
  assert.equal(title(), 'My river');
  assert.equal(gauge.isConnected, true);
  steps.back();
  await wait();
  assert.equal(gauge.isConnected, false);
  assert.equal(steps.listeners, 0);
});

test('closing takes back every step that was added to the history, a pending one too', async () => {
  const { gauge, steps } = await openedGauge(twoStations());
  await click('.stations');
  partNamed('dialog').close();
  await wait();
  assert.deepEqual([gauge.isConnected, steps.steps, steps.listeners], [false, 0, 0]);

  const again = await openedGauge(twoStations());
  await click('.stations');
  choose(OTHER);
  partNamed('dialog').close();
  await wait();
  assert.deepEqual([again.gauge.isConnected, again.steps.steps], [false, 0]);
});

test('an answer about the station before does not reach the one chosen since', async (t) => {
  // Later than what the other tests asked for is kept
  const later = Date.now() + 3_600_000;
  t.mock.method(Date, 'now', () => later);
  const waiting = [];
  await openedGauge(twoStations(), ({ entity_ids }) =>
    new Promise((resolve) => { waiting.push({ ids: entity_ids.join(), resolve }); }));
  await click('.stations');
  await choose(OTHER);
  const chart = partNamed('.history');
  chart.clientWidth = 400;
  waiting.filter(({ ids }) => ids === 'sensor.mill_water_level').forEach(({ resolve }) => resolve({}));
  await wait();
  assert.equal(chart.innerHTML, '');
  waiting.forEach(({ resolve }) => resolve({}));
  await wait();
  assert.notEqual(chart.innerHTML, '');
});

test('a home with one station has no list to open', async () => {
  await openedGauge(fakeHass());
  assert.equal(partNamed('.stations').hidden, true);
  await openedGauge(twoStations());
  assert.equal(partNamed('.stations').hidden, false);
});

test('a replay shows the other sensors as they were, and now shows them as they are', async () => {
  const id = 'sensor.mill_water_temperature';
  const attributes = { unit_of_measurement: '°C', state_class: 'measurement', friendly_name: 'Mill Bridge Temperature' };
  const hass = fakeHass({ extra: [[entity(id, 'water_temperature'), state(id, 11, attributes)]] });
  const hoursAgo = (hours) => Date.now() / 1000 - hours * 3600;
  const callWS = async ({ entity_ids: ids }) =>
    ids?.includes(id) ? { [id]: [{ s: '9', lu: hoursAgo(24) }, { s: '10', lu: hoursAgo(6) }] } : {};
  await openedGauge(hass, callWS);
  const temperature = () => partNamed('.rows').querySelectorAll('b').at(-1).innerHTML;
  const slideTo = (valueAsNumber) => partNamed('input').send('input', { target: { valueAsNumber } });
  assert.equal(temperature(), '11 °C');
  const button = partNamed('.rows').innerHTML;
  slideTo(0.5);
  assert.equal(temperature(), '9 °C');
  slideTo(0.9);
  assert.equal(temperature(), '10 °C');
  assert.equal(partNamed('.rows').innerHTML, button);
  slideTo(1);
  assert.equal(temperature(), '11 °C');
});
