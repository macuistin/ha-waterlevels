import assert from 'node:assert/strict';
import test from 'node:test';

import { DEVICE, fakeHass } from './fake-home-assistant.mjs';
import { clearPage, partNamed, wait } from './fake-page.mjs';

const { RiverCard } = await import('../../custom_components/water_levels/card/river-card.js');

/** The classes of a card two rows high, whose words need `needed` pixels and have `room`. */
async function classesOfStrip({ needed, room }) {
  clearPage();
  const added = [];
  Object.assign(partNamed('ha-card'), { offsetWidth: 324, offsetHeight: 120 });
  Object.assign(partNamed('button'), { classList: { add: (name) => added.push(name) }, querySelector: partNamed });
  Object.assign(partNamed('.row'), { scrollWidth: needed, clientWidth: room });
  const hass = fakeHass({ level: '1.5' });
  hass.callWS = async () => ({});
  const card = new RiverCard();
  card.setConfig({ device: DEVICE });
  card.hass = hass;
  await wait();
  return { added, drawn: String(partNamed('button').innerHTML) };
}

test('a strip leaves the trend out where the level, trend and stage do not fit', async () => {
  const { added, drawn } = await classesOfStrip({ needed: 240, room: 210 });
  assert.match(drawn, />Watch<\/span>/);
  assert.ok(added.includes('tight'));
});

test('a strip with room for all of it keeps the trend', async () => {
  const { added, drawn } = await classesOfStrip({ needed: 210, room: 210 });
  assert.match(drawn, /class="movement".*Rising/s);
  assert.deepEqual(added, []);
});
