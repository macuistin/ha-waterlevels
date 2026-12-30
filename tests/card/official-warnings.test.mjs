import assert from 'node:assert/strict';
import test from 'node:test';

import { readStation } from '../../custom_components/water_levels/card/data/station.js';
import { officialWarnings } from '../../custom_components/water_levels/card/gauge-words.js';
import { isWarned, spokenStation, warningSign } from '../../custom_components/water_levels/card/station-words.js';
import { DEVICE, entity, fakeHass, state } from './fake-home-assistant.mjs';

const WARNING = 'binary_sensor.mill_official_warning';
const FLOOD = {
  headline: 'Flood <b>warning</b>', text: 'Act now.\nMove up.', place: 'Mill Lane', language: 'en', about_water: true,
};
const WIND = { headline: 'Wind warning', text: 'Gusts.', language: 'en', about_water: false };

function station(value, attributes = {}) {
  const issuer = { issued_by: 'The agency', issuer_page: 'https://agency.example' };
  const hass = fakeHass({
    extra: [[entity(WARNING, 'official_warning'), state(WARNING, value, { ...issuer, ...attributes })]],
  });
  return [hass, readStation(hass, DEVICE)];
}

test('a warning in force is shown as it was written, with who issued it', () => {
  const [hass, warned] = station('on', { warnings: [FLOOD, WIND] });
  const words = String(officialWarnings(hass, warned));
  assert.match(words, /Flood &lt;b&gt;warning&lt;\/b&gt;/);
  assert.match(words, /Act now\.\nMove up\./);
  assert.match(words, /Mill Lane/);
  assert.match(words, /href="https:\/\/agency\.example"[^>]*>From The agency/);
  assert.doesNotMatch(words, /Wind/);
  assert.match(String(warningSign(warned)), /icon/);
  assert.match(spokenStation(hass, warned), /^Mill Bridge, Official warning, /);
});

test('a translated warning is marked, and each part has its own language', () => {
  const translated = { ...FLOOD, language: 'pt', translated: ['headline'], translated_into: 'en' };
  const [hass, warned] = station('on', { warnings: [translated] });
  const words = String(officialWarnings(hass, warned));
  assert.match(words, /<b lang="en">Flood/);
  assert.match(words, /<small lang="pt">Mill Lane/);
  assert.match(words, /<p lang="pt">Act now/);
  assert.match(words, /\(Translated\)/);
  const [, original] = station('on', { warnings: [FLOOD] });
  assert.doesNotMatch(String(officialWarnings(hass, original)), /Translated/);
});

test('a warning with a headline alone has nothing to open', () => {
  const [hass, warned] = station('on', { warnings: [{ ...FLOOD, text: '' }] });
  const words = String(officialWarnings(hass, warned));
  assert.match(words, /Flood &lt;b&gt;warning/);
  assert.doesNotMatch(words, /<details/);
});

test('a station with none in force, or with nobody to ask, says nothing', () => {
  const [hass, calm] = station('off', { warnings: [WIND] });
  assert.equal(String(officialWarnings(hass, calm)), '');
  assert.equal(String(warningSign(calm)), '');
  const without = readStation(fakeHass(), DEVICE);
  assert.equal(String(officialWarnings(hass, without)), '');
  assert.equal(isWarned(without), false);
});

test('a warning nobody could check is not taken for none', () => {
  for (const value of ['unknown', 'unavailable']) {
    const [hass, unchecked] = station(value);
    assert.match(String(officialWarnings(hass, unchecked)), /could not be checked/);
    assert.equal(isWarned(unchecked), false);
  }
});

test('an issuer with no page, or an odd one, gets no link', () => {
  for (const page of [undefined, 'javascript:alert(1)']) {
    const [hass, warned] = station('on', { warnings: [FLOOD], issuer_page: page });
    const words = String(officialWarnings(hass, warned));
    assert.doesNotMatch(words, /href/);
    assert.match(words, /From The agency/);
  }
});
