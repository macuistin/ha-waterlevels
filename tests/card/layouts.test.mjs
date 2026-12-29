import assert from 'node:assert/strict';
import test from 'node:test';

import { readStation } from '../../custom_components/water_levels/card/data/station.js';
import { besideTypical, dayChange, nextLevel } from '../../custom_components/water_levels/card/station-facts.js';
import { layoutFor } from '../../custom_components/water_levels/card/tile/layouts.js';
import { fitWords, newTile } from '../../custom_components/water_levels/card/tile/tile.js';
import { DEVICE, fakeHass } from './fake-home-assistant.mjs';

const HOUR = 3_600_000;

/** A part of a tile that says how much room it has, and keeps what is put in it. */
function fakePart(size = {}) {
  const classes = [];
  const scales = {};
  return {
    offsetWidth: 324,
    offsetHeight: 200,
    offsetTop: 14,
    scrollWidth: 10,
    clientWidth: 10,
    innerHTML: '',
    classes,
    scales,
    classList: { add: (name) => classes.push(name) },
    style: { setProperty: (name, value) => { scales[name] = value; } },
    ...size,
  };
}

function fakeButton(sizes = {}) {
  const parts = {};
  const find = (selector) => (parts[selector] ??= fakePart(sizes[selector]));
  const button = { ...fakePart(), querySelector: find };
  for (const name of ['.scene', '.words']) find(name).querySelector = find;
  return { button, partOf: find };
}

function tileOf(options, size, points = [{ time: Date.now() - 20 * HOUR, value: 0.6 }]) {
  const hass = fakeHass(options);
  return newTile({ hass, station: readStation(hass, DEVICE), points, size });
}

/** All that a layout draws in a card of this size, at once and once it is measured. */
function drawn(options, size, sizes) {
  const tile = tileOf(options, size);
  const layout = layoutFor(size);
  const { button, partOf } = fakeButton(sizes);
  const atOnce = String(layout.draw(tile));
  layout.settle?.(button, tile);
  return atOnce + partOf('.picture').innerHTML + partOf('.history').innerHTML;
}

const SIZES = {
  mini: { width: 82, height: 56 },
  line: { width: 334, height: 56 },
  square: { width: 82, height: 120 },
  whole: { width: 334, height: 248 },
  tall: { width: 163, height: 440 },
  large: { width: 334, height: 504 },
  wall: { width: 334, height: 632 },
};

test('a card has the layout that its room allows', () => {
  for (const [name, size] of Object.entries(SIZES)) assert.equal(layoutFor(size).name, name);
  assert.equal(layoutFor({ width: 1200, height: 400 }).name, 'wall');
  assert.equal(layoutFor({ width: 163, height: 56 }).name, 'line');
  assert.equal(layoutFor({ width: 324, height: 120 }).name, 'whole');
});

test('every layout names the station and its level, with no broken number', () => {
  for (const size of Object.values(SIZES)) {
    const text = drawn({ level: '1.5' }, size);
    assert.match(text, /Mill Bridge/);
    assert.match(text, /1\.50/);
    assert.doesNotMatch(text, /NaN|undefined/);
  }
});

test('every layout says when a reading is old, and names no stage for it', () => {
  for (const [name, size] of Object.entries(SIZES)) {
    const text = drawn({ level: '1.5', attributes: { stale: true } }, size);
    if (name !== 'mini') assert.match(text, /Old reading/, name);
    assert.doesNotMatch(text, /class="chip/, name);
  }
});

test('a small tile says the stage where there is one, and else the trend', () => {
  assert.match(drawn({ level: '1.5' }, SIZES.square), />\s*Watch</s);
  assert.match(drawn({}, SIZES.square), /Rising/);
});

test('a line leaves the last day out where there is no room for it', () => {
  assert.match(drawn({}, SIZES.line), /class="past"/);
  assert.doesNotMatch(drawn({}, { width: 163, height: 56 }), /class="past"/);
});

test('the tall, large and wall tiles name the levels, and the last two have a chart', () => {
  for (const name of ['tall', 'large', 'wall']) assert.match(drawn({}, SIZES[name]), />Serious</, name);
  assert.doesNotMatch(drawn({}, SIZES.tall), /class="chart"/);
  for (const name of ['large', 'wall']) assert.match(drawn({}, SIZES[name]), /class="chart"/, name);
});

test('nothing is drawn in a part that has no size yet', () => {
  const none = { offsetWidth: 0, offsetHeight: 0 };
  for (const name of ['large', 'wall']) {
    assert.doesNotMatch(drawn({}, SIZES[name], { '.scene': none, '.history': none }), /class="chart"|<linearGradient/);
  }
});

test('short words give up their arrow, and then get smaller', () => {
  const { button } = fakeButton({ '.now': { scrollWidth: 80, clientWidth: 60 } });
  fitWords(button);
  assert.deepEqual(button.classes, ['tight']);
  assert.equal(button.scales['--now-scale'], '0.750');
  assert.equal(button.scales['--level-scale'], '1');
});

test('the facts say how far the next level is, and what the day did', () => {
  const hass = fakeHass();
  const station = readStation(hass, DEVICE);
  assert.match(nextLevel(hass, station).text, /0\.54.m below Watch/);
  assert.match(dayChange(hass, station, 0.6), /^\+0\.26.m in 24 hours$/);
  assert.match(besideTypical(hass, station).text, /0\.24.m above typical/);
});
