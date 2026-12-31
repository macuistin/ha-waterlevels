import assert from 'node:assert/strict';
import test from 'node:test';

import { DEVICE, fakeHass } from './fake-home-assistant.mjs';
import { clearPage, fakeHistory, partNamed, wait } from './fake-page.mjs';

const { AddStations } = await import('../../custom_components/water_levels/card/add/add-stations.js');
const { distanceText, isRefused } = await import('../../custom_components/water_levels/card/add/add-words.js');
const { Gauge } = await import('../../custom_components/water_levels/card/gauge.js');

const WEIR = {
  country: 'ea', ref: '1', unique_id: 'ea_1', device_key: 'ea_1', name: 'Weir <Bridge>', river: 'River Trial',
  latitude: 53, longitude: -7, distance: 1200, measures: ['Water Level', 'Discharge'], added: false, counts: true,
};

/** Home Assistant answering what the add screen asks. A test changes the answers. */
function answering(changed = {}) {
  const asked = [];
  const answers = {
    options: { countries: [{ value: 'ea', name: 'England', chosen: true }], home: { latitude: 53, longitude: -7 }, count: 1, most: 10 },
    nearby: { stations: [{ ...WEIR }] },
    search: { stations: [{ ...WEIR, name: 'Searched' }] },
    add: { count: 2, most: 10 },
    remove: { count: 1, most: 10 },
    ...changed,
  };
  const callWS = async (message) => {
    const command = message.type.replace('water_levels/stations/', '');
    // This Home Assistant serves no map tiles, so there is no map
    if (command === message.type) throw new Error('unknown command');
    asked.push({ ...message, command });
    if (answers[command] instanceof Error) throw answers[command];
    return structuredClone(answers[command]);
  };
  return { asked, hass: Object.assign(fakeHass(), { callWS }) };
}

async function opened(changed) {
  clearPage();
  const { asked, hass } = answering(changed);
  const listeners = {};
  const element = {
    innerHTML: '',
    querySelector: partNamed,
    querySelectorAll: () => [],
    addEventListener: (type, listener) => { listeners[type] = listener; },
  };
  const told = [];
  const tell = (name) => (value) => told.push([name, value]);
  const screen = new AddStations(element, {
    onPick: tell('pick'), onUnpick: tell('unpick'), onOpen: tell('open'), onManage: tell('manage'),
  });
  screen.show(hass);
  await wait();
  const press = async (dataset = {}, selector = '') => {
    const button = { dataset, matches: (asked) => asked === selector };
    listeners.click({ target: { closest: () => button } });
    await wait();
  };
  return { screen, asked, told, press, listeners };
}

const shown = (selector) => partNamed(selector).innerHTML;
const status = () => partNamed('.status').textContent;
const warning = () => (partNamed('.warning').hidden ? '' : partNamed('.warning').textContent);

test('the stations near home are listed, with the room left', async () => {
  const { asked } = await opened();
  assert.deepEqual(asked.map(({ command }) => command), ['options', 'nearby']);
  assert.match(shown('.results'), /Weir &lt;Bridge&gt;.*River Trial · 1\.2\u00a0km from home.*Water Level, Discharge/s);
  assert.equal(partNamed('.count').textContent, '1 of 10 stations');
  assert.equal(partNamed('.frame').hidden, true);
  assert.equal(status(), 'Stations nearby');
});

test('a station is added, said to be, and can be undone', async () => {
  const { press, asked } = await opened();
  await press({ add: 'ea_1' });
  assert.deepEqual({ country: asked.at(-1).country, ref: asked.at(-1).ref }, { country: 'ea', ref: '1' });
  assert.match(shown('.results'), /mark added/);
  assert.match(shown('.toast'), /Weir &lt;Bridge&gt; added.*Undo/s);
  await press({}, '.undo');
  assert.equal(asked.at(-1).unique_id, 'ea_1');
  assert.doesNotMatch(shown('.results'), /mark added/);
  assert.equal(partNamed('.toast').hidden, true);
});

test('why a station could not be added is said, and it stays to be added', async () => {
  const { press } = await opened({ add: { error: 'Could not read it just now.', count: 1, most: 10 } });
  await press({ add: 'ea_1' });
  assert.equal(warning(), 'Could not read it just now.');
  assert.equal(status(), '');
  assert.match(shown('.results'), /data-add="ea_1"/);
});

