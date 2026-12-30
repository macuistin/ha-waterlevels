import assert from 'node:assert/strict';
import test from 'node:test';

import { recentSeries } from '../../custom_components/water_levels/card/data/history.js';
import { DEVICE, fakeHass } from './fake-home-assistant.mjs';
import { clearPage, partNamed, wait } from './fake-page.mjs';

const { ListCard } = await import('../../custom_components/water_levels/card/list-card.js');
const { sparkline } = await import('../../custom_components/water_levels/card/scene/sparkline.js');

async function linesOf(config, hass) {
  clearPage();
  const requests = [];
  hass.callWS = async (message) => {
    if (message.entity_ids) requests.push(message.entity_ids);
    return {};
  };
  const card = new ListCard();
  card.setConfig(config);
  card.hass = hass;
  await wait();
  return { card, requests, title: partNamed('h2').innerHTML, lines: partNamed('.lines').innerHTML };
}

test('without a choice, every station has a line, and they share one request', async () => {
  const { requests, lines, title } = await linesOf({ title: '<Rivers>' }, fakeHass());
  assert.equal(title, '&lt;Rivers&gt;');
  assert.match(lines, new RegExp(`data-device="${DEVICE}"`));
  assert.match(lines, /Mill Bridge.*Rising.*0\.86.m/s);
  assert.deepEqual(requests, [['sensor.mill_water_level']]);
});

test('a line has the colour and name of its stage, and an old one has neither', async () => {
  const { lines } = await linesOf({}, fakeHass({ level: '1.5' }));
  assert.match(lines, /--stage:#f2b01e/);
  assert.match(lines, />Watch<\/span>/);
  const old = await linesOf({}, fakeHass({ level: '1.5', attributes: { stale: true } }));
  assert.match(old.lines, /class="line old"/);
  assert.match(old.lines, /Old reading/);
  assert.doesNotMatch(old.lines, />Watch<\/span>|#f2b01e/);
});

test('a chosen station that is gone has no line', async () => {
  const { lines } = await linesOf({ devices: ['gone'] }, fakeHass());
  assert.match(lines, /There is no station/);
});

test('devices has to be a list', () => {
  assert.throws(() => new ListCard().setConfig({ devices: DEVICE }), /list/);
});

test('a sparkline of a river that stands still is a level line', () => {
  const series = recentSeries(undefined, 0.8, { hours: 24, count: 49 });
  const line = String(sparkline(series, { id: 'a', leastSpan: 0.5 }));
  assert.doesNotMatch(line, /NaN/);
  assert.match(line, /M2 26C.* 79 26/);
});
