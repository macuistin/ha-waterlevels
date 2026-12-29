import assert from 'node:assert/strict';
import test from 'node:test';

import { DEVICE, fakeHass } from './fake-home-assistant.mjs';
import { clearPage, partNamed } from './fake-page.mjs';

const { RiverBadge } = await import('../../custom_components/water_levels/card/badge.js');

function badgeOf(options, config = {}) {
  clearPage();
  const badge = new RiverBadge();
  badge.setConfig({ device: DEVICE, ...config });
  badge.hass = fakeHass(options);
  return partNamed('button');
}

test('a badge has the name, the level, and the colour of the stage', () => {
  const { innerHTML, attributes } = badgeOf({ level: '1.5' }, { name: 'The mill' });
  assert.match(innerHTML, /The mill/);
  assert.match(innerHTML, /1\.50/);
  assert.match(innerHTML, /background:#f2b01e/);
  assert.match(attributes['aria-label'], /^The mill, .*Watch/);
});

test('a badge of a calm river has our own colour, and of an old reading none', () => {
  assert.match(badgeOf({}).innerHTML, /background:var\(--river\)/);
  assert.match(badgeOf({ level: '1.5', attributes: { stale: true } }).innerHTML, /background:var\(--disabled/);
});

test('a badge says so when its station is gone, and then opens nothing', () => {
  const button = badgeOf({}, { device: 'gone' });
  assert.match(button.innerHTML, /no longer in Water Levels/);
  button.send('click');
});

test('a badge needs a station, and a new one starts with the first', () => {
  assert.throws(() => new RiverBadge().setConfig({}), /Choose a station/);
  assert.deepEqual(RiverBadge.getStubConfig(fakeHass()), { device: DEVICE });
  assert.deepEqual(RiverBadge.getConfigForm().schema.map(({ name }) => name), ['device', 'name']);
});
