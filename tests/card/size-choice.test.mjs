import assert from 'node:assert/strict';
import test from 'node:test';

import { DEVICE, fakeHass } from './fake-home-assistant.mjs';
import { clearPage, partNamed } from './fake-page.mjs';

const { RiverCard } = await import('../../custom_components/water_levels/card/river-card.js');
const { RIVER_EDITOR, RiverEditor } = await import(
  '../../custom_components/water_levels/card/river-editor.js'
);
const { layoutFor } = await import('../../custom_components/water_levels/card/tile/layouts.js');
const { SIZES, columnsOf, heightOfRows, sizeOfCard } = await import(
  '../../custom_components/water_levels/card/tile/sizes.js'
);

const LAYOUTS = {
  mini: 'mini',
  square: 'square',
  line: 'line',
  strip: 'whole',
  small: 'whole',
  standard: 'whole',
  tall: 'tall',
  large: 'large',
  wall: 'wall',
};

test('every size has its own layout, on a phone and on a desktop', () => {
  for (const section of [334, 457]) {
    const column = (section + 8) / 12;
    for (const size of SIZES) {
      const room = { width: columnsOf(size) * column - 8, height: heightOfRows(size.rows) };
      assert.equal(layoutFor(room).name, LAYOUTS[size.name], `${size.name} of ${section}`);
    }
  }
});

test('a card that nobody gave a size is the standard one, and another may be of none', () => {
  assert.equal(sizeOfCard({}), 'standard');
  assert.equal(sizeOfCard({ grid_options: { rows: 8 } }), 'large');
  assert.equal(sizeOfCard({ grid_options: { columns: 9, rows: 3 } }), undefined);
});

test('a card has the height of its rows where the dashboard gives it none', () => {
  const heights = {};
  const card = new RiverCard();
  card.style = {
    setProperty: (name, value) => { heights[name] = value; },
    removeProperty: (name) => { delete heights[name]; },
  };
  card.setConfig({ device: DEVICE, grid_options: { columns: 12, rows: 8 } });
  assert.equal(heights['--tile-height'], '504px');
  assert.equal(card.getCardSize(), 11);
  card.setConfig({ device: DEVICE, grid_options: { rows: 'auto' } });
  assert.deepEqual(heights, {});
  assert.equal(card.getCardSize(), 4);
});

test('a card fills the rows a section gives it, but not one of automatic height', () => {
  const card = new RiverCard();
  let fills;
  card.toggleAttribute = (name, on) => { if (name === 'fills') fills = on; };
  card.layout = 'grid';
  card.setConfig({ device: DEVICE });
  assert.equal(fills, true);
  card.setConfig({ device: DEVICE, grid_options: { rows: 'auto' } });
  assert.equal(fills, false);
  card.setConfig({ device: DEVICE, grid_options: { rows: 2 } });
  assert.equal(fills, true);
  card.layout = undefined;
  assert.equal(fills, false);
});

/** An editor of one card, and the settings it hands to Home Assistant. */
function editorOf(config) {
  clearPage();
  const changes = [];
  const editor = new RiverEditor();
  editor.dispatchEvent = ({ type, detail }) => changes.push([type, detail.config]);
  editor.setConfig(config);
  editor.hass = fakeHass();
  return changes;
}

test('the settings show the size of the card, with a name for each', () => {
  editorOf({ device: DEVICE, grid_options: { columns: 6, rows: 7 } });
  const { innerHTML } = partNamed('.size');
  for (const { name } of SIZES) assert.match(innerHTML, new RegExp(`data-size="${name}"`));
  assert.match(innerHTML, /data-size="tall" aria-pressed="true"/);
  assert.equal(innerHTML.match(/aria-pressed="true"/g).length, 1);
});

test('choosing a size keeps it where the Layout tab does, with all else as it was', () => {
  const changes = editorOf({ device: DEVICE, name: 'Mill', grid_options: { columns: 6, rows: 7, extra: 1 } });
  partNamed('.size').send('click', { target: { closest: () => ({ dataset: { size: 'wall' } }) } });
  partNamed('.size').send('click', { target: { closest: () => null } });
  assert.deepEqual(changes, [
    ['config-changed', { device: DEVICE, name: 'Mill', grid_options: { columns: 'full', rows: 10, extra: 1 } }],
  ]);
});

test('the station and name are asked for in the form of Home Assistant', () => {
  const changes = editorOf({ device: DEVICE, grid_options: { columns: 6, rows: 7 } });
  const form = partNamed('ha-form');
  assert.equal(form.computeLabel({ name: 'device' }), 'Station');
  let stopped = false;
  form.send('value-changed', {
    detail: { value: { device: 'weir', name: 'Weir' } },
    stopPropagation: () => { stopped = true; },
  });
  assert.ok(stopped);
  assert.deepEqual(changes[0][1], { device: 'weir', name: 'Weir', grid_options: { columns: 6, rows: 7 } });
});

test('the form is loaded with an editor that has one, where the page has none yet', async () => {
  let asked = 0;
  class Button {
    static async getConfigElement() { asked += 1; }
  }
  const known = new Set();
  globalThis.customElements = { get: (name) => known.has(name) };
  globalThis.window = { loadCardHelpers: async () => ({ createCardElement: async () => new Button() }) };
  document.createElement = (name) => name;
  assert.equal(await RiverCard.getConfigElement(), RIVER_EDITOR);
  known.add('ha-form');
  await RiverCard.getConfigElement();
  assert.equal(asked, 1);
});
