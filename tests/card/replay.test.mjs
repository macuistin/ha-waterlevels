import assert from 'node:assert/strict';
import test from 'node:test';

import { BackButton } from '../../custom_components/water_levels/card/back-button.js';
import { Replay } from '../../custom_components/water_levels/card/replay.js';
import { fakeHistory, wait } from './fake-page.mjs';

/** Frames that a test hands out itself. */
function fakeFrames() {
  const waiting = new Map();
  let ids = 0;
  globalThis.requestAnimationFrame = (step) => {
    ids += 1;
    waiting.set(ids, step);
    return ids;
  };
  globalThis.cancelAnimationFrame = (id) => waiting.delete(id);
  return (time) => {
    const steps = [...waiting.values()];
    waiting.clear();
    for (const step of steps) step(time);
    return steps.length;
  };
}

test('a replay started at now begins a day ago, and ends at now', () => {
  const frame = fakeFrames();
  const seen = [];
  const replay = new Replay(() => seen.push(replay.position));
  replay.play();
  [1000, 5000, 9000].forEach(frame);
  assert.deepEqual(seen, [0, 0.5, 1]);
  assert.equal(replay.isNow, true);
  assert.equal(replay.isPlaying, false);
  assert.equal(frame(10000), 0);
});

test('moving the slider stops a replay, which then goes on from there', () => {
  const frame = fakeFrames();
  const replay = new Replay(() => {});
  replay.play();
  replay.moveTo(0.5);
  assert.equal(replay.isPlaying, false);
  replay.play();
  frame(0);
  frame(800);
  assert.equal(replay.position, 0.6);
});

test('closing takes the step back that opening added', async () => {
  const browser = fakeHistory();
  let closed = 0;
  const button = new BackButton(() => { closed += 1; });
  button.opened();
  assert.equal(browser.steps, 1);
  await button.closed();
  assert.equal(browser.steps, 0);
  assert.equal(closed, 0);
});

test('the back button closes, and is not pressed twice', async () => {
  const browser = fakeHistory();
  let closing;
  const button = new BackButton(() => { closing = button.closed(); });
  button.opened();
  browser.back();
  await wait();
  await closing;
  assert.equal(browser.steps, 0);
});
