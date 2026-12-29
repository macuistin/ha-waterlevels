import assert from 'node:assert/strict';
import test from 'node:test';

import { readStation } from '../../custom_components/water_levels/card/data/station.js';
import { landscape } from '../../custom_components/water_levels/card/scene/landscape.js';
import { levelChart } from '../../custom_components/water_levels/card/scene/level-chart.js';
import { DEVICE, fakeHass } from './fake-home-assistant.mjs';

const HOUR = 3_600_000;

function chart(width) {
  const station = readStation(fakeHass(), DEVICE);
  const points = [{ time: 0, value: 0.6 }, { time: 24 * HOUR, value: 0.86 }];
  return String(
    levelChart({
      size: { width, height: 200 },
      station,
      points,
      span: { from: 0, to: 24 * HOUR },
      marked: points[1],
      text: { label: '', number: String, nameOf: String, typical: 'typical', time: () => '12:00 AM' },
    }),
  );
}

test('a chart has as many times as fit, and the names of the levels lie over its line', () => {
  assert.equal(chart(600).match(/12:00 AM/g).length, 4);
  assert.equal(chart(240).match(/12:00 AM/g).length, 2);
  assert.ok(chart(600).indexOf('class="curve"') < chart(600).indexOf('>serious<'));
});

test('the stars never fall into lines, whatever the width', () => {
  const light = { stars: 1, colours: {} };
  for (const width of [290, 334, 389]) {
    const sky = String(landscape({ width, height: 200 }, light, { skyId: 'sky', horizon: 100 }));
    const across = [...sky.matchAll(/cx="([\d.]+)"/g)].map(([, x]) => Number(x));
    const nearThird = across.filter((x, i) => Math.abs(x - across[i + 3]) < width * 0.05);
    assert.equal(nearThird.length, 0, `${width}`);
  }
});
