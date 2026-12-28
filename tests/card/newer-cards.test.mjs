import assert from 'node:assert/strict';
import test from 'node:test';

import { NewerCards } from '../../custom_components/water_levels/card/newer-cards.js';

const address = (version) => `/water_levels/card/${version}/water-levels-cards.js`;
const OLD = `http://home.example${address('1.0')}`;

function fakePage({ search = '', storage = new Map() } = {}) {
  const page = {
    reloads: 0,
    location: { search, reload: () => { page.reloads += 1; } },
    sessionStorage: {
      getItem: (key) => storage.get(key) ?? null,
      setItem: (key, value) => storage.set(key, value),
    },
  };
  return page;
}

function fakeHass(urls, state = 'RUNNING') {
  const hass = {
    config: { state },
    asked: 0,
    callWS: async () => {
      hass.asked += 1;
      return urls.map((url) => ({ type: 'module', url }));
    },
  };
  return hass;
}

test('a page with old cards loads again once newer ones are listed', async () => {
  const page = fakePage();
  await new NewerCards(OLD, page).look(fakeHass(['/local/other.js', address('1.1')]));
  assert.equal(page.reloads, 1);
});

test('the same cards never load the page again, and are asked about once', async () => {
  const page = fakePage();
  const cards = new NewerCards(OLD, page);
  const hass = fakeHass([address('1.0')]);
  await cards.look(hass);
  await cards.look(hass);
  assert.equal(page.reloads, 0);
  assert.equal(hass.asked, 1);
});

test('it waits until Home Assistant has started, when the new address is listed', async () => {
  const page = fakePage();
  const cards = new NewerCards(OLD, page);
  const starting = fakeHass([address('1.0')], 'STARTING');
  await cards.look(starting);
  assert.equal(starting.asked, 0);
  await cards.look(fakeHass([address('1.1')]));
  assert.equal(page.reloads, 1);
});

test('a page that still gets the old cards is loaded again only once', async () => {
  const storage = new Map();
  const first = fakePage({ storage });
  await new NewerCards(OLD, first).look(fakeHass([address('1.1')]));
  const second = fakePage({ storage });
  await new NewerCards(OLD, second).look(fakeHass([address('1.1')]));
  assert.deepEqual([first.reloads, second.reloads], [1, 0]);
});

test('a dashboard being edited is left alone until that is done', async () => {
  const page = fakePage({ search: '?edit=1' });
  const cards = new NewerCards(OLD, page);
  const hass = fakeHass([address('1.1')]);
  await cards.look(hass);
  assert.equal(page.reloads, 0);
  page.location.search = '';
  await cards.look(hass);
  assert.equal(page.reloads, 1);
});

test('cards added by hand, a refused question or no storage never load the page again', async () => {
  const byHand = fakePage();
  await new NewerCards(`http://home.example${address('latest')}`, byHand).look(fakeHass([address('1.1')]));
  const refused = fakePage();
  const hass = { config: { state: 'RUNNING' }, callWS: async () => { throw new Error('refused'); } };
  await new NewerCards(OLD, refused).look(hass);
  const noStorage = fakePage();
  noStorage.sessionStorage.getItem = () => { throw new Error('blocked'); };
  await new NewerCards(OLD, noStorage).look(fakeHass([address('1.1')]));
  assert.deepEqual([byHand.reloads, refused.reloads, noStorage.reloads], [0, 0, 0]);
});
