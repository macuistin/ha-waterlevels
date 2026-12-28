import assert from 'node:assert/strict';
import test from 'node:test';

import {
  evenlySpaced,
  readHistory,
  recentSeries,
} from '../../custom_components/water_levels/card/data/history.js';

const HOUR = 3_600_000;

test('a value holds until the next one, and the first holds before it', () => {
  const points = [{ time: 10, value: 1 }, { time: 25, value: 2 }];
  const values = evenlySpaced(points, { from: 0, to: 40, count: 5 }).map((r) => r.value);
  assert.deepEqual(values, [1, 1, 1, 2, 2]);
  assert.deepEqual(evenlySpaced([], { from: 0, to: 1, count: 2 }), []);
});

test('a series ends at the value now, and is level where nothing was recorded', () => {
  const now = 100 * HOUR;
  const options = { hours: 24, count: 3, now };
  const recorded = recentSeries([{ time: 0, value: 1 }], 1.5, options);
  assert.deepEqual(recorded.map((r) => r.value), [1, 1, 1.5]);
  assert.equal(recorded.at(-1).time, now);
  assert.deepEqual(recentSeries(undefined, 2, options).map((r) => r.value), [2, 2, 2]);
});

test('cards that show the same sensor share a request, and a failure is asked again', async () => {
  let asked = 0;
  const answers = [Promise.reject(new Error('no recorder')), { a: [{ s: '1.5', lu: 2 }, { s: 'unknown', lu: 3 }] }];
  const hass = { callWS: async () => answers[Math.min(asked++, 1)] };
  await assert.rejects(readHistory(hass, ['a'], 24, HOUR));
  const [first, second] = await Promise.all([readHistory(hass, ['a'], 24, HOUR), readHistory(hass, ['a'], 24, HOUR)]);
  assert.equal(asked, 2);
  assert.equal(first, second);
  assert.deepEqual(first, { a: [{ time: 2000, value: 1.5 }] });
});
