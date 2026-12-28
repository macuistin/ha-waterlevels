import assert from 'node:assert/strict';
import test from 'node:test';

import { recentSeries } from '../../custom_components/water_levels/card/data/history.js';
import { readStation } from '../../custom_components/water_levels/card/data/station.js';
import { lightAt, sunAltitude } from '../../custom_components/water_levels/card/scene/daylight.js';
import { riverScene } from '../../custom_components/water_levels/card/scene/river-scene.js';
import { levelScale } from '../../custom_components/water_levels/card/scene/scale.js';
import { DEVICE, fakeHass } from './fake-home-assistant.mjs';

const DUBLIN = { latitude: 53.35, longitude: -6.26 };

test('the sun stands where an almanac puts it', () => {
  // Solar noon in Dublin at midsummer: 90 - 53.35 + 23.44
  assert.ok(Math.abs(sunAltitude(53.35, -6.26, Date.UTC(2026, 5, 21, 12, 27)) - 60.1) < 0.5);
  // Overhead at the equator at noon on the March equinox
  assert.ok(sunAltitude(0, 0, Date.UTC(2026, 2, 20, 12, 7)) > 89);
  assert.ok(sunAltitude(53.35, -6.26, Date.UTC(2026, 11, 21, 0, 27)) < -55);
});

test('the light is that of the time and place, and an old reading has none', () => {
  const night = lightAt(DUBLIN, Date.UTC(2026, 11, 21, 0, 27));
  const noon = lightAt(DUBLIN, Date.UTC(2026, 5, 21, 12, 27));
  assert.equal(night.stars, 1);
  assert.equal(night.isMoon, true);
  assert.equal(noon.stars, 0);
  assert.notEqual(night.colours.skyTop, noon.colours.skyTop);
  assert.equal(lightAt(DUBLIN, Date.UTC(2026, 11, 21, 0, 27), { faded: true }).stars, 0);
});

test('a scale has room for every value, and a higher level is higher up', () => {
  const scale = levelScale([0.3, 2.3], { top: 20, bottom: 200, least: 0.5 });
  assert.ok(scale.y(2.3) >= 20 && scale.y(0.3) <= 200);
  assert.ok(scale.y(2.3) < scale.y(0.3));
});

function draw(options, size = { width: 360, height: 200 }) {
  const station = readStation(fakeHass(options), DEVICE);
  const now = Date.UTC(2026, 5, 21, 12);
  return String(
    riverScene({
      size,
      station,
      series: recentSeries(undefined, station.water.value, { hours: 24, count: 49, now }),
      light: lightAt(station, now),
      numberText: (value, decimals) => value.toFixed(decimals),
    }),
  );
}

test('a scene has the staff with its numbers and no broken numbers in its paths', () => {
  const scene = draw();
  assert.match(scene, />2\.0<\/text>/);
  assert.doesNotMatch(scene, /NaN|undefined|-0\.0/);
});

test('the heron stands in calm water only, where there is room', () => {
  const HERON = /translate\(/;
  assert.match(draw(), HERON);
  assert.doesNotMatch(draw({ level: '1.5' }), HERON);
  assert.doesNotMatch(draw({}, { width: 170, height: 200 }), HERON);
});
