import assert from 'node:assert/strict';
import { readdirSync } from 'node:fs';
import test from 'node:test';

import {
  agoText,
  numberText,
  timeText,
} from '../../custom_components/water_levels/card/data/number-text.js';
import { readStation } from '../../custom_components/water_levels/card/data/station.js';
import { markup } from '../../custom_components/water_levels/card/markup.js';
import { spokenStation } from '../../custom_components/water_levels/card/station-words.js';
import { LANGUAGES, word } from '../../custom_components/water_levels/card/words.js';
import { DEVICE, fakeHass } from './fake-home-assistant.mjs';

const TRANSLATIONS = new URL('../../custom_components/water_levels/translations/', import.meta.url);

const placeholders = (text) => [...text.matchAll(/\{\w+\}/g)].map(String).sort();

test('the cards speak every language of the integration, with the same words in each', () => {
  const names = readdirSync(TRANSLATIONS).map((file) => file.replace('.json', ''));
  assert.deepEqual(Object.keys(LANGUAGES).sort(), names.sort());
  for (const [language, words] of Object.entries(LANGUAGES)) {
    assert.deepEqual(Object.keys(words), Object.keys(LANGUAGES.en), language);
    for (const [key, text] of Object.entries(words)) {
      assert.deepEqual(placeholders(text), placeholders(LANGUAGES.en[key]), `${language} ${key}`);
    }
  }
});

test('a regional language uses its own words, and an unknown one English', () => {
  assert.equal(word({ locale: { language: 'de-CH' } }, 'rising'), 'Steigend');
  assert.notEqual(word({ locale: { language: 'pt-BR' } }, 'rising'), 'Rising');
  assert.notEqual(word({ locale: { language: 'zh-Hant' } }, 'rising'), 'Rising');
  assert.equal(word({ locale: { language: 'es-419' } }, 'rising'), word({ locale: { language: 'es' } }, 'rising'));
  assert.equal(word({ locale: { language: 'ko' } }, 'rising'), 'Rising');
});

test('a name can never become markup', () => {
  assert.equal(String(markup`<b title="${'"x"'}">${'<img>'}</b>`), '<b title="&quot;x&quot;">&lt;img&gt;</b>');
  assert.equal(String(markup`${[markup`<i>1</i>`, false, undefined, 0]}`), '<i>1</i>0');
});

test('numbers and times follow the settings of the user', () => {
  const hass = fakeHass();
  const now = Date.UTC(2026, 5, 21, 13);
  hass.locale = { ...hass.locale, number_format: 'decimal_comma', time_zone: 'server' };
  assert.equal(numberText(hass, 1.5, 2), '1,50');
  assert.equal(timeText(hass, Date.UTC(2026, 5, 21, 12), now), '12:00');
  assert.match(timeText(hass, Date.UTC(2026, 5, 19, 12), now), /Fri/);
  assert.match(timeText(hass, Date.UTC(2026, 4, 1, 12), now), /May/);
  hass.locale.time_format = '12';
  assert.match(timeText(hass, Date.UTC(2026, 5, 21, 12), now), /12:00.PM/i);
  assert.match(agoText(hass, now - 12 * 60_000, now), /12 min/);
  assert.match(agoText(hass, now - 50 * 3_600_000, now), /2 days/);
});

test('a screen reader hears the whole card', () => {
  const text = spokenStation(fakeHass(), readStation(fakeHass(), DEVICE));
  assert.match(text, /^Mill Bridge, 0\.86\u00a0m, Rising, Normal, /);
  const old = fakeHass({ level: 'unavailable', attributes: { stale: true } });
  assert.match(spokenStation(old, readStation(old, DEVICE)), /No reading, Old reading/);
});
