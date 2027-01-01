import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import { test } from 'node:test';

const card = '../../custom_components/water_levels/card';
const { drawingName } = await import(`${card}/data/drawings.js`);
const { lightAt } = await import(`${card}/scene/daylight.js`);
const { heron } = await import(`${card}/scene/heron.js`);
const { inLight } = await import(`${card}/scene/drawing.js`);
const { landscape } = await import(`${card}/scene/landscape.js`);

const folder = new URL(`${card}/drawings/`, import.meta.url);
const file = async (name) => JSON.parse(await readFile(new URL(name, folder), 'utf8'));
const index = await file('index.json');

const nameFor = (source, countryCode, latitude, longitude) =>
  drawingName(index, { source, countryCode, latitude, longitude });

const noon = Date.UTC(2027, 5, 21, 12);
const inDublin = { latitude: 53.3, longitude: -6.3 };

test('a station gets its area, else its country or source, else the plain river', () => {
  assert.equal(nameFor('opw', 'IE', 53.3, -6.3), 'ireland');
  assert.equal(nameFor('sepa', 'GB', 57, -4), 'scotland');
  assert.equal(nameFor('united_states', 'US', 61, -150), 'united_states_alaska');
  assert.equal(nameFor('united_states', 'US', 40, -75), 'united_states_northeast');
  assert.equal(nameFor('flanders', 'BE', 51, 4), undefined);
});

test('every drawing in the list is a file the cards can draw', async () => {
  for (const { name } of index.scenes) {
    const drawing = await file(`${name}.json`);
    assert.ok(drawing.land.far && drawing.horizon.shapes.length, name);
  }
});

test('a country draws its bird and what stands on its horizon', async () => {
  const drawing = await file('england.json');
  const light = lightAt(inDublin, noon);
  const bird = String(heron({ x: 0, feet: 0, size: 1, drawing, veil: light.veil }));
  assert.match(bird, /class="bird"/);
  const picture = String(
    landscape({ width: 400, height: 300 }, light, { skyId: 'sky', horizon: 150, drawing }),
  );
  assert.match(picture, /class="horizon"/);
});

test('a drawing with no bird of its own keeps our heron', async () => {
  const drawing = await file('ireland.json');
  const bird = String(heron({ x: 0, feet: 0, size: 1, drawing, veil: lightAt(inDublin, noon).veil }));
  assert.doesNotMatch(bird, /class="bird"/);
});

test('night and an old reading lay a veil over a drawing, and a sunny day none', () => {
  assert.equal(inLight('#86B58E', lightAt(inDublin, noon).veil), '#86b58e');
  assert.notEqual(inLight('#86B58E', lightAt(inDublin, Date.UTC(2027, 0, 1, 0)).veil), '#86b58e');
  assert.notEqual(inLight('#86B58E', lightAt(inDublin, noon, { faded: true }).veil), '#86b58e');
});