test('a full home says so, and offers where to remove one', async () => {
  const { press, told } = await opened({
    options: { countries: [], home: { latitude: 53, longitude: -7 }, count: 10, most: 10 },
  });
  assert.match(shown('.full'), /You have 10 stations.*Manage stations/s);
  assert.match(shown('.results'), /data-add="ea_1"[^>]*\sdisabled/);
  await press({}, '.manage');
  assert.deepEqual(told, [['manage', undefined]]);
});

test('a chosen station is shown alone, and can be put down or opened', async () => {
  const { press, told, screen } = await opened({ nearby: { stations: [{ ...WEIR, added: true }] } });
  await press({ pick: 'ea_1' });
  assert.match(shown('.sheet'), /data-open="ea_1"/);
  assert.equal(shown('.results'), '');
  await press({ open: 'ea_1' });
  await press({}, '.unpick');
  assert.deepEqual(told.map(([name]) => name), ['pick', 'open', 'unpick']);
  screen.unpick();
  assert.equal(partNamed('.sheet').hidden, true);
  assert.match(shown('.results'), /Weir/);
});

test('a station just added opens once its readings have come', async () => {
  const { press, screen } = await opened();
  await press({ pick: 'ea_1' });
  await press({ add: 'ea_1' });
  assert.match(shown('.sheet'), /data-open="ea_1" disabled>Getting readings…/);
  assert.match(shown('.sheet'), /Its first readings are on the way/);
  screen.update(fakeHass());
  assert.match(shown('.sheet'), /disabled>Getting readings…/);
  const hass = fakeHass();
  const [entity] = Object.values(hass.entities).filter(({ translation_key: key }) => key === 'water_level');
  hass.devices[entity.device_id].identifiers = [['water_levels', 'ea_1']];
  screen.update(hass);
  assert.match(shown('.sheet'), /data-open="ea_1">Open/);
});

test('a name is searched for in the countries chosen', async () => {
  const { asked, listeners } = await opened();
  partNamed('.name').value = 'weir';
  partNamed('form').send('submit', { preventDefault() {} });
  await wait();
  assert.deepEqual(asked.at(-1).countries, ['ea']);
  assert.match(shown('.results'), /Searched/);
  assert.equal(status(), 'Stations matching “weir”');
  listeners.change({ target: { type: 'checkbox', value: 'ea', checked: false } });
  await wait();
  assert.deepEqual(asked.at(-1).countries, []);
  partNamed('.name').value = '';
  partNamed('form').send('submit', { preventDefault() {} });
  assert.match(shown('.results'), /Weir/);
});

test('a search that fails says so', async () => {
  await opened({ nearby: new Error('down') });
  assert.equal(warning(), 'The stations could not be searched. Try again.');
});

test('distances follow the unit of the home, and only counted stations are refused', () => {
  const hass = fakeHass();
  assert.equal(distanceText(hass, 25_000), '25\u00a0km');
  hass.config = { ...hass.config, unit_system: { length: 'mi' } };
  assert.equal(distanceText(hass, 1609.344), '1.0\u00a0mi');
  assert.equal(isRefused({ counts: false }, { count: 10, most: 10 }), false);
  assert.equal(isRefused({ counts: true }, { count: 10, most: null }), false);
});

async function click(selector) {
  const button = { matches: (asked) => asked === selector, dataset: {} };
  partNamed('dialog').send('click', { target: { closest: () => button } });
  await wait();
}

test('an admin goes from the list to adding, and back a step at a time', async () => {
  clearPage();
  const steps = fakeHistory();
  const gauge = new Gauge();
  gauge.hass = Object.assign(answering().hass, { user: { is_admin: true } });
  gauge.show(DEVICE, 'My river');
  await wait();
  assert.equal(partNamed('.stations').hidden, false);
  await click('.stations');
  assert.equal(partNamed('.add-station').hidden, false);
  await click('.add-station');
  assert.equal(partNamed('h2').innerHTML, 'Add a station');
  assert.equal(partNamed('.adding').hidden, false);
  assert.equal(partNamed('.lines').hidden, true);
  await click('.close');
  assert.equal(partNamed('h2').innerHTML, 'All stations');
  steps.back();
  await wait();
  assert.equal(partNamed('h2').innerHTML, 'My river');
});

test('someone who is not an admin is offered no adding', async () => {
  clearPage();
  fakeHistory();
  const gauge = new Gauge();
  gauge.hass = answering().hass;
  gauge.show(DEVICE);
  await wait();
  assert.equal(partNamed('.stations').hidden, true);
  assert.equal(partNamed('.add-station').hidden, true);
});
